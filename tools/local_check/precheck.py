#!/usr/bin/env python3
"""One-command local PR pre-flight: source gate, affected units, judge, regression diff."""
import argparse, concurrent.futures, errno, io, json, os, re, shutil, subprocess, sys, tarfile, tempfile, time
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
HOST_ENV = ("PATH", "HOME", "USER", "LOGNAME", "TMPDIR", "DISPLAY", "XDG_RUNTIME_DIR", "JUDGE_WORKERS", "JUDGE_CACHE")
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
        run([sys.executable, str(REPO_ROOT / "tools/gates/gate.py"), str(repo), base, head,
             "--json", str(res_p), "--report", str(rep_p)], capture_output=True, text=True)
        try:
            return json.loads(res_p.read_text(encoding="utf-8"))["status"], rep_p.read_text(encoding="utf-8")
        except (OSError, ValueError, KeyError):
            return "error", "The gate wrote no result."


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


class JudgeRunner:
    def __init__(self, backend, config, repo, *, image=backends.DEFAULT_IMAGE, run=subprocess.run):
        self.backend, self.config, self.repo, self.image, self.run = backend, config, Path(repo), image, run
        self.git_dir = git_common_dir(repo)
        self.retail = self.repo / "baseline/game.dat"

    def command(self, revision, tus, objects=None):
        if self.backend == "host":
            return backends.host_judge_command(revision, tus, repo_root=self.repo, objects=objects), self._host_env()
        if self.backend == "wsl":
            env = backends.judge_environment(self.config, repo_git_dir=self.git_dir, retail=self.retail, convert=backends.wsl_path)
            return backends.wsl_judge_command(revision, tus, env, repo_root=self.repo, objects=objects), None
        if self.backend == "docker":
            return backends.docker_judge_command(revision, tus, self.config, repo_root=self.repo, git_common_dir=self.git_dir, image=self.image, objects=objects), None
        raise SetupError(f"backend {self.backend!r} cannot run the judge")

    def _host_env(self):
        state = Path(os.environ.get("BFME_JUDGE_STATE", Path.home() / ".cache/bfme2-judge"))
        env = {k: os.environ[k] for k in HOST_ENV if k in os.environ}
        env.update(backends.judge_environment(self.config, repo_git_dir=self.git_dir, retail=self.retail, state=state))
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

    def __call__(self, revision, tus, objects=None):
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
        if (type(self) is not JudgeRunner or self.backend != "host" or units > NARROW_UNITS
                or os.environ.get("BFME_PRECHECK_SERIAL") == "1"):
            return False
        if os.environ.get("JUDGE_CACHE") != "0" and not set(plan.affected).issubset(plan.changed):
            return False
        try:
            return 2 * units <= int(os.environ.get("JUDGE_WORKERS", "12"))
        except ValueError:
            return False

    def host_pair(self, sides, tus):
        env = self._host_env()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(self.invoke, rev, backends.host_judge_command(rev, tus, repo_root=self.repo, objects=obj), env.copy())
                    for rev, obj in sides]
            return [j.result() for j in jobs]


def results_table(document):
    table = {}
    for item in document["results"]:
        for k in ("expected", "verification_blockers", "gates", "rows"):
            item.setdefault(k, [])
        table[item["tu"]] = item
    return table


def label(before, after, error):
    if error or after == "COMPILE_ERROR":
        return "COMPILE ERROR"
    if after == "MATCH":
        return "PASS" if before == "MATCH" else "PASS (gained)"
    return "MISMATCH (lost MATCH)" if before == "MATCH" else "MISMATCH"


def function_rows(old, new, changed):
    lines = []
    for tu in sorted(new):
        before = {r["rva"]: r for r in old.get(tu, {}).get("rows", [])}
        for row in new[tu]["rows"]:
            prior = before.get(row["rva"], {}).get("status", "MISSING")
            if tu not in changed and prior == row["status"]:
                continue
            lines.append({"tu": tu, "rva": row["rva"], "name": row.get("name") or row.get("symbol") or "",
                          "before": prior, "after": row["status"], "label": label(prior, row["status"], new[tu].get("error"))})
        for rva in sorted(set(before) - {r["rva"] for r in new[tu]["rows"]}):
            lines.append({"tu": tu, "rva": rva, "name": before[rva].get("name", ""),
                          "before": before[rva]["status"], "after": "absent", "label": "MISMATCH (row removed)"})
    return lines


def judge_verdict(old_doc, new_doc, changed, *, work=None, modules=None):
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
    with tempfile.TemporaryDirectory(prefix="bfme2-precheck-") as scratch:
        work = Path(scratch).resolve()
        sides = [(base, work / "base/obj"), (head, work / "head/obj")]
        for _, obj in sides:
            obj.mkdir(parents=True)
        docs = judge.host_pair(sides, plan.affected) if (isinstance(judge, JudgeRunner) and judge.can_overlap(plan)) else [judge(r, plan.affected, o) for r, o in sides]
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
        for side, rev in (("base", plan.base), ("head", plan.head)):
            job = Path(scratch) / side
            export(repo, rev, job)
            for tu in plan.affected:
                outcome.setdefault(tu, {})[side] = compile_unit(backend, job, tu)
    regs = sorted(tu for tu, s in outcome.items() if s["base"][0] and not s["head"][0])
    return {"units": {tu: {"base": "OK" if s["base"][0] else "COMPILE ERROR",
                           "head": "OK" if s["head"][0] else "COMPILE ERROR", "diagnostics": s["head"][1]}
                      for tu, s in sorted(outcome.items())},
            "rules": ["compile"] if regs else [], "regressions": regs}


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
    if (sys.platform != "linux" or os.environ.get("BFME_PRECHECK_SERIAL") == "1"
            or not 1 <= len(changes) <= 60
            or any(k != "M" or not p.startswith(("src/", "include/")) for k, p in changes)):
        return False
    try:
        return min(len(os.sched_getaffinity(0)), int(os.environ.get("JUDGE_WORKERS", "12"))) >= 2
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
