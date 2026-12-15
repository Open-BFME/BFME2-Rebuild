#!/usr/bin/env python3
"""One-command local pull-request pre-flight: source gate, affected units, judge, regression diff.

usage:
  precheck.py [--base origin/main] [--head HEAD] [--backend auto|host|wsl|docker|native|wine]
              [--compile-only] [--skip-gate] [--image NAME] [--build-image] [--config FILE] [--json FILE]

Steps, mirroring the hosted BFME II / Boat check:
  1. tools/gates/gate.py (G1-G8) on merge-base(base, head)..head; any failure stops here.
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
import hashlib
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
import backends, setup_toolchain, verify_toolchain  # noqa: E402

CI_PATHS = [REPO_ROOT / "ci/managed-check", REPO_ROOT / "ci/managed-nt2", REPO_ROOT / "tools/gates"]
NARROW_UNITS = 8
LEDGER_FILES = ("map.json", "header_manifest.json", "symbols.json")
RETAIL_SHA256 = "f008b587570bad693981dc7218588c81d192a1e064b0f7f861539c51156a7640"
HOST_ENV = ("PATH", "HOME", "USER", "LOGNAME", "TMPDIR", "DISPLAY", "XDG_RUNTIME_DIR", "JUDGE_WORKERS", "JUDGE_CACHE")
# Native Windows processes (python, git, cl.exe) also need the Windows session variables.
WINDOWS_HOST_ENV = ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP", "USERPROFILE",
                    "HOMEDRIVE", "HOMEPATH", "LOCALAPPDATA", "APPDATA", "PROGRAMDATA", "NUMBER_OF_PROCESSORS",
                    "PROCESSOR_ARCHITECTURE", "USERNAME")
WINE_BOOT_TIMEOUT = 600
PREFIX_LOCK_TIMEOUT = 900


class SetupError(RuntimeError):
    """The local environment cannot run the check (exit status 2)."""


def ci_modules():
    for path in reversed(CI_PATHS):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    import compare, gitrepo, intake, pool_compare, pool_protocol  # noqa: E402
    return intake, compare, gitrepo, pool_compare, pool_protocol


@contextmanager
def _prefix_lock(path, timeout=None):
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
                rem = deadline - time.monotonic()
                if rem <= 0:
                    raise SetupError(f"timed out waiting for the Wine prefix lock {path}") from error
                time.sleep(min(0.1, rem))
        yield


def git(repo, *args, check=True):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if check and done.returncode:
        raise SetupError(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout.strip()


def git_common_dir(repo):
    p = Path(git(repo, "rev-parse", "--git-common-dir"))
    return p if p.is_absolute() else (Path(repo) / p).resolve()


def run_gate(repo, base, head, *, run=subprocess.run):
    with tempfile.TemporaryDirectory(prefix="bfme2-gate-") as scratch:
        res_p, rep_p = Path(scratch) / "gate.json", Path(scratch) / "gate.md"
        done = run([sys.executable, str(REPO_ROOT / "tools" / "gates" / "gate.py"), str(repo), base, head,
                    "--json", str(res_p), "--report", str(rep_p)], capture_output=True, text=True)
        try:
            return json.loads(res_p.read_text(encoding="utf-8"))["status"], rep_p.read_text(encoding="utf-8")
        except (OSError, ValueError, KeyError):
            detail = ""
            if done is not None:
                tail = "\n".join((getattr(done, "stderr", "") or getattr(done, "stdout", "") or "").strip().splitlines()[-15:])
                if tail:
                    detail = f"\n{tail}"
            return "error", f"The gate wrote no result.{detail}"


def change_status(repo, base, head):
    raw = git(repo, "diff", "--no-renames", "--name-status", "-z", base, head)
    parts = raw.rstrip("\0").split("\0") if raw else []
    if len(parts) % 2:
        raise SetupError("Incomplete Git source change list.")
    return list(zip(parts[::2], parts[1::2]))


def has_changed_headers(repo, base, head, *, changes=None):
    return any(p.startswith("include/") for _, p in (change_status(repo, base, head) if changes is None else changes))


def run_header_preview(repo, base, head):
    gates_dir = REPO_ROOT / "tools/gates"
    if str(gates_dir) not in sys.path:
        sys.path.insert(0, str(gates_dir))
    from gate import policy_at, policy_digest  # noqa: E402
    from git_objects import Git, ObjectError  # noqa: E402
    from header_checks import source_preview  # noqa: E402
    from header_inventory import Binding  # noqa: E402

    config = gates_dir / "config.json"
    try:
        with Git(repo) as objects:
            binding = Binding("Open-BFME/BFME2-Rebuild", base, head, objects.tree_oid(head),
                              policy_digest(config), "0" * 64, 1, 1)
            data = source_preview(objects, policy_at(config), binding)
    except (ObjectError, ValueError, OSError) as exc:
        return "error", f"Header preview error: {exc}"

    rules = data.get("preview") or []
    failed = [r for r in rules if r.get("state") == "fail"]
    held = [r for r in rules if r.get("state") == "held"]
    candidates = (data.get("declaration_review") or {}).get("candidates") or []
    lines = []
    if failed:
        lines.append("Header source preview failures:")
        for r in failed:
            for f in r.get("findings") or ():
                lines.append(f"  {f['path']}:{f['line']} [{f['rule']}] {f['message']} {f['remedy']}")
    if held:
        lines.append(f"Header preview: {'fail' if failed else 'pass'} (held pending hosted Boat evidence: {', '.join(r['rule'] for r in held)})")
    elif not failed:
        lines.append(f"Header preview: pass ({', '.join(r['rule'] for r in rules)})")
    if candidates:
        lines.append("Header preview note: apparent removed declaration(s) without Removed-Declaration trailer:")
        lines.extend(f"  {c['path']}:{c['line']} {c['declaration']}" for c in candidates[:20])
        if len(candidates) > 20:
            lines.append(f"  ... and {len(candidates) - 20} more")
    return ("fail" if failed else "pass"), "\n".join(lines)


@dataclass
class Plan:
    base: str
    head: str
    changed: list = field(default_factory=list)
    affected: list = field(default_factory=list)
    refusals: list = field(default_factory=list)

    @property
    def route(self):
        return "compile" if len(self.affected) <= NARROW_UNITS else "wide"


def _scope(repository, base, head, changed, intake):
    present = set()
    affected = sorted(intake.affected_revisions(repository, base, head, changed, present=present))
    return affected, intake.missing_inputs(repository, base, head, affected, present=present)


def plan_changes(repo, base, head, *, modules=None, changes=None, executor=None, check=None):
    intake, _compare, gitrepo, _pool_compare, pool_protocol = modules or ci_modules()
    status = [(k, p) for k, p in (change_status(repo, base, head) if changes is None else changes) if gitrepo.safe_path(p)]
    plan = Plan(base, head, sorted(p for _, p in status))
    repository = gitrepo.Git(git_common_dir(repo))
    args = (repository, base, head, plan.changed, intake)
    pending = executor.submit(_scope, *args) if executor and status else None
    if check is not None and not check():
        return None
    if not status:
        return plan
    absent = intake.missing_paths(repository, ((base, intake.expected_path(p)) for _, p in status if intake.tu(p)))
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
    stale = [n for n in LEDGER_FILES
             if git(repo, "rev-parse", "--verify", "--quiet", f"main:config/{n}", check=False)
             != git(repo, "rev-parse", "--verify", "--quiet", f"{base}:config/{n}", check=False)]
    if stale:
        raise SetupError("local main has a different ledger (" + ", ".join(stale) + ") than the base; "
                         "run: git fetch origin && git branch -f main origin/main")


def parse_judge_output(stdout):
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            data = json.loads(line)
            if "results" in data:
                return data
    raise SetupError("judge.py printed no JSON result")


def parse_paired_judge_output(stdout):
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            data = json.loads(line)
            if (isinstance(data.get("base"), dict) and isinstance(data.get("head"), dict)
                    and "results" in data["base"] and "results" in data["head"]):
                return [data["base"], data["head"]]
    raise SetupError("judge.py --paired printed no JSON result")


def verify_retail_image(retail):
    """Fail fast before invoking the judge if baseline/game.dat is missing or corrupted."""
    path = Path(retail)
    if not path.is_file():
        raise SetupError(f"missing retail baseline image at {path}")
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
    actual = h.hexdigest()
    if actual != RETAIL_SHA256:
        raise SetupError(f"baseline/game.dat SHA-256 mismatch: expected {RETAIL_SHA256}, got {actual}")


class JudgeRunner:
    def __init__(self, backend, config, repo, *, image=backends.DEFAULT_IMAGE, run=subprocess.run):
        self.backend, self.config, self.repo, self.image, self.run = backend, config, Path(repo), image, run
        self.git_dir = git_common_dir(repo)
        self.retail = self.repo / "baseline/game.dat"
        # host on Windows: judge.py runs cl.exe directly (no Wine prefix) and the pinned demangler through WSL.
        self.native_windows = os.name == "nt"

    TU_FILE_THRESHOLD = 32

    def command(self, revision, tus, objects=None, *, tu_file=None):
        if self.backend == "host":
            return (backends.host_judge_command(revision, tus, repo_root=self.repo, objects=objects, tu_file=tu_file),
                    self._host_env())
        if self.backend == "wsl":
            env = backends.judge_environment(self.config, repo_git_dir=self.git_dir, retail=self.retail,
                                             convert=backends.wsl_path)
            return backends.wsl_judge_command(revision, tus, env, repo_root=self.repo, objects=objects, tu_file=tu_file), None
        if self.backend == "docker":
            return backends.docker_judge_command(revision, tus, self.config, repo_root=self.repo,
                                                 git_common_dir=self.git_dir, image=self.image,
                                                 objects=objects, tu_file=tu_file), None
        raise SetupError(f"backend {self.backend!r} cannot run the judge")

    def _host_env(self):
        state = Path(os.environ.get("BFME_JUDGE_STATE", Path.home() / ".cache/bfme2-judge"))
        names = HOST_ENV + (WINDOWS_HOST_ENV if self.native_windows else ())
        env = {k: os.environ[k] for k in names if k in os.environ}
        env.update(backends.judge_environment(self.config, repo_git_dir=self.git_dir, retail=self.retail, state=state))
        if self.native_windows:
            try:
                backends.windows_demangler_environment(env, run=self.run)
            except ValueError as err:
                raise SetupError(str(err)) from err
            return env
        self._initialize_wine(env)
        return env

    def _initialize_wine(self, env):
        prefix = Path(env["BFME_JUDGE_WINEPREFIX"])
        if not prefix.name:
            raise SetupError(f"invalid Wine prefix path {prefix}")
        pending = prefix / ".bfme-boot-pending"
        ready = lambda: (prefix / "dosdevices/z:").exists() and not pending.exists()
        if ready():
            return
        try:
            with _prefix_lock(prefix.parent / f".{prefix.name}.lock"):
                if ready():
                    return
                prefix.mkdir(parents=True, exist_ok=True)
                pending.mkdir(exist_ok=True)
                opts = dict(env={**env, "WINEPREFIX": str(prefix), "WINEDEBUG": "-all"},
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                deadline = time.monotonic() + WINE_BOOT_TIMEOUT
                for cmd in (["wineboot", "-i"], ["wineserver", "-w"]):
                    rem = deadline - time.monotonic()
                    fail = f"{cmd[0]} timed out after {WINE_BOOT_TIMEOUT}s initializing the Wine prefix {prefix}"
                    if rem <= 0:
                        raise SetupError(fail)
                    try:
                        done = self.run(cmd, timeout=rem, **opts)
                    except subprocess.TimeoutExpired as err:
                        raise SetupError(fail) from err
                    except OSError as err:
                        raise SetupError(f"cannot start {cmd[0]} to initialize the Wine prefix {prefix}: {err}") from err
                    if done.returncode:
                        raise SetupError(f"{cmd[0]} failed to initialize the Wine prefix {prefix}")
                pending.rmdir()
        except OSError as err:
            raise SetupError(f"cannot initialize the Wine prefix {prefix}: {err}") from err

    def __call__(self, revision, tus, objects=None, *, tu_file=None):
        """Judge TUS; OBJECTS, when given, is an existing directory that receives their COFF objects."""
        argv, env = (self.command(revision, tus, objects, tu_file=tu_file)
                     if tu_file is not None else self.command(revision, tus, objects))
        return self.invoke(revision, argv, env)

    def invoke(self, revision, argv, env):
        done = self.run(argv, env=env, capture_output=True, text=True, cwd=str(self.repo))
        if done.returncode:
            tail = "\n".join((done.stderr or done.stdout or "").strip().splitlines()[-15:])
            raise SetupError(f"judge.py exited {done.returncode} on {revision[:12]}:\n{tail}")
        return parse_judge_output(done.stdout)

    def can_overlap(self, plan):
        units = len(plan.affected)
        if (type(self) is not JudgeRunner or self.backend != "host" or units > NARROW_UNITS
                or os.environ.get("BFME_PRECHECK_SERIAL") == "1"):
            return False
        if os.environ.get("JUDGE_CACHE") != "0" and not set(plan.affected).issubset(plan.changed):
            return False
        try:
            return 2 * units <= int(os.environ.get("JUDGE_WORKERS", "12"))
        except ValueError:
            return False

    def can_pair_process(self, plan):
        """True when both revisions can run in one judge.py --paired process (one ledger/PE/STLport load)."""
        if type(self) is not JudgeRunner or self.run is not subprocess.run:
            return False
        if self.backend not in ("host", "wsl") or os.environ.get("BFME_PRECHECK_SERIAL") == "1":
            return False
        return bool(plan.affected)

    def run_paired(self, base, head, tus, base_objects=None, head_objects=None, *, tu_file=None):
        """Judge BASE and HEAD in one judge.py --paired invocation, preserving exact side order."""
        if self.backend == "host":
            argv = backends.host_paired_judge_command(
                base, head, tus, repo_root=self.repo,
                base_objects=base_objects, head_objects=head_objects, tu_file=tu_file,
            )
            env = self._host_env()
        elif self.backend == "wsl":
            wenv = backends.judge_environment(self.config, repo_git_dir=self.git_dir, retail=self.retail,
                                              convert=backends.wsl_path)
            argv = backends.wsl_paired_judge_command(
                base, head, tus, wenv, repo_root=self.repo,
                base_objects=base_objects, head_objects=head_objects, tu_file=tu_file,
            )
            env = None
        else:
            raise SetupError(f"backend {self.backend!r} does not support paired judge execution")
        done = self.run(argv, env=env, capture_output=True, text=True, cwd=str(self.repo))
        if done.returncode:
            tail = "\n".join((done.stderr or done.stdout or "").strip().splitlines()[-15:])
            raise SetupError(f"judge.py --paired exited {done.returncode} on {base[:12]}..{head[:12]}:\n{tail}")
        return parse_paired_judge_output(done.stdout)

    def host_pair(self, sides, tus, *, tu_file=None):
        """Judge both (revision, objects) SIDES at once. The results keep the order of SIDES."""
        env = self._host_env()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(self.invoke, revision,
                                backends.host_judge_command(revision, tus, repo_root=self.repo,
                                                            objects=objects, tu_file=tu_file),
                                env.copy()) for revision, objects in sides]
            return [job.result() for job in jobs]


def results_table(document):
    table = {}
    for item in document["results"]:
        for k in ("expected", "verification_blockers", "gates", "rows"):
            item.setdefault(k, [])
        table[item["tu"]] = item
    return table


def label(before, after, error, *, before_proof=None, after_proof=None):
    if error or after == "COMPILE_ERROR":
        return "COMPILE ERROR"
    if after == "MATCH":
        if before == "MATCH" and before_proof == "proven" and after_proof is not None and after_proof != "proven":
            return "MISMATCH (lost proof)"
        if after_proof == "unproven":
            return "PASS (unproven refs)" if before == "MATCH" else "PASS (gained, unproven refs)"
        return "PASS" if before == "MATCH" else "PASS (gained)"
    return "MISMATCH (lost MATCH)" if before == "MATCH" else "MISMATCH"


def function_rows(old, new, changed):
    """Per-function lines: every owned row of a changed unit, and changed owned/emitted rows of includer-only units."""
    lines = []
    for tu in sorted(new):
        before = {r["rva"]: r for r in old.get(tu, {}).get("rows", [])}
        for row in new[tu]["rows"]:
            prior_row = before.get(row["rva"], {})
            prior = prior_row.get("status", "MISSING")
            prior_proof = prior_row.get("proof")
            after_proof = row.get("proof")
            if tu not in changed and prior == row["status"] and prior_proof == after_proof:
                continue
            name = row.get("name") or row.get("symbol") or ""
            lines.append({"tu": tu, "rva": row["rva"], "name": name, "before": prior, "after": row["status"],
                          "label": label(prior, row["status"], new[tu].get("error"),
                                         before_proof=prior_proof, after_proof=after_proof)})
        for rva in sorted(set(before) - {row["rva"] for row in new[tu]["rows"]}):
            lines.append({"tu": tu, "rva": rva, "name": before[rva].get("name", ""), "before": before[rva]["status"],
                          "after": "absent", "label": "MISMATCH (row removed)"})
        old_exp = {row["rva"]: row for row in old.get(tu, {}).get("expected", []) if "rva" in row}
        new_exp = {row["rva"]: row for row in new[tu].get("expected", []) if "rva" in row}
        for rva in sorted(set(old_exp) | set(new_exp)):
            prior = old_exp.get(rva, {}).get("status", "absent")
            after = new_exp.get(rva, {}).get("status", "absent")
            if prior == after:
                continue
            row = new_exp.get(rva) or old_exp[rva]
            name = row.get("name") or row.get("symbol") or ""
            lbl = "MISMATCH (emitted removed)" if after == "absent" else label(prior, after, new[tu].get("error"))
            lines.append({"tu": tu, "rva": rva, "name": name, "kind": "emitted",
                          "before": prior, "after": after, "label": lbl})
    return lines


def _is_compile_timeout(item):
    if item.get("compile_timed_out"):
        return True
    err = item.get("error")
    return isinstance(err, str) and "timed out" in err.lower()


def judge_verdict(old_doc, new_doc, changed, *, work=None, modules=None):
    _intake, compare, *_ = modules or ci_modules()
    old, new = results_table(old_doc), results_table(new_doc)
    missing = sorted(set(old) ^ set(new))
    if missing:
        raise SetupError("judge results cover different units on base and head: " + ", ".join(missing))
    timed_out = sorted({tu for side in (old, new) for tu, item in side.items() if _is_compile_timeout(item)})
    if timed_out:
        raise SetupError("compiler timed out on " + ", ".join(timed_out[:5]) + "; rerun precheck")
    if work is not None:
        reader = backends.ObjectReader()
        compare.attach_blockers(reader, work / "base", old, include_symbols=False)
        compare.attach_blockers(reader, work / "head", new, baseline=old, include_symbols=True)
    counts, rules, hints = compare.reduction(compare.index(old), compare.index(new))
    rules = set(rules)
    errors = {}
    for tu, item in new.items():
        if item.get("error"):
            errors[tu] = item["error"]
        elif any(r.get("status") == "COMPILE_ERROR" for r in item.get("rows", [])):
            errors[tu] = "compiler failed without diagnostics"
    if errors and not (rules & {"compile", "compiler-error", "new_compiler_errors", "head-compile-error"}):
        rules.add("head-compile-error")
    return {"counts": counts, "rules": sorted(rules), "hints": list(dict.fromkeys(hints))[:8],
            "functions": function_rows(old, new, set(changed)),
            "errors": errors}


def judge_sides(judge, base, head, plan):
    """Judge both revisions and compare them; their objects live only as long as the comparison."""
    if type(judge) is JudgeRunner and judge.run is subprocess.run:
        verify_retail_image(judge.retail)
    with tempfile.TemporaryDirectory(prefix="bfme2-precheck-") as scratch:
        work = Path(scratch).resolve()  # WSL cannot follow a Windows 8.3 short name
        sides = [(base, work / "base" / "obj"), (head, work / "head" / "obj")]
        for _, objects in sides:
            objects.mkdir(parents=True)
        tu_file = None
        if isinstance(judge, JudgeRunner) and len(plan.affected) > JudgeRunner.TU_FILE_THRESHOLD:
            tu_file = work / "tus.txt"
            tu_file.write_text("\n".join(plan.affected) + "\n", encoding="utf-8")
        if isinstance(judge, JudgeRunner) and judge.can_pair_process(plan):
            docs = judge.run_paired(base, head, plan.affected, sides[0][1], sides[1][1], tu_file=tu_file)
        elif isinstance(judge, JudgeRunner) and judge.can_overlap(plan):
            docs = judge.host_pair(sides, plan.affected, tu_file=tu_file)
        elif isinstance(judge, JudgeRunner) and tu_file is not None:
            docs = [judge(revision, plan.affected, objects, tu_file=tu_file) for revision, objects in sides]
        else:
            docs = [judge(revision, plan.affected, objects) for revision, objects in sides]
        bound = isinstance(judge, JudgeRunner)
        if len(docs) != len(sides):
            raise SetupError("expected one judgment for each revision")
        for (rev, _), doc in zip(sides, docs):
            if bound and doc.get("summary", {}).get("sha") != rev:
                raise SetupError(f"judge results do not identify revision {rev[:12]}")
            if sorted(item["tu"] for item in doc["results"]) != sorted(plan.affected):
                raise SetupError(f"judge results do not cover the requested units on {rev[:12]}")
        if bound:
            old, new = (d["summary"].get("verdict_sha256") for d in docs)
            if not isinstance(old, str) or not re.fullmatch(r"[0-9a-f]{64}", old) or new != old:
                raise SetupError("missing or inconsistent judge verdict identity between revisions")
        return judge_verdict(*docs, plan.changed, work=work)


def export_sources(repo, revision, destination):
    data = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", revision, "--", "src", "include"], capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(destination, filter="data")


def compile_verdict(backend, repo, plan, *, compile_unit=backends.compile_unit, export=export_sources):
    outcome = {}
    with tempfile.TemporaryDirectory(prefix="bfme2-precheck-") as scratch:
        jobs = {side: Path(scratch) / side for side in ("base", "head")}
        if export is export_sources and os.environ.get("BFME_PRECHECK_SERIAL") != "1":
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                futs = [pool.submit(export, repo, rev, jobs[side])
                        for side, rev in (("base", plan.base), ("head", plan.head))]
                for fut in futs:
                    fut.result()
        else:
            for side, revision in (("base", plan.base), ("head", plan.head)):
                export(repo, revision, jobs[side])

        use_threads = (compile_unit is backends.compile_unit
                       and os.environ.get("BFME_PRECHECK_SERIAL") != "1"
                       and len(plan.affected) > 1)
        if use_threads:
            workers = max(1, min(4, os.cpu_count() or 1, len(plan.affected) * 2))
            tasks = [(side, tu) for side in ("base", "head") for tu in plan.affected]
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                futs = {(side, tu): pool.submit(compile_unit, backend, jobs[side], tu)
                        for side, tu in tasks}
                for (side, tu), fut in futs.items():
                    outcome.setdefault(tu, {})[side] = fut.result()
        else:
            for side in ("base", "head"):
                for tu in plan.affected:
                    outcome.setdefault(tu, {})[side] = compile_unit(backend, jobs[side], tu)
    regressions = sorted(tu for tu, sides in outcome.items() if sides["base"][0] and not sides["head"][0])
    head_errors = sorted(tu for tu, sides in outcome.items() if not sides["head"][0])
    rules = ["compile"] if regressions else (["head-compile-error"] if head_errors else [])
    return {"units": {tu: {"base": "OK" if s["base"][0] else "COMPILE ERROR",
                           "head": "OK" if s["head"][0] else "COMPILE ERROR",
                           "diagnostics": s["head"][1]} for tu, s in sorted(outcome.items())},
            "rules": rules, "regressions": regressions, "head_errors": head_errors}


# ---------------------------------------------------------------------------
# Orchestration


def load_toolchain(config_file, *, auto_setup=True, force_setup=False):
    path = Path(config_file) if config_file else verify_toolchain.config_path()
    if force_setup or (auto_setup and not path.is_file() and config_file is None):
        try:
            setup_toolchain.setup(config_file=path)
        except (setup_toolchain.ToolchainSetupError, verify_toolchain.ManifestError, OSError, ValueError) as err:
            raise SetupError(f"automatic VC++ 7.1 toolchain setup failed: {err}\nRun `python3 tools/local_check/setup_toolchain.py` to retry.") from err
    if not path.is_file():
        raise SetupError(f"no toolchain configuration at {path}. Run: python3 tools/local_check/setup_toolchain.py")
    config = verify_toolchain.load_config(path)
    report = verify_toolchain.verify(verify_toolchain.roots_from_config(config), verify_toolchain.load_manifest(), binaries_only=True)
    if not report.ok:
        raise SetupError("the configured compiler no longer matches docs/compiler-image.md:\n  " + "\n  ".join(report.errors))
    return config


def compiler_backend(kind, config):
    roots = verify_toolchain.roots_from_config(config).resolved()
    runner = roots.runner
    prefix = Path(os.environ.get("BFME_JUDGE_WINEPREFIX", Path.home() / ".cache/bfme2-judge/wine"))
    return backends.CompilerBackend(
        kind, roots, overlay=roots.overlay,
        stlport45=runner / "vendor/stlport" if runner else None,
        allocator=roots.allocator or (runner / "reference/shims/bfmealloc_alloconly" if runner else None),
        wineprefix=prefix if kind == "wine" else None,
    )


def ensure_image(image, *, run=subprocess.run, build=False):
    if run(["docker", "image", "inspect", image], capture_output=True).returncode == 0 and not build:
        return
    print(f"Building {image} from tools/local_check/Dockerfile (no Microsoft files enter the image)...")
    if run(backends.docker_build_command(image=image)).returncode:
        raise SetupError("docker build failed")


def print_report(plan, verdict, compile_only):
    print(f"Units: {len(plan.affected)} affected by {len(plan.changed)} changed source file(s); Boat route: {plan.route}")
    if compile_only:
        for tu, u in verdict["units"].items():
            print(f"  {u['head']:<13} {tu} (base {u['base']})")
            if u["head"] != "OK":
                for l in u["diagnostics"][:10]: print("      " + l)
        print("Compile-only: byte matches are not compared; run a judge backend before relying on a MATCH.")
    else:
        for r in verdict["functions"]:
            print(f"  {r['label']:<22} {r['tu']} {r['rva']} {r['name']} ({r['before']} -> {r['after']})")
        for tu, err in verdict["errors"].items():
            print(f"  COMPILE ERROR {tu}:\n      " + "\n      ".join(str(err).splitlines()[:10]))
        print("Gained %(gained)d; lost credit %(lost_credit)d, proof %(lost_proof)d, verified %(lost_verified)d; "
              "new compile errors %(new_compiler_errors)d; new source gates %(new_source_gates)d" % verdict["counts"])
        for h in verdict["hints"]: print("  - " + h)
    if verdict["rules"]:
        print("REGRESSION: " + ", ".join(verdict["rules"]))
        if not compile_only and plan.changed:
            sample = next((p for p in plan.changed if p.startswith("src/")), plan.affected[0])
            print(f"Tip: inspect exact byte/asm diffs locally before pushing (e.g. judge.py --diff HEAD {sample}).")
    else:
        print("PASS: no regression against the base.")


def build_parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", default="origin/main")
    p.add_argument("--head", default="HEAD")
    p.add_argument("--backend", default="auto", choices=("auto", "host", "wsl", "docker", "native", "wine"))
    p.add_argument("--compile-only", action="store_true")
    p.add_argument("--skip-gate", action="store_true")
    p.add_argument("--setup", action="store_true")
    p.add_argument("--no-auto-setup", action="store_true")
    p.add_argument("--image", default=backends.DEFAULT_IMAGE)
    p.add_argument("--build-image", action="store_true")
    p.add_argument("--config", type=Path)
    p.add_argument("--json", type=Path)
    return p


def _has_local_demangler(config, repo):
    cfg = config.get("demangler")
    return bool((cfg and Path(cfg).is_file()) or (Path(repo) / "tools/judge/bin/demangle").is_file())


def overlap_scans(changes):
    """Share the source gate's time with one independent dependency walk."""
    if (sys.platform not in ("linux", "win32") or os.environ.get("BFME_PRECHECK_SERIAL") == "1"
            or not 1 <= len(changes) <= 60
            or any(k != "M" or not p.startswith(("src/", "include/")) for k, p in changes)):
        return False
    try:
        cpus = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else (os.cpu_count() or 1)
        return min(cpus, int(os.environ.get("JUDGE_WORKERS", "12"))) >= 2
    except (OSError, ValueError, AttributeError):
        return False


def inspect_changes(repo, base, head, skip_gate, gate, header_preview, planner):
    changes = None
    def check():
        st, rep = gate(repo, base, head)
        if st != "pass":
            print(rep); print(f"GATE {st.upper()}: fix the source rules before spending a Boat run."); return False
        print("Gate: pass")
        if has_changed_headers(repo, base, head, changes=changes):
            hp_st, hp_rep = header_preview(repo, base, head)
            if hp_rep: print(hp_rep)
            if hp_st != "pass":
                print(f"HEADER PREVIEW {hp_st.upper()}: fix the header source rules before spending a Boat run."); return False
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
            for rule, loc in plan.refusals:
                print(f"REFUSED by Boat intake: {rule}" + (f" ({loc})" if loc else ""))
            return 1
        if not plan.affected:
            print("No source change to measure."); return 0
        backend = backends.default_backend(compile_only=args.compile_only) if args.backend == "auto" else args.backend
        compile_only = args.compile_only or backend in ("native", "wine")
        config = toolchain(args.config, auto_setup=not args.no_auto_setup, force_setup=args.setup) if toolchain is load_toolchain else toolchain(args.config)
        if args.backend == "auto" and backend == "host" and not _has_local_demangler(config, repo) and shutil.which("docker"):
            backend = "docker"
        if compile_only:
            verdict = compile_verdict(compiler_factory(backend, config), repo, plan)
        else:
            check_local_main(repo, base)
            if backend == "docker":
                ensure_image(args.image, run=run, build=args.build_image)
            verdict = judge_sides(judge_factory(backend, config, repo, image=args.image), base, head, plan)
    except SetupError as err:
        print(f"precheck: {err}", file=sys.stderr); return 2
    print_report(plan, verdict, compile_only)
    if args.json:
        args.json.write_text(json.dumps({"base": base, "head": head, "backend": backend,
                                         "changed": plan.changed, "affected": plan.affected, **verdict}, indent=2, default=list) + "\n", encoding="utf-8")
    return 1 if verdict["rules"] else 0


if __name__ == "__main__":
    sys.exit(main())
