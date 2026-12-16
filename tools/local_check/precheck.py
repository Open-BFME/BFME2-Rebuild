#!/usr/bin/env python3
"""One-command local pull-request pre-flight: source gate, affected units, judge, regression diff.

usage:
  precheck.py [--base origin/main] [--head HEAD] [--backend auto|host|wsl|docker|native|wine]
              [--compile-only] [--skip-gate | --gate-json FILE] [--image NAME] [--build-image] [--config FILE]
              [--json FILE] [--cleanup [--trusted-batch-preview [--attested-drift]]] [--working-tree]
              [--cleanup-class none|class-A|class-B|class-C|attested-drift|promote] [--profile] [--boy-scout]
  precheck.py --pick-cleanup [--tier defects|promote|class-b|all] [--shard K/N] [--limit N] [--json FILE]

Steps, mirroring the hosted BFME II / Boat check:
  1. tools/gates/gate.py (G1-G8) on merge-base(base, head)..head; any failure stops here.
     --gate-json reads a gate.py --json receipt instead of running the gate; the receipt must name this exact
     base and head tree and the policy digest recomputed from this checkout, with G1-G8 each present once,
     coherent statuses and no error or blocked gate. Header preview and the ordinary gain checks still run.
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

Cleanup mode (--cleanup; judge backends only, never --compile-only, native or wine):
  - every affected unit's base and head objects must be whole-object COFF identical
    (tools/local_check/coff_identity.py, checked before the temporary objects are deleted); an empty
    unit set is refused, never counted as 0/0;
  - no PARTIAL row may drop more than one tenth of a percent (integer tenths, keyed by RVA and paired
    symbol), become MISSING, MISNAMED, WRONG_REFERENCE, COMPILE_ERROR or UNKNOWN_RVA, or disappear, and
    no MATCH, proof or VERIFIED object may be lost;
  - member renames are the source gate's: G8 refuses a typed OFFSET_SHAPED member that leaves its class
    without a base-tree config/member_names.tsv row, and a non-offset member added to include/Draft/.
  --trusted-batch-preview applies only the maintainer lane's G1-passing G6 file-count waiver (a local
  preview; the hosted lane decides). --attested-drift (with it) reports object drift instead of failing
  and lets a PARTIAL row under 25.0% be deleted, as the repository owner's attested batches may.
  --working-tree measures uncommitted edits through a temporary Git index: diagnostic only, it never
  certifies a cleanup.

--cleanup-class CLASS (judge backends only) previews the hosted rules of the pull request's `Cleanup:` trailer:
every PARTIAL row keeps its score within one tenth and its status (partial-regression), and each unit's base and
head objects go through tools/judge/binary_model.compare_object_drift with the hosted strict-versus-ordinary
resolution (compact_extras.evaluate_object_drift): class-A and class-C need whole-object identity, class-B (or a
change with no newly matched function) needs no strict unexplained unit, attested-drift waives drift (only the
repository owner's approved batch gets that hosted), and none or promote need no ordinary unexplained unit.

--pick-cleanup lists work from the checked-out base: Priority-0 FIX_KNOWN_DEFECTS first (WRONG_REFERENCE,
MISNAMED, PARTIAL, unproven MATCH, then objects to VERIFY, read from the published state branch), then
maintainer-approved PROMOTE Drafts. Class B stays closed while CLASS_B_ENABLED is False. Open pull requests
are excluded through a paginated GitHub query (another picker may still take the same item before you claim it).

Exit status: 0 no regression, 1 gate failure, refusal or regression, 2 setup problem.
A local run supplies no GitHub status and no landing approval; the hosted check stays authoritative.
"""
import argparse
import concurrent.futures
import errno
import functools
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
import types
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import backends, coff_identity, setup_toolchain, verify_toolchain  # noqa: E402

CI_PATHS = [REPO_ROOT / "ci/managed-check", REPO_ROOT / "ci/managed-nt2", REPO_ROOT / "tools/gates"]
JUDGE_PATH = REPO_ROOT / "tools/judge"
# The pull request `Cleanup:` classes the hosted check resolves (fork_admission.classify_policy); none is ordinary.
CLEANUP_CLASSES = ("none", "class-A", "class-B", "class-C", "attested-drift", "promote")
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
UPSTREAM = "Open-BFME/BFME2-Rebuild"
GATE_IDS = tuple(f"G{n}" for n in range(1, 9))
G6_SCOPE_MESSAGE = "source files contain real changes beyond Draft include/use updates"
CLEANUP_BACKENDS = ("host", "wsl", "docker")
PARTIAL_LOSS = frozenset({"MISSING", "MISNAMED", "WRONG_REFERENCE", "COMPILE_ERROR", "UNKNOWN_RVA"})
PARTIAL_TOLERANCE_TENTHS = 1
JUNK_PARTIAL_PCT = 25.0
# Class B (compile-and-iterate cleanup by autonomous agents) opens only after the hosted object-drift and
# partial-regression checks are enforced and calibrated. Flip this in a reviewed pull request, never locally.
CLASS_B_ENABLED = False
CLASS_B_SOFT_CAP = 0.25
PICK_TIERS = ("defects", "promote", "class-b", "all")
DEFECT_TIERS = ("WRONG_REFERENCE", "MISNAMED", "PARTIAL", "UNPROVEN_MATCH", "VERIFY")
MAX_PROMOTE_OPEN = 2
SDK_SUBTREES = {"dxsdk": "tools/dx/Include", "platformsdk": "tools/vc/Vc7/PlatformSDK"}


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


def _gate_module():
    gates_dir = REPO_ROOT / "tools/gates"
    if str(gates_dir) not in sys.path:
        sys.path.insert(0, str(gates_dir))
    import gate as gate_module  # noqa: E402
    return gate_module


def trusted_batch_waiver(result):
    """The maintainer trusted-batch lane's only waiver (tools/gates/workflow.py evaluate_bound): with G1 passing,
    drop G6's file-count findings; G6 passes when nothing else is left. Returns (result, waived)."""
    gates = {g["id"]: g for g in result.get("gates", [])}
    if gates.get("G1", {}).get("status") != "pass" or gates.get("G6", {}).get("status") == "pass" or "G6" not in gates:
        return result, False
    kept = [f for f in gates["G6"].get("findings", []) if G6_SCOPE_MESSAGE not in f.get("message", "")]
    g6 = {**gates["G6"], "findings": kept, "status": "pass" if not kept else gates["G6"]["status"]}
    items = [g6 if g["id"] == "G6" else g for g in result["gates"]]
    status = "pass" if all(g["status"] == "pass" for g in items) else "fail"
    return {**result, "gates": items, "status": status}, len(kept) != len(gates["G6"].get("findings", []))


def _gate_outcome(result, trusted_batch):
    note = ""
    if trusted_batch:
        result, waived = trusted_batch_waiver(result)
        if waived:
            note = ("LOCAL PREVIEW: trusted-batch G6 file-count waiver applied (maintainer trusted-batch lane only; "
                    "public pull requests keep the G6 limit and the hosted lane decides).\n")
    return result["status"], note + _gate_module().report(result)


def run_gate(repo, base, head, *, run=subprocess.run, trusted_batch=False):
    with tempfile.TemporaryDirectory(prefix="bfme2-gate-") as scratch:
        res_p, rep_p = Path(scratch) / "gate.json", Path(scratch) / "gate.md"
        done = run([sys.executable, str(REPO_ROOT / "tools" / "gates" / "gate.py"), str(repo), base, head,
                    "--json", str(res_p), "--report", str(rep_p)], capture_output=True, text=True)
        try:
            result = json.loads(res_p.read_text(encoding="utf-8"))
            if trusted_batch and result.get("status") in ("pass", "fail"):
                return _gate_outcome(result, True)
            return result["status"], rep_p.read_text(encoding="utf-8")
        except (OSError, ValueError, KeyError):
            detail = ""
            if done is not None:
                tail = "\n".join((getattr(done, "stderr", "") or getattr(done, "stdout", "") or "").strip().splitlines()[-15:])
                if tail:
                    detail = f"\n{tail}"
            return "error", f"The gate wrote no result.{detail}"


def verify_gate_receipt(result, repo, base, head, *, config=None):
    """Raise SetupError unless RESULT is a complete gate.py receipt for exactly this base, head and policy."""
    if not isinstance(result, dict):
        raise SetupError("gate receipt is not a JSON object")
    gates = result.get("gates")
    if not isinstance(gates, list) or [g.get("id") for g in gates if isinstance(g, dict)] != list(GATE_IDS):
        raise SetupError("gate receipt must list G1-G8 exactly once, in order")
    statuses = [g.get("status") for g in gates]
    if any(s not in ("pass", "fail") for s in statuses):
        raise SetupError("gate receipt has an error or blocked gate (" + ", ".join(
            f"{g['id']}={g.get('status')}" for g in gates if g.get("status") not in ("pass", "fail")) + ")")
    if result.get("status") not in ("pass", "fail") or (result["status"] == "pass") != all(s == "pass" for s in statuses):
        raise SetupError("gate receipt status does not agree with its gates")
    if any(g.get("findings") for g in gates if g["status"] == "pass"):
        raise SetupError("gate receipt passes a gate that carries findings")
    if any(not g.get("findings") for g in gates if g["status"] == "fail"):
        raise SetupError("gate receipt fails a gate without naming a finding")
    if result.get("base_tree") != git(repo, "rev-parse", base + "^{tree}"):
        raise SetupError("gate receipt base tree is not the merge base's tree")
    if result.get("head_tree") != git(repo, "rev-parse", head + "^{tree}"):
        raise SetupError("gate receipt head tree is not the head's tree")
    digest = _gate_module().policy_digest(config or REPO_ROOT / "tools/gates/config.json")
    if result.get("policy_sha256") != digest:
        raise SetupError("gate receipt policy digest differs from this checkout's tools/gates policy")


def receipt_gate(path, repo, base, head, *, trusted_batch=False):
    try:
        result = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        raise SetupError(f"cannot read gate receipt {path}: {err}") from err
    verify_gate_receipt(result, repo, base, head)
    status, report = _gate_outcome(result, trusted_batch)
    return status, f"(gate receipt {Path(path).name})\n" + report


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
            if tu not in changed and prior == row["status"] and prior_proof == after_proof and tenths(prior_row) == tenths(row):
                continue
            name = row.get("name") or row.get("symbol") or ""
            text = label(prior, row["status"], new[tu].get("error"), before_proof=prior_proof, after_proof=after_proof)
            if (prior == row["status"] and prior != "MATCH" and prior_proof == after_proof and not new[tu].get("error")
                    and tenths(prior_row) == tenths(row)):
                text = unchanged_label(row)
            lines.append({"tu": tu, "rva": row["rva"], "name": name, "before": prior, "after": row["status"],
                          "label": text})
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


def tenths(row):
    """A row's match percentage in integer tenths (PARTIAL comparisons never use floats)."""
    try:
        return round(float(row.get("pct", 100.0 if row.get("status") == "MATCH" else 0.0)) * 10)
    except (TypeError, ValueError):
        return 0


def unchanged_label(row):
    if row.get("status") == "PARTIAL":
        return f"UNCHANGED (PARTIAL {tenths(row) / 10:.1f}%)"
    return f"UNCHANGED ({row.get('status')})"


def partial_regressions(old, new, *, attested=False, require_same_symbol=False, strict=False):
    """Every PARTIAL row of every unit, using hosted sibling re-pair and attested-junk semantics.
    When STRICT is true (explicit --cleanup-class hosted preview), incomplete paired evidence (a one-sided
    row or UNKNOWN_RVA) fails closed before any attested-junk exception is considered."""
    for path in CI_PATHS:
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    import compare  # noqa: E402
    findings, allowed = [], []
    for tu in sorted(old):
        before_facts = {}
        for row in old[tu].get("rows", []):
            rva = row.get("rva")
            if isinstance(rva, str):
                before_facts[int(rva, 16)] = (row.get("status"), tenths(row), row.get("symbol") or None)
        after_facts = {}
        for row in new.get(tu, {}).get("rows", []):
            rva = row.get("rva")
            if isinstance(rva, str):
                after_facts[int(rva, 16)] = (row.get("status"), tenths(row), row.get("symbol") or None)
        tu_strict = strict and not old[tu].get("error") and not new.get(tu, {}).get("error")
        try:
            tu_found, tu_excused = compare.tu_partial_findings(
                tu, before_facts, after_facts, trusted=attested, strict=tu_strict)
        except ValueError as err:
            findings.append({"tu": tu, "rva": "", "symbol": "", "before": "incomplete",
                             "after": "incomplete", "reason": str(err), "code": "incomplete",
                             "before_tenths": None, "after_status": "MISSING", "after_tenths": None})
            continue
        reported_rvas = {int(rva, 16) for rva, *_ in tu_found} | {int(rva, 16) for rva, *_ in tu_excused}
        for rva, reason, before_t, status, after_t in tu_found:
            sym = before_facts.get(int(rva, 16), (None, None, None))[2] or ""
            after_str = f"{status} {after_t / 10:.1f}%" if after_t is not None else status
            why = (f"PARTIAL dropped {before_t - after_t} tenths of a percent"
                   if reason == "drop" else f"PARTIAL became {status}")
            findings.append({"tu": tu, "rva": rva, "symbol": sym, "before": f"PARTIAL {before_t / 10:.1f}%",
                             "after": after_str, "reason": why, "code": reason,
                             "before_tenths": before_t, "after_status": status, "after_tenths": after_t})
        for rva, reason, before_t, status, after_t in tu_excused:
            sym = before_facts.get(int(rva, 16), (None, None, None))[2] or ""
            after_str = f"{status} {after_t / 10:.1f}%" if after_t is not None else status
            why = (f"attested deletion of a PARTIAL under {JUNK_PARTIAL_PCT}%"
                   if reason == "attested-junk" else "sibling re-pair")
            allowed.append({"tu": tu, "rva": rva, "symbol": sym, "before": f"PARTIAL {before_t / 10:.1f}%",
                            "after": after_str, "reason": why, "code": reason})
        if require_same_symbol:
            for addr in sorted(before_facts):
                if addr in reported_rvas:
                    continue
                prior = before_facts[addr]
                current = after_facts.get(addr)
                if (prior[0] == "PARTIAL" and prior[1] is not None and current is not None
                        and current[0] == "PARTIAL" and prior[2] is not None and current[2] != prior[2]
                        and not (current[2] is not None and compare._sibling(addr, before_facts, after_facts,
                                                                             prior[2], current[2]))):
                    findings.append({"tu": tu, "rva": f"0x{addr:08X}", "symbol": prior[2],
                                     "before": f"PARTIAL {prior[1] / 10:.1f}%",
                                     "after": f"PARTIAL (paired {current[2] or '-'})",
                                     "reason": "PARTIAL row deleted or re-paired", "code": "repair",
                                     "before_tenths": prior[1], "after_status": "PARTIAL",
                                     "after_tenths": current[1]})
    return findings, allowed


def _is_compile_timeout(item):
    if item.get("compile_timed_out"):
        return True
    err = item.get("error")
    return isinstance(err, str) and "timed out" in err.lower()


# (drift_policy, cleanup_class) the hosted check binds for each `Cleanup:` class (fork_admission.classify_policy). A
# local attested-drift preview cannot see the owner's boat-ok label event; it shows what an approved batch would get.
LOCAL_POLICIES = {"none": ("ordinary", "none"), "class-A": ("class-A", "class-A"), "class-B": ("ordinary", "class-B"),
                  "class-C": ("class-C", "class-C"), "attested-drift": ("attested", "attested-drift"),
                  "promote": ("ordinary", "promote")}
DRIFT_FAULT = "!comparator-fault"


def _binary_model():
    if str(JUDGE_PATH) not in sys.path:
        sys.path.insert(0, str(JUDGE_PATH))
    import binary_model  # noqa: E402
    return binary_model


def ledger_rows(repo, revision):
    """Every config/map.json row of REVISION (the comparator's counterpart lookups), or () when it has none."""
    raw = git(repo, "show", f"{revision}:config/map.json", check=False)
    try:
        rows = json.loads(raw).get("rows") if raw else None
    except ValueError:
        rows = None
    return rows if isinstance(rows, list) else ()


def local_head_headers(repo, head_rev, head_obj, work, compare):
    """{relpath: text} of repository headers included by HEAD_OBJ (from work/head or git show HEAD_REV:<path>)."""
    if head_obj is None:
        return None
    listing = Path(head_obj).with_suffix(".obj.includes.json")
    if not listing.is_file():
        return None
    try:
        entries = json.loads(listing.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(entries, list):
        return None
    if work is not None:
        on_disk = compare.head_header_texts(Path(work) / "head", head_obj)
        if on_disk:
            return on_disk
    if not entries:
        return {}
    if repo is None or head_rev is None:
        return None
    texts, total = {}, 0
    for raw in entries:
        if not isinstance(raw, str):
            continue
        rel = raw.replace("\\", "/")
        if rel.startswith("/") or ".." in Path(rel).parts:
            continue
        raw_bytes = subprocess.run(["git", "-C", str(repo), "show", f"{head_rev}:{rel}"],
                                   capture_output=True).stdout
        if not raw_bytes:
            continue
        total += len(raw_bytes)
        if total > compare.MAX_HEADER_BYTES:
            raise ValueError("The head object's repository headers exceed the object-drift allowance.")
        texts[rel] = raw_bytes.decode("utf-8", "replace")
    return texts


def local_edited_scope(repo, base, head):
    """Hosted edited_items() projection for local parity, or () when git metadata is unavailable."""
    if repo is None or not base or not head or base == head:
        return ()
    for path in (*CI_PATHS, JUDGE_PATH):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    import compare, edited_functions  # noqa: E402
    if not git(repo, "diff", "--no-renames", "--name-only", base, head, "--", "src", "include", check=False).strip():
        return ()
    try:
        class _Git:
            def run(self, *args, check=True):
                return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=check)

            def value(self, *args):
                return self.run(*args).stdout.decode("utf-8", "replace").strip()

        g = _Git()
        owners = compare.Owners(g, base)
        annot = re.compile(r"//\s*FUNCTION:\s*BFME2\s+0x([0-9A-Fa-f]+)")
        adapter = types.SimpleNamespace(ANNOT=annot, land_gate9=types.SimpleNamespace(diff_lines=compare.diff_lines))
        return edited_functions.edited(g, adapter, base, head, owners)
    except (OSError, ValueError, subprocess.SubprocessError):
        return ()


def evaluate_local_drift(old, new, work, *, cleanup_class, gained, ledger=(), drift_mode="enforce",
                         edited_scope=(), repo=None, head_rev=None, partial_findings=None):
    """Hosted object-drift parity for --cleanup-class over the kept base and head objects.

    Each unit's pair runs tools/judge/binary_model.compare_object_drift (ordinary and strict explanations), then the
    hosted compact_extras.evaluate_object_drift resolves it once for the whole change: class-A and class-C need
    whole-object identity, class-B (or a change with no newly matched function) needs no strict unexplained unit,
    attested-drift waives drift, and the rest need no ordinary unexplained unit. The local check enforces. LEDGER is
    the ledger rows, or a callable that loads them the first time a compiled pair needs them."""
    for path in CI_PATHS:
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    import compact_extras, compare  # noqa: E402
    binary_model = _binary_model()
    drift_policy, normalized = LOCAL_POLICIES[cleanup_class]
    loaded = []

    def ledger_now():
        if not loaded:
            loaded.append(ledger() if callable(ledger) else ledger)
        return loaded[0]

    by_tu_partial = defaultdict(list)
    for pf in partial_findings or ():
        by_tu_partial[pf["tu"]].append([pf["rva"], pf.get("code", "drop"), pf.get("before_tenths"),
                                        pf.get("after_status", pf["after"]), pf.get("after_tenths")])

    tables, units = {}, {}
    for tu in sorted(new):
        base_obj = Path(work) / "base" / "obj" / coff_identity.object_name(tu) if work is not None else None
        head_obj = Path(work) / "head" / "obj" / coff_identity.object_name(tu) if work is not None else None
        record = {"error": bool(new[tu].get("error")), "partial_regressed": by_tu_partial.get(tu, [])}
        if base_obj is None or not base_obj.is_file() or head_obj is None or not head_obj.is_file():
            record.update(objects_identical=None, unexplained_drift_units_ordinary=None,
                          unexplained_drift_units_strict=None, partial_conditional_rows=None)
            tables[tu] = record
            continue
        sides = {side: [r for r in list(item.get("rows") or ()) + list(item.get("expected") or ())
                        if isinstance(r, dict)] for side, item in (("base", old.get(tu, {})), ("head", new[tu]))}
        base_bytes, head_bytes = base_obj.read_bytes(), head_obj.read_bytes()
        headers = local_head_headers(repo, head_rev, head_obj, work, compare)
        tu_edited = compare.tu_scope(edited_scope, tu)
        try:
            result = binary_model.compare_object_drift(base_bytes, head_bytes, ledger_rows=ledger_now(),
                                                       base_rows=sides["base"], head_rows=sides["head"],
                                                       edited_scope=tu_edited, head_headers=headers)
        except Exception:  # noqa: BLE001 - as hosted: a comparator fault is unexplained drift, never identity
            tu_names = frozenset(name for row in ledger_now() if isinstance(row, dict)
                                 for name in (row.get("accepted_names") or ()))
            identical = binary_model.compare_objects_identical(base_bytes, head_bytes, tu_names)[0]
            fault = [] if identical else [DRIFT_FAULT]
            result = {"objects_identical": identical, "unexplained_drift_units_ordinary": fault,
                      "unexplained_drift_units_strict": fault, "partial_conditional_rows": [] if identical else None}
        identical = result["objects_identical"] is True
        record.update(objects_identical=identical,
                      unexplained_drift_units_ordinary=[] if identical else compact_extras.transport_units(
                          result["unexplained_drift_units_ordinary"]),
                      unexplained_drift_units_strict=[] if identical else compact_extras.transport_units(
                          result["unexplained_drift_units_strict"]),
                      partial_conditional_rows=result["partial_conditional_rows"])
        units[tu] = {"identical": identical, "ordinary": len(record["unexplained_drift_units_ordinary"]),
                     "strict": len(record["unexplained_drift_units_strict"])}
        tables[tu] = record
    base_tables = {tu: {"error": bool(item.get("error"))} for tu, item in old.items()}
    scope = sorted(new)
    resolved = compact_extras.evaluate_object_drift(
        tables, total_gained=gained, cleanup_class=normalized, drift_policy=drift_policy,
        identity_strict_tus=scope if drift_policy in ("class-A", "class-C") else (),
        trusted_attested_tus=scope if drift_policy == "attested" else (),
        class_b_tus=scope if normalized == "class-B" else (), object_drift_mode=drift_mode, base_tables=base_tables)
    return {"cleanup_class": cleanup_class, "drift_policy": drift_policy, "units": units,
            "findings": resolved["findings"], "all_objects_identical": resolved["all_objects_identical"],
            "rules": sorted(resolved["rules"])}


def class_verdict(old, new, work, *, cleanup_class, gained, ledger=(), edited_scope=(), repo=None, head_rev=None):
    """--cleanup-class: all-row PARTIAL non-regression (hosted strict=True completeness) plus object-drift resolution."""
    findings, allowed = partial_regressions(old, new, attested=cleanup_class == "attested-drift", strict=True)
    drift = evaluate_local_drift(old, new, work, cleanup_class=cleanup_class, gained=gained, ledger=ledger,
                                 edited_scope=edited_scope, repo=repo, head_rev=head_rev, partial_findings=findings)
    rules = set(drift["rules"]) | ({"partial-regression"} if findings else set())
    return {"drift": drift | {"partial_regressions": findings, "attested_deletions": allowed}, "rules": sorted(rules)}


def judge_verdict(old_doc, new_doc, changed, *, work=None, modules=None, cleanup=False, attested=False,
                  cleanup_class=None, ledger=(), edited_scope=(), repo=None, head_rev=None):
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
    prior = old
    if (cleanup and attested) or cleanup_class == "attested-drift":
        # An attested deletion of a junk PARTIAL row is the owner's to make; measure the rest without it.
        # Explicit --cleanup-class enforces hosted strict=True completeness before allowing any exception.
        dropped = {(d["tu"], int(d["rva"], 16))
                   for d in partial_regressions(old, new, attested=True, strict=cleanup_class is not None)[1]
                   if d.get("code") == "attested-junk"}
        prior = {tu: {**item, "rows": [r for r in item["rows"]
                                       if not (isinstance(r.get("rva"), str) and (tu, int(r["rva"], 16)) in dropped)]}
                 for tu, item in old.items()}
    counts, rules, hints = compare.reduction(compare.index(prior), compare.index(new))
    rules = set(rules)
    errors = {}
    for tu, item in new.items():
        if item.get("error"):
            errors[tu] = item["error"]
        elif any(r.get("status") == "COMPILE_ERROR" for r in item.get("rows", [])):
            errors[tu] = "compiler failed without diagnostics"
    if errors and not (rules & {"compile", "compiler-error", "new_compiler_errors", "head-compile-error"}):
        rules.add("head-compile-error")
    verdict = {"counts": counts, "rules": sorted(rules), "hints": list(dict.fromkeys(hints))[:8],
               "functions": function_rows(old, new, set(changed)),
               "errors": errors}
    if cleanup:
        verdict.update(cleanup_verdict(old, new, work, attested=attested))
        verdict["rules"] = sorted(set(verdict["rules"]) | set(verdict["cleanup"]["rules"]))
    if cleanup_class is not None:
        # Hosted parity for a declared `Cleanup:` class (read from WORK before it is deleted).
        checked = class_verdict(old, new, work, cleanup_class=cleanup_class, gained=counts["gained"], ledger=ledger,
                                edited_scope=edited_scope, repo=repo, head_rev=head_rev)
        verdict["drift"] = checked["drift"]
        verdict["rules"] = sorted(set(verdict["rules"]) | set(checked["rules"]))
    return verdict


def cleanup_verdict(old, new, work, *, attested=False):
    """Whole-object identity (read from WORK before it is deleted) and all-row PARTIAL non-regression."""
    rules = []
    if work is None:
        identity = {"units": {}, "identical": 0, "total": len(new), "status": "refused",
                    "refused": "no compiled objects were kept for the identity check"}
    else:
        identity = coff_identity.compare_units(work / "base" / "obj", work / "head" / "obj", sorted(new))
    if identity["status"] == "refused" or (identity["status"] != "identical" and not attested):
        rules.append("object-drift")
    findings, allowed = partial_regressions(old, new, attested=attested, require_same_symbol=True)
    if findings:
        rules.append("partial-regression")
    return {"cleanup": {"identity": identity, "partial_regressions": findings, "attested_deletions": allowed,
                        "attested": attested, "rules": rules}}


def judge_sides(judge, base, head, plan, *, cleanup=False, attested=False, cleanup_class=None, ledger=(),
                edited_scope=(), repo=None):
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
        return judge_verdict(*docs, plan.changed, work=work, cleanup=cleanup, attested=attested,
                             cleanup_class=cleanup_class, ledger=ledger, edited_scope=edited_scope,
                             repo=repo, head_rev=head)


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
        if "cleanup" in verdict:
            print_cleanup(verdict["cleanup"])
        if "drift" in verdict:
            print_drift(verdict["drift"])
    if verdict["rules"]:
        print("REGRESSION: " + ", ".join(verdict["rules"]))
        if not compile_only and plan.changed:
            sample = next((p for p in plan.changed if p.startswith("src/")), plan.affected[0])
            print(f"Tip: inspect exact byte/asm diffs locally before pushing (e.g. judge.py --diff HEAD {sample}).")
    else:
        print("PASS: no regression against the base.")


def print_drift(drift):
    """The --cleanup-class report: per-unit drift units and the hosted policy's findings."""
    print(f"Cleanup class {drift['cleanup_class']} (drift policy {drift['drift_policy']}):")
    for tu, unit in sorted(drift["units"].items()):
        state = "identical" if unit["identical"] else (f"{unit['ordinary']} ordinary / {unit['strict']} strict "
                                                       f"unexplained unit(s)")
        print(f"  OBJECT {tu}: {state}")
    for item in drift["findings"]:
        print(f"  OBJECT DRIFT {item['path']}: {item['policy']} policy refused ({item['reason']}, {item['units']} unit(s))")
    for f in drift["partial_regressions"]:
        print(f"  PARTIAL REGRESSION {f['tu']} {f['rva']} {f['symbol']}: {f['before']} -> {f['after']} ({f['reason']})")
    if not drift["findings"] and not drift["partial_regressions"]:
        print(f"CLEANUP CLASS PASS: {drift['cleanup_class']} object drift and PARTIAL rows within the hosted policy.")


def print_cleanup(cleanup):
    for line in coff_identity.format_report(cleanup["identity"]):
        print(line)
    for f in cleanup["partial_regressions"]:
        print(f"  PARTIAL REGRESSION {f['tu']} {f['rva']} {f['symbol']}: {f['before']} -> {f['after']} ({f['reason']})")
    for f in cleanup["attested_deletions"]:
        print(f"  ATTESTED {f['tu']} {f['rva']}: {f['before']} -> {f['after']} ({f['reason']})")
    identity = cleanup["identity"]
    if cleanup["attested"] and identity["status"] == "drift":
        print("ATTESTED DRIFT (local preview): object drift is reported, not refused. Only the repository owner's "
              "trusted-batch with `Cleanup: attested-drift` and `boat-ok` may land it.")
    if not cleanup["rules"]:
        print(f"CLEANUP PASS: {identity['identical']}/{identity['total']} units whole-object identical"
              + (" (attested drift preview)" if cleanup["attested"] and identity["status"] != "identical" else "")
              + "; no PARTIAL row regressed.")


# ---------------------------------------------------------------------------
# Cleanup support: working tree, line-frozen files, SDK roots, timing


def _debt():
    gates_dir = REPO_ROOT / "tools/gates"
    if str(gates_dir) not in sys.path:
        sys.path.insert(0, str(gates_dir))
    import debt_inventory  # noqa: E402
    return debt_inventory


def blob_text(repo, revision, path):
    done = subprocess.run(["git", "-C", str(repo), "show", f"{revision}:{path}"], capture_output=True)
    return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else None


def line_frozen_files(repo, head, changed):
    debt = _debt()
    frozen = []
    for path in changed:
        if debt.kind_of(path) is None:
            continue
        text = blob_text(repo, head, path)
        if text is not None and debt.line_frozen_rows(path, debt.lex(text)):
            frozen.append(path)
    return frozen


def boy_scout_hints(repo, base, head, changed):
    debt = _debt()
    paths = [p for p in changed if debt.kind_of(p)]
    base_files = {p: t for p in paths if (t := blob_text(repo, base, p)) is not None}
    head_files = {p: t for p in paths if (t := blob_text(repo, head, p)) is not None}
    return debt.delta(base_files, head_files, paths)


def working_tree_commit(repo, head):
    """A commit of HEAD plus every uncommitted src/ and include/ edit, made through a temporary index."""
    with tempfile.TemporaryDirectory(prefix="bfme2-index-") as scratch:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(scratch) / "index"),
               "GIT_AUTHOR_NAME": "precheck", "GIT_AUTHOR_EMAIL": "precheck@localhost",
               "GIT_COMMITTER_NAME": "precheck", "GIT_COMMITTER_EMAIL": "precheck@localhost"}
        def run(*args):
            done = subprocess.run(["git", "-C", str(repo), *args], env=env, capture_output=True, text=True)
            if done.returncode:
                raise SetupError(f"git {' '.join(args)}: {done.stderr.strip()}")
            return done.stdout.strip()
        run("read-tree", head)
        run("add", "-A", "--", "src", "include")
        tree = run("write-tree")
        if tree == git(repo, "rev-parse", head + "^{tree}"):
            return head
        return run("commit-tree", tree, "-p", head, "-m", "precheck --working-tree diagnostic snapshot")


def sdk_markers(repo, head, tus):
    found = set()
    for tu in tus:
        text = blob_text(repo, head, tu) or ""
        for line in text.splitlines()[:40]:
            if line.strip() == "// dxsdk":
                found.add("dxsdk")
            elif line.strip() in ("// platformsdk", "// psdk"):
                found.add("platformsdk")
    return found


def sdk_check(config, needed, *, manifest=None):
    """Hash the configured DirectX / Platform SDK roots against docs/compiler-image.md (path and listing).

    Returns (lines, errors). A missing root is an error; a root whose listing differs from Boat's is reported
    as a WARNING line (verify_toolchain treats subtree listings as advisory too): both sides of a local
    comparison use the same root, but absolute bytes may differ from Boat's."""
    lines, errors = [], []
    if not needed:
        return lines, errors
    manifest = manifest or verify_toolchain.load_manifest()
    roots = verify_toolchain.roots_from_config(config).resolved()
    for marker in sorted(needed):
        key = SDK_SUBTREES[marker]
        local = verify_toolchain.local_path(roots, key)
        expected = manifest.subtrees.get(key)
        if local is None or not Path(local).is_dir():
            errors.append(f"{marker}: no {key} directory configured (expected under the toolchain cache)")
            continue
        if expected is None:
            errors.append(f"{marker}: docs/compiler-image.md pins no listing for {key}")
            continue
        count, digest = verify_toolchain.listing_digest(local, key)
        if (count, digest) != expected:
            lines.append(f"WARNING: SDK {marker}: {local} has {count} files, listing {digest}; "
                         f"Boat has {expected[0]} files, {expected[1]}")
        else:
            lines.append(f"SDK {marker}: {local} ({count} files, listing matches docs/compiler-image.md)")
    return lines, errors


class StageTimer:
    def __init__(self):
        self.stages, self._start = [], time.monotonic()

    @contextmanager
    def stage(self, name):
        start = time.monotonic()
        try:
            yield
        finally:
            self.stages.append((name, round(time.monotonic() - start, 3)))

    def as_dict(self):
        return {"stages": dict(self.stages), "total": round(time.monotonic() - self._start, 3)}


# ---------------------------------------------------------------------------
# --pick-cleanup


def _shard(value):
    try:
        k, n = (int(x) for x in value.split("/"))
    except ValueError as err:
        raise argparse.ArgumentTypeError("use --shard K/N") from err
    if not 1 <= k <= n:
        raise argparse.ArgumentTypeError("--shard K/N needs 1 <= K <= N")
    return k, n


def in_shard(key, shard):
    if shard is None:
        return True
    k, n = shard
    return int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:12], 16) % n == k - 1


def find_state_ref(repo, requested=None):
    for ref in ([requested] if requested else ["upstream/state", "origin/state", "state"]):
        if git(repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}", check=False):
            return ref
    return None


def read_state(repo, ref):
    """{tu: record} from a state branch commit (index.json plus files/<tu>.json records)."""
    index = json.loads(blob_text(repo, ref, "index.json") or "{}")
    listing = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "-z", ref, "--", "files/"],
                             capture_output=True, check=True).stdout
    entries = []
    for item in filter(None, listing.split(b"\0")):
        meta, name = item.split(b"\t", 1)
        entries.append((name.decode("utf-8")[len("files/"):-len(".json")], meta.split()[2].decode()))
    proc = subprocess.run(["git", "-C", str(repo), "cat-file", "--batch"],
                          input=b"".join(oid.encode() + b"\n" for _, oid in entries), capture_output=True, check=True)
    data, at, records = proc.stdout, 0, {}
    for tu, _ in entries:
        newline = data.index(b"\n", at)
        size = int(data[at:newline].split()[2])
        records[tu] = json.loads(data[newline + 1:newline + 1 + size])
        at = newline + 1 + size + 1
    return index, records


def ledger_sizes(repo, revision):
    text = blob_text(repo, revision, "config/map.json")
    if not text:
        return {}
    try:
        rows = json.loads(text).get("rows", [])
    except ValueError:
        return {}
    return {r["rva"].upper().replace("0X", "0x"): (int(r.get("size") or 0), r.get("name") or "")
            for r in rows if r.get("role") == "owned" and r.get("rva")}


def defect_items(index, records, sizes, *, policy=None):
    """Priority-0 FIX_KNOWN_DEFECTS, in order: WRONG_REFERENCE, MISNAMED, PARTIAL, unproven MATCH, VERIFY.

    Skips vendored third-party trees and forbidden source prefixes so pickers never steer edits there."""
    policy = policy or _debt().Policy.from_config()
    tiers = {t: [] for t in DEFECT_TIERS}
    for tu, record in sorted(records.items()):
        if policy.vendored_path(tu) or policy.forbidden_path(tu):
            continue
        functions = record.get("functions", {})
        for rva, (verdict, pct, proven) in sorted(functions.items()):
            size, name = sizes.get(rva, (0, ""))
            item = {"tier": "defects", "kind": None, "tu": tu, "rva": rva, "size": size, "name": name,
                    "pct": pct, "verdict": verdict}
            if verdict in ("WRONG_REFERENCE", "MISNAMED", "PARTIAL"):
                tiers[verdict].append({**item, "kind": verdict})
            elif verdict == "MATCH" and not proven:
                tiers["UNPROVEN_MATCH"].append({**item, "kind": "UNPROVEN_MATCH"})
        if (functions and not record.get("verified") and not record.get("error")
                and all(v[0] == "MATCH" and v[2] for v in functions.values())):
            tiers["VERIFY"].append({"tier": "defects", "kind": "VERIFY", "tu": tu, "rva": None,
                                    "size": sum(sizes.get(r, (0, ""))[0] for r in functions), "name": "",
                                    "pct": 100, "verdict": "unverified object"})
    tiers["PARTIAL"].sort(key=lambda i: (-float(i["pct"] or 0), -i["size"], i["tu"], i["rva"]))
    for kind in ("WRONG_REFERENCE", "MISNAMED", "UNPROVEN_MATCH", "VERIFY"):
        tiers[kind].sort(key=lambda i: (-i["size"], i["tu"], i["rva"] or ""))
    return [item for kind in DEFECT_TIERS for item in tiers[kind]]


def promote_items(inv):
    items = []
    for row in inv.by_cohort("draft"):
        if row.kind != "active" or not row.eligible:
            continue
        info = json.loads(row.detail)
        items.append({"tier": "promote", "kind": "PROMOTE", "tu": row.path, "rva": None, "size": 0, "name": "",
                      "pct": None, "verdict": f"{len(info['includers'])} includer(s): " + ", ".join(info["includers"])})
    return items


def class_b_items(inv):
    """Monotonic header retype candidates (keep the name). Stand-in removals are never offered: their credit needs
    evidence the local picker cannot supply."""
    items = []
    for row in inv.by_cohort("offset_member"):
        if row.kind == "typed":
            items.append({"tier": "class-b", "kind": "RETYPE", "tu": row.path, "rva": None, "size": 0,
                          "name": row.detail, "pct": None,
                          "verdict": "retype only, keep the name; needs H5 or ledger evidence"})
    return items


PROMOTE_CLAIM = re.compile(r"^Cleanup:[ \t]*promote[ \t]*$", re.M | re.I)
GH_QUERY = """query($owner: String!, $name: String!, $endCursor: String) { viewer { login }
  repository(owner: $owner, name: $name) {
    pullRequests(states: OPEN, first: 100, after: $endCursor) {
      nodes { number title body author { login } files(first: 100) { nodes { path } } }
      pageInfo { hasNextPage endCursor } } } }"""


def open_pull_requests(*, run=subprocess.run):
    """Every open upstream pull request (paginated GraphQL through gh): [(number, author, text, paths)], viewer."""
    owner, name = UPSTREAM.split("/")
    done = run(["gh", "api", "graphql", "--paginate", "-f", "query=" + GH_QUERY, "-F", f"owner={owner}",
                "-F", f"name={name}"], capture_output=True, text=True)
    if done.returncode:
        raise SetupError("gh api graphql failed: " + (done.stderr or "").strip()[-300:])
    decoder, text, at, prs, viewer = json.JSONDecoder(), done.stdout, 0, [], None
    while at < len(text):
        while at < len(text) and text[at].isspace():
            at += 1
        if at >= len(text):
            break
        page, at = decoder.raw_decode(text, at)
        data = page.get("data") or {}
        viewer = (data.get("viewer") or {}).get("login") or viewer
        for node in (data.get("repository") or {}).get("pullRequests", {}).get("nodes", []):
            paths = [f["path"] for f in ((node.get("files") or {}).get("nodes") or [])]
            prs.append((node["number"], (node.get("author") or {}).get("login"),
                        f"{node.get('title') or ''}\n{node.get('body') or ''}", paths))
    return prs, viewer


def claimed(item, prs):
    keys = [item["tu"]]
    if item.get("rva"):
        keys += [item["rva"], item["rva"].lower(), "0x" + item["rva"][2:].upper()]
    for number, _, text, paths in prs:
        if item["tu"] in paths or any(k in text for k in keys):
            return number
    return None


def pick_cleanup(args, repo, *, gh=open_pull_requests, inventory=None, out=print):
    base = git(repo, "rev-parse", "--verify", args.base + "^{commit}")
    debt = _debt()
    tier = args.tier
    items, notes = [], []
    notes.append("Priority 0: if the nightly hybrid-link or lockstep replay regressed, fix that before anything below.")
    if tier in ("defects", "all"):
        ref = find_state_ref(repo, args.state_ref)
        if ref is None:
            notes.append("No state branch found (git fetch upstream state); defect tiers unavailable.")
        else:
            index, records = read_state(repo, ref)
            if index.get("main") and index["main"] != base:
                notes.append(f"State {ref} measures main {index['main'][:12]}, not the base {base[:12]}; "
                             "fetch both for a current list.")
            items += defect_items(index, records, ledger_sizes(repo, base))
    inv = inventory
    if tier in ("promote", "class-b", "all") and inv is None:
        _, inv = debt.cached_inventory(repo, base)
    prs, viewer, use_gh = [], None, not args.no_gh
    if use_gh:
        try:
            prs, viewer = gh()
        except (SetupError, OSError) as err:
            notes.append(f"Open pull request exclusion unavailable ({err}); check claims by hand.")
            use_gh = False
    if tier in ("promote", "all"):
        mine = [n for n, author, text, _ in prs if viewer and author == viewer and PROMOTE_CLAIM.search(text)]
        if len(mine) >= MAX_PROMOTE_OPEN:
            notes.append(f"You already have {len(mine)} open PROMOTE pull requests (limit {MAX_PROMOTE_OPEN}).")
        else:
            items += promote_items(inv)
        notes.append("PROMOTE is maintainer-approved: all four header rules hold Draft deletion/canonical addition. "
                     "The 6 address-named Drafts stay with maintainers; unused Drafts are deferred retirements.")
    if tier in ("class-b", "all"):
        if CLASS_B_ENABLED:
            items += class_b_items(inv)
        else:
            notes.append("Class B is closed (CLASS_B_ENABLED = False) until hosted object-drift enforcement is calibrated.")
    picked, skipped = [], 0
    class_b = 0
    # A soft cap: in the mixed tier Class B takes at most a quarter of the list, so it never crowds out defects.
    cap = max(1, int(args.limit * CLASS_B_SOFT_CAP)) if tier == "all" else args.limit
    for item in items:
        if not in_shard(item["tu"], args.shard):
            continue
        number = claimed(item, prs) if use_gh else None
        if number is not None:
            skipped += 1
            continue
        if item["tier"] == "class-b":
            if class_b >= cap:
                continue
            class_b += 1
        picked.append(item)
        if len(picked) >= args.limit:
            break
    if use_gh:
        notes.append(f"Excluded {skipped} item(s) named by {len(prs)} open pull request(s). Another picker can take "
                     "the same item before your pull request exists; open it promptly.")
    for note in notes:
        out(note)
    for item in picked:
        where = f"{item['tu']}" + (f" {item['rva']}" if item.get("rva") else "")
        extra = f" {item['pct']}%" if item["kind"] == "PARTIAL" else ""
        size = f" {item['size']} B" if item.get("size") else ""
        out(f"  {item['kind']:<16} {where}{size}{extra} {item['name']}".rstrip())
    if not picked:
        out("Nothing to pick in this tier and shard.")
    if args.json:
        args.json.write_text(json.dumps({"base": base, "tier": tier, "shard": args.shard, "notes": notes,
                                         "class_b_enabled": CLASS_B_ENABLED, "items": picked}, indent=2) + "\n",
                             encoding="utf-8")
    return 0


def build_parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base", default="origin/main")
    p.add_argument("--head", default="HEAD")
    p.add_argument("--backend", default="auto", choices=("auto", "host", "wsl", "docker", "native", "wine"))
    p.add_argument("--compile-only", action="store_true")
    gate = p.add_mutually_exclusive_group()
    gate.add_argument("--skip-gate", action="store_true")
    gate.add_argument("--gate-json", type=Path, help="verify and use this gate.py --json receipt instead of running the gate")
    p.add_argument("--setup", action="store_true")
    p.add_argument("--no-auto-setup", action="store_true")
    p.add_argument("--image", default=backends.DEFAULT_IMAGE)
    p.add_argument("--build-image", action="store_true")
    p.add_argument("--config", type=Path)
    p.add_argument("--json", type=Path)
    p.add_argument("--cleanup", action="store_true", help="certify a byte-neutral cleanup (whole-object COFF identity)")
    p.add_argument("--trusted-batch-preview", action="store_true",
                   help="local preview of the maintainer trusted-batch lane's G6 file-count waiver")
    p.add_argument("--attested-drift", action="store_true",
                   help="with --cleanup --trusted-batch-preview: report object drift as the owner's attested batch would")
    p.add_argument("--cleanup-class", choices=CLEANUP_CLASSES, default=None,
                   help="check the hosted object-drift and PARTIAL rules of this pull request `Cleanup:` class")
    p.add_argument("--working-tree", action="store_true", help="measure uncommitted edits (diagnostic only)")
    p.add_argument("--profile", action="store_true", help="print the time each stage took")
    p.add_argument("--boy-scout", action="store_true", help="print source-debt changes in the changed files")
    p.add_argument("--pick-cleanup", action="store_true", help="list cleanup work instead of checking a change")
    p.add_argument("--tier", choices=PICK_TIERS, default="defects")
    p.add_argument("--shard", type=_shard, help="K/N: keep only items in shard K of N")
    p.add_argument("--limit", type=int, default=25)
    p.add_argument("--state-ref", help="state branch ref to read (default upstream/state, then origin/state)")
    p.add_argument("--no-gh", action="store_true", help="skip the open pull request exclusion")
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


def _local_gate(gate):
    return gate is run_gate or getattr(gate, "func", None) in (run_gate, receipt_gate)


def inspect_changes(repo, base, head, skip_gate, gate, header_preview, planner):
    changes = None
    def check():
        st, rep = gate(repo, base, head)
        if st != "pass":
            print(rep); print(f"GATE {st.upper()}: fix the source rules before spending a Boat run."); return False
        for line in (rep or "").splitlines():
            if line.startswith("LOCAL PREVIEW:"):
                print(line)
        print("Gate: pass")
        if has_changed_headers(repo, base, head, changes=changes):
            hp_st, hp_rep = header_preview(repo, base, head)
            if hp_rep: print(hp_rep)
            if hp_st != "pass":
                print(f"HEADER PREVIEW {hp_st.upper()}: fix the header source rules before spending a Boat run."); return False
        return True
    if skip_gate:
        return planner(repo, base, head)
    if _local_gate(gate) and header_preview is run_header_preview and planner is plan_changes:
        changes = change_status(repo, base, head)
        if overlap_scans(changes):
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return plan_changes(repo, base, head, changes=changes, executor=pool, check=check)
        if check():
            return plan_changes(repo, base, head, changes=changes)
    elif check():
        return planner(repo, base, head)
    return None


def check_options(args, backend):
    if args.attested_drift and not (args.cleanup and args.trusted_batch_preview):
        raise SetupError("--attested-drift needs --cleanup --trusted-batch-preview")
    if args.cleanup and args.skip_gate:
        raise SetupError("--cleanup needs the source gate; use --gate-json to supply a receipt instead of --skip-gate")
    if args.cleanup and (args.compile_only or backend not in CLEANUP_BACKENDS):
        raise SetupError("--cleanup needs a judge backend (host, wsl or docker): compile-only, native and wine "
                         "builds keep no comparable objects")
    if args.cleanup_class is not None and (args.compile_only or backend not in CLEANUP_BACKENDS):
        raise SetupError("--cleanup-class needs a judge backend (host, wsl or docker): compile-only, native and wine "
                         "builds keep no comparable objects")


def main(argv=None, *, repo=REPO_ROOT, gate=run_gate, header_preview=run_header_preview, planner=plan_changes,
         judge_factory=JudgeRunner, compiler_factory=compiler_backend, toolchain=load_toolchain, run=subprocess.run):
    args = build_parser().parse_args(argv)
    if args.pick_cleanup:
        try:
            return pick_cleanup(args, repo)
        except (SetupError, subprocess.CalledProcessError, ValueError) as err:
            print(f"precheck: {err}", file=sys.stderr); return 2
    timer = StageTimer()
    if args.gate_json and gate is run_gate:
        gate = functools.partial(receipt_gate, args.gate_json, trusted_batch=args.trusted_batch_preview)
    elif args.trusted_batch_preview and gate is run_gate:
        gate = functools.partial(run_gate, trusted_batch=True)
    extra = {"mode": "cleanup" if args.cleanup else "ordinary", "working_tree": args.working_tree,
             "trusted_batch_preview": args.trusted_batch_preview, "attested_drift": args.attested_drift,
             "cleanup_class": args.cleanup_class}
    try:
        backend = backends.default_backend(compile_only=args.compile_only) if args.backend == "auto" else args.backend
        check_options(args, backend)
        head = git(repo, "rev-parse", "--verify", args.head + "^{commit}")
        if args.working_tree:
            head = working_tree_commit(repo, head)
            print(f"Working tree snapshot {head[:12]} (diagnostic only; never certifies a cleanup).")
        base = git(repo, "merge-base", args.base, head)
        with timer.stage("gate+plan"):
            plan = inspect_changes(repo, base, head, args.skip_gate, gate, header_preview, planner)
        if plan is None:
            return 1
        if plan.refusals:
            for rule, loc in plan.refusals:
                print(f"REFUSED by Boat intake: {rule}" + (f" ({loc})" if loc else ""))
            return 1
        if not plan.affected:
            if args.cleanup:
                print("CLEANUP REFUSED: no affected translation unit; 0/0 is not a measured identity pass.")
                return 1
            print("No source change to measure."); return 0
        frozen = line_frozen_files(repo, head, plan.changed)
        for path in frozen:
            print(f"WARNING: {path} uses __LINE__ or #line; moving its lines changes its bytes.")
        if args.boy_scout:
            hints = boy_scout_hints(repo, base, head, plan.changed)
            print("Boy Scout (source debt in changed files, head minus base): "
                  + (", ".join(f"{k} {v:+d}" for k, v in hints.items()) or "no change"))
        compile_only = args.compile_only or backend in ("native", "wine")
        with timer.stage("toolchain"):
            config = toolchain(args.config, auto_setup=not args.no_auto_setup, force_setup=args.setup) if toolchain is load_toolchain else toolchain(args.config)
        if args.backend == "auto" and backend == "host" and not _has_local_demangler(config, repo) and shutil.which("docker"):
            backend = "docker"
        if toolchain is load_toolchain:
            needed = sdk_markers(repo, head, plan.affected) | (set(SDK_SUBTREES) if args.cleanup else set())
            with timer.stage("sdk"):
                sdk_lines, sdk_errors = sdk_check(config, needed)
            for line in sdk_lines:
                print(line)
            if sdk_errors:
                raise SetupError("SDK roots differ from docs/compiler-image.md:\n  " + "\n  ".join(sdk_errors))
        if compile_only:
            with timer.stage("compile"):
                verdict = compile_verdict(compiler_factory(backend, config), repo, plan)
        else:
            check_local_main(repo, base)
            if backend == "docker":
                ensure_image(args.image, run=run, build=args.build_image)
            with timer.stage("judge"):
                scope_items = local_edited_scope(repo, base, head) if args.cleanup_class is not None else ()
                verdict = judge_sides(judge_factory(backend, config, repo, image=args.image), base, head, plan,
                                      cleanup=args.cleanup, attested=args.attested_drift,
                                      cleanup_class=args.cleanup_class,
                                      ledger=functools.partial(ledger_rows, repo, base),
                                      edited_scope=scope_items, repo=repo)
    except SetupError as err:
        print(f"precheck: {err}", file=sys.stderr); return 2
    print_report(plan, verdict, compile_only)
    certified = not verdict["rules"]
    if args.cleanup and args.working_tree:
        print("NOT CERTIFIED: --working-tree is diagnostic only; commit and rerun --cleanup to certify.")
        certified = False
    if args.profile:
        print("Stage timing: " + ", ".join(f"{k} {v:.1f}s" for k, v in timer.stages) + f"; total {timer.as_dict()['total']:.1f}s")
    if args.json:
        args.json.write_text(json.dumps({"base": base, "head": head, "backend": backend,
                                         "changed": plan.changed, "affected": plan.affected, **verdict, **extra,
                                         "line_frozen": frozen, "timings": timer.as_dict()},
                                        indent=2, default=list) + "\n", encoding="utf-8")
    return 0 if certified else 1


if __name__ == "__main__":
    sys.exit(main())
