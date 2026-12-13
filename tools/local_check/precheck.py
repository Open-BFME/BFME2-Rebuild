#!/usr/bin/env python3
"""One-command local pull-request pre-flight: source gate, affected units, judge, regression diff.

usage:
  precheck.py [--base origin/main] [--head HEAD] [--backend auto|host|wsl|docker|native|wine]
              [--compile-only] [--skip-gate] [--image NAME] [--build-image] [--config FILE] [--json FILE]

Steps, mirroring the hosted BFME II / Boat check:
  1. tools/gates/gate.py (G1-G8) on merge-base(base, head)..head, plus tools/gates/header_source_preview.py
     (source-checkable H3/H4/H6/H7/H8 preview) whenever include/ files change; any failure stops here.
  2. The affected translation units: the changed sources plus every includer, computed with
     ci/managed-check/intake.py's own include-closure and refusal rules.
  3. tools/judge/bin/judge.py on the base and the head for those units (backend host, wsl or docker),
     compared with ci/managed-check/compare.py's own structural blockers (read from both sides'
     COFF objects, kept in a temporary directory) and regression reduction.
     Small host checks run both judges at once when neither side can reuse the other's
     result cache entries and both cold batches fit in JUDGE_WORKERS.
     Linux can also plan the affected files during the source checks for ordinary edits.
     Set BFME_PRECHECK_SERIAL=1 to run the scans and the two judges in order.
     --compile-only instead compiles each unit with cl.exe (native on Windows, wine on Linux) and
     reports only compile errors; it cannot prove a MATCH.

Exit status: 0 no regression, 1 gate failure, refusal or regression, 2 setup problem.
A local run supplies no GitHub status and no landing approval; the hosted check stays authoritative.
"""
import argparse
import concurrent.futures
import errno
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import backends  # noqa: E402
import setup_toolchain  # noqa: E402
import verify_toolchain  # noqa: E402

CI_PATHS = [REPO_ROOT / "ci" / "managed-check", REPO_ROOT / "ci" / "managed-nt2", REPO_ROOT / "tools" / "gates"]
NARROW_UNITS = 8
LEDGER_FILES = ("map.json", "header_manifest.json", "symbols.json")
HOST_ENV = ("PATH", "HOME", "USER", "LOGNAME", "TMPDIR", "DISPLAY", "XDG_RUNTIME_DIR", "JUDGE_WORKERS", "JUDGE_CACHE")
WINE_BOOT_TIMEOUT = 600  # a generous bound: a cold boot on a fresh runner must not fail
PREFIX_LOCK_TIMEOUT = 900  # longer than one boot by another precheck


class SetupError(RuntimeError):
    """The local environment cannot run the check (exit status 2)."""


def ci_modules():
    """Import the hosted check's intake and comparison modules from this checkout."""
    for path in reversed(CI_PATHS):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    import compare  # noqa: E402
    import gitrepo  # noqa: E402
    import intake  # noqa: E402
    import pool_compare  # noqa: E402
    import pool_protocol  # noqa: E402
    return intake, compare, gitrepo, pool_compare, pool_protocol


@contextmanager
def _prefix_lock(path, timeout=None):
    """Hold an OS lock on PATH for at most TIMEOUT seconds of waiting. Closing the handle releases it.

    The file stays in place so that every waiter locks the same file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + (PREFIX_LOCK_TIMEOUT if timeout is None else timeout)
    with path.open("a+b") as handle:
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as error:
                if error.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                    raise
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise SetupError(f"timed out waiting for the Wine prefix lock {path}") from error
                time.sleep(min(0.1, remaining))
        yield


def git(repo, *args, check=True):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if check and done.returncode:
        raise SetupError(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout.strip()


def git_common_dir(repo):
    path = Path(git(repo, "rev-parse", "--git-common-dir"))
    return path if path.is_absolute() else (Path(repo) / path).resolve()


# ---------------------------------------------------------------------------
# 1. Source gate


def run_gate(repo, base, head, *, run=subprocess.run):
    """Run tools/gates/gate.py. Returns (status, markdown report)."""
    with tempfile.TemporaryDirectory(prefix="bfme2-gate-") as scratch:
        result_path, report_path = Path(scratch) / "gate.json", Path(scratch) / "gate.md"
        run([sys.executable, str(REPO_ROOT / "tools" / "gates" / "gate.py"), str(repo), base, head,
             "--json", str(result_path), "--report", str(report_path)], capture_output=True, text=True)
        try:
            status = json.loads(result_path.read_text(encoding="utf-8"))["status"]
            report = report_path.read_text(encoding="utf-8")
        except (OSError, ValueError, KeyError):
            return "error", "The gate wrote no result."
    return status, report


def change_status(repo, base, head):
    raw = git(repo, "diff", "--no-renames", "--name-status", "-z", base, head)
    parts = raw.rstrip("\0").split("\0") if raw else []
    if len(parts) % 2:
        raise SetupError("Incomplete Git source change list.")
    return list(zip(parts[::2], parts[1::2]))


def has_changed_headers(repo, base, head, *, changes=None):
    """True when any path under include/ differs between base and head."""
    if changes is None:
        changes = change_status(repo, base, head)
    return any(path.startswith("include/") for _, path in changes)


def run_header_preview(repo, base, head):
    """Run tools/gates/header_source_preview.py on base..head. Returns (status, text report)."""
    gates_dir = REPO_ROOT / "tools" / "gates"
    if str(gates_dir) not in sys.path:
        sys.path.insert(0, str(gates_dir))
    from gate import policy_at, policy_digest  # noqa: E402
    from git_objects import Git, ObjectError  # noqa: E402
    from header_inventory import Binding  # noqa: E402
    from header_source_preview import source_preview  # noqa: E402

    config = gates_dir / "config.json"
    try:
        with Git(repo) as objects:
            tree = objects.tree_oid(head)
            binding = Binding("Open-BFME/BFME2-Rebuild", base, head, tree,
                              policy_digest(config), "0" * 64, 1, 1)
            data = source_preview(objects, policy_at(config), binding)
    except (ObjectError, ValueError, OSError) as exc:
        return "error", f"Header preview error: {exc}"

    rules = data.get("preview") or []
    failed = [rule for rule in rules if rule.get("state") == "fail"]
    held = [rule for rule in rules if rule.get("state") == "held"]
    candidates = (data.get("declaration_review") or {}).get("candidates") or []

    lines = []
    if failed:
        lines.append("Header source preview failures:")
        for rule in failed:
            for finding in rule.get("findings") or ():
                lines.append(
                    f"  {finding['path']}:{finding['line']} [{finding['rule']}] "
                    f"{finding['message']} {finding['remedy']}"
                )
    if held:
        names = ", ".join(rule["rule"] for rule in held)
        lines.append(f"Header preview: {'fail' if failed else 'pass'} (held pending hosted Boat evidence: {names})")
    elif not failed:
        names = ", ".join(rule["rule"] for rule in rules)
        lines.append(f"Header preview: pass ({names})")
    if candidates:
        lines.append("Header preview note: apparent removed declaration(s) without Removed-Declaration trailer:")
        for item in candidates[:20]:
            lines.append(f"  {item['path']}:{item['line']} {item['declaration']}")
        if len(candidates) > 20:
            lines.append(f"  ... and {len(candidates) - 20} more")
    return ("fail" if failed else "pass"), "\n".join(lines)


# ---------------------------------------------------------------------------
# 2. Affected units (intake.py rules)


@dataclass
class Plan:
    base: str
    head: str
    changed: list = field(default_factory=list)
    affected: list = field(default_factory=list)
    refusals: list = field(default_factory=list)   # (rule, location)

    @property
    def route(self):
        return "compile" if len(self.affected) <= NARROW_UNITS else "wide"


def _scope(repository, base, head, changed, intake):
    """Read only the bounded source trees and exact input names, as in hosted intake."""
    present = set()
    affected = sorted(intake.affected_revisions(repository, base, head, changed, present=present))
    missing = intake.missing_inputs(repository, base, head, affected, present=present)
    return affected, missing


def plan_changes(repo, base, head, *, modules=None, changes=None, executor=None, check=None):
    """Use hosted intake for both revisions. Keep local diagnostics in source order."""
    intake, _compare, gitrepo, _pool_compare, pool_protocol = modules or ci_modules()
    if changes is None:
        changes = change_status(repo, base, head)
    status = [(kind, path) for kind, path in changes if gitrepo.safe_path(path)]
    plan = Plan(base, head, sorted(path for _, path in status))
    repository = gitrepo.Git(git_common_dir(repo))
    args = (repository, base, head, plan.changed, intake)
    pending = executor.submit(_scope, *args) if executor and status else None
    # Only bounded, read-only planning can run ahead of the gates. A refusal
    # takes precedence even if the speculative lookup also failed.
    if check is not None and not check():
        return None
    if not status:
        return plan
    absent = intake.missing_paths(repository, ((base, intake.expected_path(path))
                                               for _, path in status if intake.tu(path)))
    for kind, path in status:
        if intake.tu(path):
            if (base, intake.expected_path(path)) in absent:
                plan.refusals.append(("new_tu", path))
            if kind == "D":
                plan.refusals.append(("deletion", path))
        if kind != "D":
            issue = pool_protocol.compiler_source_problem(intake.blob(repository, head, path))
            if issue:
                plan.refusals.append((issue[0], f"{path}:{issue[1]}"))
    plan.affected, missing = pending.result() if pending else _scope(*args)
    if not plan.affected:
        plan.refusals.append(("no-includers", None))
    elif len(plan.affected) > intake.MAX_AFFECTED:
        plan.refusals.append(("wide-cap", f"{len(plan.affected)} units"))
    for path in plan.affected:
        if ((base, intake.expected_path(path)) in missing or (base, path) in missing
                or (head, path) in missing) and ("new_tu", path) not in plan.refusals:
            plan.refusals.append(("new_tu", path))
    return plan


def check_local_main(repo, base):
    """judge.py compares each revision's ledger with the local `main`; it must be the upstream one."""
    stale = []
    for name in LEDGER_FILES:
        mine = git(repo, "rev-parse", "--verify", "--quiet", f"main:config/{name}", check=False)
        theirs = git(repo, "rev-parse", "--verify", "--quiet", f"{base}:config/{name}", check=False)
        if mine != theirs:
            stale.append(name)
    if stale:
        raise SetupError("local main has a different ledger (" + ", ".join(stale) + ") than the base; "
                         "run: git fetch origin && git branch -f main origin/main")


# ---------------------------------------------------------------------------
# 3a. Judge on base and head


def parse_judge_output(stdout):
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            data = json.loads(line)
            if "results" in data:
                return data
    raise SetupError("judge.py printed no JSON result")


class JudgeRunner:
    """Runs judge.py through one backend and returns its parsed --json document."""

    def __init__(self, backend, config, repo, *, image=backends.DEFAULT_IMAGE, run=subprocess.run):
        self.backend, self.config, self.repo, self.image, self.run = backend, config, Path(repo), image, run
        self.git_dir = git_common_dir(repo)
        self.retail = self.repo / "baseline" / "game.dat"

    def command(self, revision, tus, objects=None):
        if self.backend == "host":
            return (backends.host_judge_command(revision, tus, repo_root=self.repo, objects=objects),
                    self._host_env())
        if self.backend == "wsl":
            env = backends.judge_environment(self.config, repo_git_dir=self.git_dir, retail=self.retail,
                                             convert=backends.wsl_path)
            return backends.wsl_judge_command(revision, tus, env, repo_root=self.repo, objects=objects), None
        if self.backend == "docker":
            return backends.docker_judge_command(revision, tus, self.config, repo_root=self.repo,
                                                 git_common_dir=self.git_dir, image=self.image,
                                                 objects=objects), None
        raise SetupError(f"backend {self.backend!r} cannot run the judge")

    def _host_env(self):
        """A minimal environment, so no remote-dispatch setting of the caller reaches the judge."""
        state = Path(os.environ.get("BFME_JUDGE_STATE", Path.home() / ".cache" / "bfme2-judge"))
        env = {key: os.environ[key] for key in HOST_ENV if key in os.environ}
        env.update(backends.judge_environment(self.config, repo_git_dir=self.git_dir, retail=self.retail,
                                              state=state))
        self._initialize_wine(env)
        return env

    def _initialize_wine(self, env):
        """Boot the Wine prefix of ENV once, under a lock shared by every precheck on this host."""
        prefix = Path(env["BFME_JUDGE_WINEPREFIX"])
        if not prefix.name:
            raise SetupError(f"invalid Wine prefix path {prefix}")
        # Keep the Wine drive name inside a relative path: on Windows, joining "z:"
        # on its own discards the prefix. Wine can create z: before the boot ends,
        # so a pending marker survives errors and interruptions until a boot succeeds.
        pending = prefix / ".bfme-boot-pending"

        def ready():
            return (prefix / "dosdevices/z:").exists() and not pending.exists()

        if ready():
            return
        try:
            with _prefix_lock(prefix.parent / f".{prefix.name}.lock"):
                if ready():
                    return
                prefix.mkdir(parents=True, exist_ok=True)
                pending.mkdir(exist_ok=True)
                # Wine services can outlive wineboot, so never give them a pipe to hold open.
                options = dict(env={**env, "WINEPREFIX": str(prefix), "WINEDEBUG": "-all"},
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                deadline = time.monotonic() + WINE_BOOT_TIMEOUT
                for command in (["wineboot", "-i"], ["wineserver", "-w"]):
                    remaining = deadline - time.monotonic()
                    failure = f"{command[0]} timed out after {WINE_BOOT_TIMEOUT}s initializing the Wine prefix {prefix}"
                    if remaining <= 0:
                        raise SetupError(failure)
                    try:
                        done = self.run(command, timeout=remaining, **options)
                    except subprocess.TimeoutExpired as error:
                        raise SetupError(failure) from error
                    except OSError as error:
                        raise SetupError(f"cannot start {command[0]} to initialize the Wine prefix {prefix}: "
                                         f"{error}") from error
                    if done.returncode:
                        raise SetupError(f"{command[0]} failed to initialize the Wine prefix {prefix}")
                pending.rmdir()
        except OSError as error:
            raise SetupError(f"cannot initialize the Wine prefix {prefix}: {error}") from error

    def __call__(self, revision, tus, objects=None):
        """Judge TUS; OBJECTS, when given, is an existing directory that receives their COFF objects."""
        argv, env = self.command(revision, tus, objects)
        return self.invoke(revision, argv, env)

    def invoke(self, revision, argv, env):
        done = self.run(argv, env=env, capture_output=True, text=True, cwd=str(self.repo))
        if done.returncode:
            tail = "\n".join((done.stderr or done.stdout or "").strip().splitlines()[-15:])
            raise SetupError(f"judge.py exited {done.returncode} on {revision[:12]}:\n{tail}")
        return parse_judge_output(done.stdout)

    def can_overlap(self, plan):
        units = len(plan.affected)
        # Preserve custom commands and diagnostic flags on specialized runners.
        if type(self) is not JudgeRunner:
            return False
        if self.backend != "host" or units > NARROW_UNITS or os.environ.get("BFME_PRECHECK_SERIAL") == "1":
            return False
        # An unchanged includer can have the same request key on both sides.
        # Neither side may evict or reuse the other's entry before its objects are exported.
        if os.environ.get("JUDGE_CACHE") != "0" and not set(plan.affected).issubset(plan.changed):
            return False
        # Each judge starts at most one worker per unit. Both cold batches must fit in the budget.
        try:
            return 2 * units <= int(os.environ.get("JUDGE_WORKERS", "12"))
        except ValueError:
            return False  # The serial judge diagnoses an invalid worker count.

    def host_pair(self, sides, tus):
        """Judge both (revision, objects) SIDES at once. The results keep the order of SIDES."""
        env = self._host_env()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(self.invoke, revision,
                                backends.host_judge_command(revision, tus, repo_root=self.repo, objects=objects),
                                env.copy()) for revision, objects in sides]
            return [job.result() for job in jobs]


def results_table(document):
    table = {}
    for item in document["results"]:
        item.setdefault("expected", [])
        item.setdefault("verification_blockers", [])
        item.setdefault("gates", [])
        item.setdefault("rows", [])
        table[item["tu"]] = item
    return table


def label(before, after, error):
    if error or after == "COMPILE_ERROR":
        return "COMPILE ERROR"
    if after == "MATCH":
        return "PASS" if before == "MATCH" else "PASS (gained)"
    return "MISMATCH (lost MATCH)" if before == "MATCH" else "MISMATCH"


def function_rows(old, new, changed):
    """Per-function lines: every row of a changed unit, and changed rows of includer-only units."""
    lines = []
    for tu in sorted(new):
        before = {row["rva"]: row for row in old.get(tu, {}).get("rows", [])}
        for row in new[tu]["rows"]:
            prior = before.get(row["rva"], {}).get("status", "MISSING")
            if tu not in changed and prior == row["status"]:
                continue
            name = row.get("name") or row.get("symbol") or ""
            lines.append({"tu": tu, "rva": row["rva"], "name": name, "before": prior, "after": row["status"],
                          "label": label(prior, row["status"], new[tu].get("error"))})
        for rva in sorted(set(before) - {row["rva"] for row in new[tu]["rows"]}):
            lines.append({"tu": tu, "rva": rva, "name": before[rva].get("name", ""), "before": before[rva]["status"],
                          "after": "absent", "label": "MISMATCH (row removed)"})
    return lines


def judge_verdict(old_doc, new_doc, changed, *, work=None, modules=None):
    """Reduce both judge documents as compare.py's main does.

    WORK holds base/obj and head/obj. Without a unit's object, compare.py keeps its raw $L<n> names."""
    _intake, compare, *_ = modules or ci_modules()
    old, new = results_table(old_doc), results_table(new_doc)
    missing = sorted(set(old) ^ set(new))
    if missing:
        raise SetupError("judge results cover different units on base and head: " + ", ".join(missing))
    if work is not None:
        reader = backends.ObjectReader()
        compare.attach_blockers(reader, work / "base", old, include_symbols=False)
        compare.attach_blockers(reader, work / "head", new, baseline=old, include_symbols=True)
    counts, rules, hints = compare.reduction(compare.index(old), compare.index(new))
    return {"counts": counts, "rules": sorted(rules), "hints": list(dict.fromkeys(hints))[:8],
            "functions": function_rows(old, new, set(changed)),
            "errors": {tu: item["error"] for tu, item in new.items() if item.get("error")}}


def judge_sides(judge, base, head, plan):
    """Judge both revisions and compare them; their objects live only as long as the comparison."""
    with tempfile.TemporaryDirectory(prefix="bfme2-precheck-") as scratch:
        work = Path(scratch).resolve()  # WSL cannot follow a Windows 8.3 short name
        sides = [(base, work / "base" / "obj"), (head, work / "head" / "obj")]
        for _, objects in sides:
            objects.mkdir(parents=True)
        if isinstance(judge, JudgeRunner) and judge.can_overlap(plan):
            documents = judge.host_pair(sides, plan.affected)
        else:
            documents = [judge(revision, plan.affected, objects) for revision, objects in sides]
        bound = isinstance(judge, JudgeRunner)
        if len(documents) != len(sides):
            raise SetupError("expected one judgment for each revision")
        for (revision, _), document in zip(sides, documents):
            if bound and document.get("summary", {}).get("sha") != revision:
                raise SetupError(f"judge results do not identify revision {revision[:12]}")
            if sorted(item["tu"] for item in document["results"]) != sorted(plan.affected):
                raise SetupError(f"judge results do not cover the requested units on {revision[:12]}")
        if bound:
            old, new = (document["summary"].get("verdict_sha256") for document in documents)
            if not isinstance(old, str) or not re.fullmatch(r"[0-9a-f]{64}", old) or new != old:
                raise SetupError("missing or inconsistent judge verdict identity between revisions")
        return judge_verdict(*documents, plan.changed, work=work)


# ---------------------------------------------------------------------------
# 3b. Compile only


def export_sources(repo, revision, destination):
    data = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", revision, "--", "src", "include"],
                          capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(destination, filter="data")


def compile_verdict(backend, repo, plan, *, compile_unit=backends.compile_unit, export=export_sources):
    outcome = {}
    with tempfile.TemporaryDirectory(prefix="bfme2-precheck-") as scratch:
        for side, revision in (("base", plan.base), ("head", plan.head)):
            job = Path(scratch) / side
            export(repo, revision, job)
            for tu in plan.affected:
                outcome.setdefault(tu, {})[side] = compile_unit(backend, job, tu)
    regressions = sorted(tu for tu, sides in outcome.items() if sides["base"][0] and not sides["head"][0])
    return {"units": {tu: {"base": "OK" if s["base"][0] else "COMPILE ERROR",
                           "head": "OK" if s["head"][0] else "COMPILE ERROR",
                           "diagnostics": s["head"][1]} for tu, s in sorted(outcome.items())},
            "rules": ["compile"] if regressions else [], "regressions": regressions}


# ---------------------------------------------------------------------------
# Orchestration


def load_toolchain(config_file, *, auto_setup=True, force_setup=False):
    """The saved configuration, with cl.exe and its DLLs re-verified against the manifest.

    When no per-user configuration exists yet (and no explicit --config path was
    requested), automatically fetches and verifies the pinned VC++ 7.1 toolchain
    from Open-BFME/Open-BFME-1 and Open-BFME/Open-BFME-2 unless disabled with
    --no-auto-setup.
    """
    path = Path(config_file) if config_file else verify_toolchain.config_path()
    should_setup = force_setup or (auto_setup and not path.is_file() and config_file is None)
    if should_setup:
        try:
            setup_toolchain.setup(config_file=path)
        except (setup_toolchain.ToolchainSetupError, verify_toolchain.ManifestError, OSError, ValueError) as error:
            raise SetupError(
                f"automatic VC++ 7.1 toolchain setup failed: {error}\n"
                "Run `python3 tools/local_check/setup_toolchain.py` to retry, or configure an existing copy with:\n"
                "  python3 tools/local_check/verify_toolchain.py --vc71-root <Microsoft Visual Studio .NET 2003> "
                "--runner-root <Open-BFME-2 support checkout>"
            ) from error
    if not path.is_file():
        raise SetupError(
            f"no toolchain configuration at {path}. Run first:\n"
            "  python3 tools/local_check/setup_toolchain.py\n"
            "Or verify an existing copy with:\n"
            "  python3 tools/local_check/verify_toolchain.py --vc71-root <Microsoft Visual Studio "
            ".NET 2003> --runner-root <Open-BFME-2 support checkout>"
        )
    config = verify_toolchain.load_config(path)
    report = verify_toolchain.verify(verify_toolchain.roots_from_config(config), verify_toolchain.load_manifest(),
                                     binaries_only=True)
    if not report.ok:
        raise SetupError("the configured compiler no longer matches docs/compiler-image.md:\n  " +
                         "\n  ".join(report.errors))
    return config


def compiler_backend(kind, config):
    roots = verify_toolchain.roots_from_config(config).resolved()
    runner = roots.runner
    overlay = roots.overlay
    stlport45 = runner / "vendor" / "stlport" if runner else None
    allocator = roots.allocator or (runner / "reference" / "shims" / "bfmealloc_alloconly" if runner else None)
    prefix = Path(os.environ.get("BFME_JUDGE_WINEPREFIX", Path.home() / ".cache" / "bfme2-judge" / "wine"))
    return backends.CompilerBackend(kind, roots, overlay=overlay, stlport45=stlport45, allocator=allocator,
                                    wineprefix=prefix if kind == "wine" else None)


def ensure_image(image, *, run=subprocess.run, build=False):
    present = run(["docker", "image", "inspect", image], capture_output=True).returncode == 0
    if present and not build:
        return
    print(f"Building {image} from tools/local_check/Dockerfile (no Microsoft files enter the image)...")
    if run(backends.docker_build_command(image=image)).returncode:
        raise SetupError("docker build failed")


def print_report(plan, verdict, compile_only):
    print(f"Units: {len(plan.affected)} affected by {len(plan.changed)} changed source file(s); "
          f"Boat route: {plan.route}")
    if compile_only:
        for tu, unit in verdict["units"].items():
            print(f"  {unit['head']:<13} {tu} (base {unit['base']})")
            if unit["head"] != "OK":
                for line in unit["diagnostics"][:10]:
                    print("      " + line)
        print("Compile-only: byte matches are not compared; run a judge backend before relying on a MATCH.")
    else:
        for row in verdict["functions"]:
            print(f"  {row['label']:<22} {row['tu']} {row['rva']} {row['name']} ({row['before']} -> {row['after']})")
        for tu, error in verdict["errors"].items():
            print(f"  COMPILE ERROR {tu}:\n      " + "\n      ".join(str(error).splitlines()[:10]))
        counts = verdict["counts"]
        print("Gained %(gained)d; lost credit %(lost_credit)d, proof %(lost_proof)d, verified %(lost_verified)d; "
              "new compile errors %(new_compiler_errors)d; new source gates %(new_source_gates)d" % counts)
        for hint in verdict["hints"]:
            print("  - " + hint)
    if verdict["rules"]:
        print("REGRESSION: " + ", ".join(verdict["rules"]))
        if not compile_only and plan.changed:
            sample_tu = next((p for p in plan.changed if p.startswith("src/")), plan.affected[0])
            print(f"Tip: inspect exact byte/asm diffs locally before pushing (e.g. judge.py --diff HEAD {sample_tu}).")
    else:
        print("PASS: no regression against the base.")


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", default="origin/main", help="upstream base revision (default origin/main)")
    parser.add_argument("--head", default="HEAD", help="committed revision to check (default HEAD)")
    parser.add_argument("--backend", default="auto", choices=("auto", "host", "wsl", "docker", "native", "wine"))
    parser.add_argument("--compile-only", action="store_true", help="compile errors only, no judge")
    parser.add_argument("--skip-gate", action="store_true",
                        help="skip tools/gates/gate.py and header_source_preview.py (not recommended)")
    parser.add_argument("--setup", action="store_true", help="fetch/verify the VC++ 7.1 toolchain before checking")
    parser.add_argument("--no-auto-setup", action="store_true",
                        help="fail instead of auto-fetching the toolchain if toolchain.json is missing")
    parser.add_argument("--image", default=backends.DEFAULT_IMAGE, help="docker image name")
    parser.add_argument("--build-image", action="store_true", help="rebuild the docker image first")
    parser.add_argument("--config", type=Path, help="toolchain configuration (default: per-user location)")
    parser.add_argument("--json", type=Path, help="also write the result as JSON")
    return parser


def _has_local_demangler(config, repo):
    configured = config.get("demangler")
    if configured and Path(configured).is_file():
        return True
    return (Path(repo) / "tools" / "judge" / "bin" / "demangle").is_file()


def overlap_scans(changes):
    """Share the source gate's time with one independent dependency walk."""
    if (sys.platform != "linux" or os.environ.get("BFME_PRECHECK_SERIAL") == "1"
            or not 1 <= len(changes) <= 60
            or any(kind != "M" or not path.startswith(("src/", "include/")) for kind, path in changes)):
        return False
    try:
        return min(len(os.sched_getaffinity(0)), int(os.environ.get("JUDGE_WORKERS", "12"))) >= 2
    except (OSError, ValueError, AttributeError):
        return False


def inspect_changes(repo, base, head, skip_gate, gate, header_preview, planner):
    """Finish all source checks before loading a toolchain or starting a judge."""
    changes = None

    def check():
        status, report = gate(repo, base, head)
        if status != "pass":
            print(report)
            print(f"GATE {status.upper()}: fix the source rules before spending a Boat run.")
            return False
        print("Gate: pass")
        if has_changed_headers(repo, base, head, changes=changes):
            hp_status, hp_report = header_preview(repo, base, head)
            if hp_report:
                print(hp_report)
            if hp_status != "pass":
                print(f"HEADER PREVIEW {hp_status.upper()}: fix the header source rules before spending a Boat run.")
                return False
        return True

    if skip_gate:
        return planner(repo, base, head)
    if gate is run_gate and header_preview is run_header_preview and planner is plan_changes:
        changes = change_status(repo, base, head)
        if overlap_scans(changes):
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return plan_changes(repo, base, head, changes=changes, executor=pool, check=check)
        if check():
            return plan_changes(repo, base, head, changes=changes)
    elif check():
        return planner(repo, base, head)
    return None


def main(argv=None, *, repo=REPO_ROOT, gate=run_gate, header_preview=run_header_preview, planner=plan_changes,
         judge_factory=JudgeRunner, compiler_factory=compiler_backend, toolchain=load_toolchain, run=subprocess.run):
    args = build_parser().parse_args(argv)
    try:
        head = git(repo, "rev-parse", "--verify", args.head + "^{commit}")
        base = git(repo, "merge-base", args.base, head)
        plan = inspect_changes(repo, base, head, args.skip_gate, gate, header_preview, planner)
        if plan is None:
            return 1
        if plan.refusals:
            for rule, location in plan.refusals:
                print(f"REFUSED by Boat intake: {rule}" + (f" ({location})" if location else ""))
            return 1
        if not plan.affected:
            print("No source change to measure.")
            return 0
        backend = args.backend
        if backend == "auto":
            backend = backends.default_backend(compile_only=args.compile_only)
        compile_only = args.compile_only or backend in ("native", "wine")
        if toolchain is load_toolchain:
            config = toolchain(args.config, auto_setup=not args.no_auto_setup, force_setup=args.setup)
        else:
            config = toolchain(args.config)
        if args.backend == "auto" and backend == "host" and not _has_local_demangler(config, repo) and shutil.which("docker"):
            backend = "docker"
        if compile_only:
            verdict = compile_verdict(compiler_factory(backend, config), repo, plan)
        else:
            check_local_main(repo, base)
            if backend == "docker":
                ensure_image(args.image, run=run, build=args.build_image)
            judge = judge_factory(backend, config, repo, image=args.image)
            verdict = judge_sides(judge, base, head, plan)
    except SetupError as error:
        print(f"precheck: {error}", file=sys.stderr)
        return 2
    print_report(plan, verdict, compile_only)
    if args.json:
        args.json.write_text(json.dumps({"base": base, "head": head, "backend": backend,
                                         "changed": plan.changed, "affected": plan.affected,
                                         **verdict}, indent=2, default=list) + "\n", encoding="utf-8")
    return 1 if verdict["rules"] else 0


if __name__ == "__main__":
    sys.exit(main())
