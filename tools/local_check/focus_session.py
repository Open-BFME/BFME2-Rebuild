"""Private POSIX worker for focus.py --serve and --dirty-path. One commit and judge per process."""
import argparse
from collections import OrderedDict
from contextlib import ExitStack, contextmanager, redirect_stdout
import hashlib
import io
import json
import signal
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

import focus
from focus import Git, backends, precheck

MAX_LINE = 16384
MAX_BASELINES = 32
SHM = Path("/dev/shm")
FIELDS = {"revision", "tu", "rva", "rvas", "dirty", "obj_dir", "dirty_paths", "expect_dirty_id", "compare_baseline"}
# compare.py and the modules its row and blocker reduction reads. They must equal the pin.
REDUCER_MODULES = ("compare", "common", "reporting")
REDUCER_API = ("native_blockers", "unexpected_symbol_pairs", "emitted_row_pairs", "index", "reduction")


class IdleExpired(Exception):
    """The client did not finish a request within its chosen time limit."""


def _idle_alarm(signum, frame):
    raise IdleExpired()


def _read_request(source, idle):
    # An alarm also covers partial lines and reads already buffered by stdin.
    # Only the dedicated POSIX worker uses it. Never interrupt setup or a check.
    if idle is not None:
        previous = signal.signal(signal.SIGALRM, _idle_alarm)
    try:
        if idle is not None:
            signal.alarm(idle)
        raw = source.readline(MAX_LINE + 1)
        if len(raw) > MAX_LINE:
            tail = raw
            while tail and not tail.endswith(b"\n"):
                tail = source.readline(MAX_LINE + 1)
        return raw
    finally:
        if idle is not None:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)


def stream(sha, answer, source, output, *, idle=None):
    """Exactly one flushed response per complete input line, including malformed requests."""
    while raw := _read_request(source, idle):
        dirty = overlay = False
        try:
            if len(raw) > MAX_LINE:
                raise ValueError("request too large")
            request = focus.document(raw)
            dirty = request.get("dirty") is True
            overlay = "dirty_paths" in request or "expect_dirty_id" in request
            if request.keys() - FIELDS:
                raise ValueError("unknown focus request field")
            if request.get("revision", sha) != sha:
                raise ValueError("expected the full pinned commit")
            if type(request.get("dirty", False)) is not bool:
                raise ValueError("dirty must be a boolean")
            if type(request.get("compare_baseline", False)) is not bool:
                raise ValueError("compare_baseline must be a boolean")
            for key in ("tu", "obj_dir", "expect_dirty_id"):
                if key in request and not isinstance(request[key], str):
                    raise ValueError(f"{key} must be a string")
            options = {}
            if request.get("compare_baseline") is True:
                options["compare_baseline"] = True
            if "rvas" in request:
                if "rva" in request or not isinstance(request["rvas"], list):
                    raise ValueError("supply rvas as a list without rva")
                options["rvas"] = request["rvas"]
            if overlay:
                paths, expected = request.get("dirty_paths"), request.get("expect_dirty_id")
                focus.validate_overlay(dirty, paths, expected, request.get("tu"))
                options.update(dirty_paths=paths, expect_dirty_id=expected)
            result = answer(request.get("tu"), request.get("rva"), dirty, request.get("obj_dir"), **options)
            line = json.dumps(dict(result, hosted_verified=False), allow_nan=False, separators=(",", ":"))
        # The judge's optional SDK check reports setup errors with SystemExit.
        except focus.ERRORS + (SystemExit, OverflowError) as exc:
            line = json.dumps(dict(focus.error_report(exc, dirty, overlay=overlay), rev=sha, hosted_verified=False))
        print(line, file=output, flush=True)


def private_stage(stack, repo, common, locks):
    """Respect TMPDIR. Limit automatic RAM stages across the host's focus sessions."""
    override = os.environ.get("TMPDIR")
    temp = Path(override or "/tmp").resolve()
    if any(path.is_relative_to(root) for path in (temp, locks) for root in (repo, common)):
        raise ValueError("keep temporary storage and judge locks outside Git")

    def create(directory, owner=stack):
        return Path(owner.enter_context(tempfile.TemporaryDirectory(prefix="bfme2-focus-", dir=directory)))

    if override or not sys.platform.startswith("linux") or any(SHM.is_relative_to(p) for p in (repo, common)):
        return create(temp)

    import fcntl
    try:
        if SHM.resolve(strict=True) == SHM:
            space = os.statvfs(SHM)
            # Budget for the full export, Wine and compiler scratch, even
            # when two workers see the same free space before either boots.
            slots = min(2, space.f_bavail * space.f_frsize // (3 << 30), space.f_favail // 100_000)
            for slot in range(slots):
                locks.mkdir(parents=True, exist_ok=True)
                with ExitStack() as claim:
                    guard = claim.enter_context((locks / f"host-judge-focus-shm-{slot}").open("a"))
                    try:
                        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        continue
                    private = create(SHM, claim)
                    stack.enter_context(claim.pop_all())
                    return private
    except OSError:
        pass  # Missing or inaccessible shared memory is an ordinary disk run.
    return create(temp)


@contextmanager
def private_wine(state):
    # No inherited prefix or changes to PATH. Wine services may outlive
    # wineboot, so don't give them a pipe or the request stream.
    prefix = state / "wine"
    prefix.mkdir(mode=0o700)
    identity = prefix.stat()
    options = dict(env=dict(os.environ, WINEPREFIX=str(prefix), WINEDEBUG="-all"),
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def server(flag, check=False):
        subprocess.run(("wineserver", flag), check=check, timeout=120, **options)

    drive = prefix / "dosdevices/z:"

    def check_mapping():
        if boot.poll():
            raise subprocess.CalledProcessError(boot.returncode, boot.args)
        if (not os.path.samestat(identity, prefix.lstat()) or drive.parent.is_symlink()
                or not drive.is_symlink() or drive.readlink() != Path("/")):
            raise precheck.SetupError("expected private Wine Z: mapping to /")

    def ready():
        boot.wait(timeout=max(0, deadline - time.monotonic()))
        check_mapping()

    try:
        # Bounded idle lifetime even if the client kills the worker.
        server("-p60")
        boot = subprocess.Popen(("wineboot", "-i"), **options)
        try:
            deadline = time.monotonic() + 120
            # Judge import needs Wine's own Z: link. The export and ledger
            # can then run while Wine finishes installing.
            while not drive.is_symlink() and boot.poll() is None:
                if time.monotonic() >= deadline:
                    raise subprocess.TimeoutExpired(boot.args, 120)
                time.sleep(0.01)
            check_mapping()
            yield ready
        finally:
            if boot.poll() is None:
                boot.kill()
                boot.wait()
    finally:
        if os.path.samestat(identity, prefix.lstat()):
            try:
                server("-k")
            finally:
                server("-w", check=True)


def check_projection_clean(job, originals):
    saved = job.parent / "original"
    if saved.exists() or saved.is_symlink():
        raise ValueError("incomplete projection restore, restart focus")
    objects = job / "obj"
    if objects.exists() or objects.is_symlink():
        raise ValueError("incomplete projection cleanup, restart focus")
    for name, data in originals.items():
        path = job / name
        if path.resolve(strict=True) != path or not path.is_file() or path.read_bytes() != data:
            raise ValueError(f"unexpected source projection for {name}, restart focus")


def clear_object_memos(judge):
    """Forget parsed objects. Every memo the judge exposes, whether or not it is keyed on content."""
    for memo in (judge._coff_snapshot, getattr(judge.build, "_object_layout", None),
                 getattr(judge.build, "_current_object_layout", None)):
        clear = getattr(memo, "cache_clear", None)
        if clear is not None:
            clear()


@contextmanager
def projection(judge, job, tu, originals, edits):
    """Never let edits, includes, partial compiler output or errors leak to the next TU."""
    check_projection_clean(job, originals)
    saved = job.parent / "original"
    objects = job / "obj"
    objects.mkdir()  # Fail closed on a pre-existing entry or incomplete cleanup.
    try:
        with ExitStack() as restore:
            if edits:
                saved.mkdir()
                restore.callback(saved.rmdir)
            for number, (name, data) in enumerate(edits.items()):
                path, backup = job / name, saved / str(number)
                path.rename(backup)
                restore.callback(backup.replace, path)
                with path.open("xb") as stream:
                    stream.write(data)
            yield objects / (tu.replace("/", "_") + ".obj")
    finally:
        shutil.rmtree(objects)
        # judge_tu may have produced a replay record. It and the parsed
        # compiler object belong only to this request, even on failure.
        (judge.PILOT / "replay_evidence.csv").unlink(missing_ok=True)
        clear_object_memos(judge)


def destination(path, repo, common, private):
    directory = Path(path)
    if (not directory.is_absolute() or directory.resolve(strict=True) != directory
            or any(directory.is_relative_to(root) for root in (repo, common, private))
            or any((parent / ".git").exists() for parent in (directory, *directory.parents))
            or not directory.is_dir() or any(directory.iterdir())):
        raise ValueError("obj_dir must be an empty absolute scratch directory outside Git, without links")
    return directory, directory.stat()


def measure(obj):
    """Digest of the object the judge just read. None when the unit did not compile."""
    if obj.is_symlink() or not obj.is_file():
        return None
    return hashlib.sha256(obj.read_bytes()).hexdigest()


def export_object(judge, job, tu, obj, target, profile, measured):
    """Copy this compile's three original files together, never fabricating a receipt."""
    receipt = obj.with_suffix(".obj.compile.json")
    capture = obj.with_suffix(".obj.includes.json")
    files = (receipt, capture, obj)
    if any(path.is_symlink() or not path.is_file() for path in files):
        raise ValueError("missing or unsafe compiler output")
    snapshot = {path: path.read_bytes() for path in files}
    meta = focus.document(snapshot[receipt])
    if not measured or meta.get("object_sha256") != measured or hashlib.sha256(snapshot[obj]).hexdigest() != measured:
        raise ValueError("object changed between judgment and export")
    problems = judge.compiler_receipt_problems(job, tu, obj)
    if any(path.read_bytes() != snapshot[path] for path in files):
        raise ValueError("compiler artifacts changed while validating the export")
    if (problems or meta.get("compiler_contract") != profile
            or meta.get("include_capture") != "msvc-showIncludes-v1"):
        raise ValueError(f"invalid compiler receipt for {tu}: {problems}")
    directory, original = target
    fd = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW)
    created = []
    try:
        if (not os.path.samestat(original, os.fstat(fd)) or directory.resolve(strict=True) != directory
                or os.listdir(fd)):
            raise ValueError("obj_dir changed during compilation or is no longer empty")
        for path in files:
            handle = os.open(path.name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=fd)
            created.append(path.name)
            with os.fdopen(handle, "wb") as out, io.BytesIO(snapshot[path]) as source:
                shutil.copyfileobj(source, out)
    except BaseException:
        for name in created:
            os.unlink(name, dir_fd=fd)
        raise
    finally:
        os.close(fd)
    return str(directory / obj.name)


def load_reducer(view, root):
    """Import ci/managed-check/compare.py once, byte-identical to the pinned commit, without leaving CI paths."""
    saved = list(sys.path)
    try:
        compare = precheck.ci_modules()[1]
    finally:
        sys.path[:] = saved
    directory = (Path(root) / "ci" / "managed-check").resolve()
    digests = []
    for name in REDUCER_MODULES:
        module, pinned = sys.modules.get(name), f"ci/managed-check/{name}.py"
        origin = getattr(module, "__file__", None)
        if not origin or Path(origin).resolve() != directory / f"{name}.py":
            raise ValueError(f"baseline reducer module {name} is not {pinned}")
        if (view.tree.get(pinned, (None,))[0] not in ("100644", "100755")
                or Path(origin).read_bytes() != view.read(pinned)):
            raise ValueError(f"{pinned} differs from the pinned commit; serve a pin that matches this checkout")
        digests.append([name, hashlib.sha256(view.read(pinned)).hexdigest()])
    if any(not callable(getattr(compare, name, None)) for name in REDUCER_API):
        raise ValueError("ci/managed-check/compare.py lacks the baseline reducer")
    return compare, hashlib.sha256(json.dumps(digests, separators=(",", ":")).encode("ascii")).hexdigest()


def contract(judge, tu, data):
    # Use the judge's actual effective flags, SDK choices and environment.
    text = data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    text = judge.effective_source(tu, text)
    flags, env, _ = judge.compile_settings(text)
    return judge.compilation_contract(flags, env, judge.compiler_base(text))


def dirty_status(repo, sha):
    """One read-only Git call for HEAD, the whole index and ignored worktree edits."""
    with Git(repo) as git:
        records = git.run("-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
                          "status", "--porcelain=v2", "-z", "--branch", "--no-ahead-behind",
                          "--no-renames", "--untracked-files=all", "--ignore-submodules=none").split(b"\0")
    if b"# branch.oid " + sha.encode("ascii") not in records:
        raise ValueError("dirty_paths requires HEAD at the pinned commit")
    paths = set()
    for record in records:
        if not record or record.startswith(b"# "):
            continue
        if record.startswith(b"? "):
            name = record[2:]
        elif record.startswith(b"1 "):
            _, status, _, _, _, _, _, _, name = record.split(b" ", 8)
            if status not in (b".M", b".D", b".T"):
                raise ValueError(f"dirty_paths refuses staged or intent-to-add changes: {os.fsdecode(name)!r}")
        else:
            raise ValueError("dirty_paths refuses staged, conflicted or unknown Git status records")
        paths.add(os.fsdecode(name))
    return paths


def read_overlay(repo, paths, tu, annotations, rules):
    """Always read bytes, even on a Git stat-cache hit or an unchanged mtime."""
    inputs = {}
    remaining = focus.MAX_OVERLAY_BYTES
    for name in sorted(paths):
        limit = min(focus.MAX_FILE_BYTES, remaining)
        if name == tu:
            data = focus.dirty_bytes(repo, tu, annotations, rules, limit=limit)
        else:
            data = focus.worktree_bytes(repo, name, limit=limit)
            data.decode("utf-8-sig")
        inputs[name] = data
        remaining -= len(data)
    return inputs


def overlay_info(sha, tu, originals, inputs, ignored):
    files = {name: dict(base_sha256=hashlib.sha256(originals[name]).hexdigest(),
                        sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
             for name, data in inputs.items()}
    changed = [name for name, data in inputs.items() if data != originals[name]]
    if not changed:
        raise ValueError("no allowlisted file differs from the pinned commit")
    # The pin covers omitted files. Unrelated worktree edits are never compiler inputs.
    identity = json.dumps([sha, tu, files], sort_keys=True, separators=(",", ":")).encode("ascii")
    return dict(scope=focus.OVERLAY_SCOPE, dirty_id=hashlib.sha256(identity).hexdigest(),
                dirty_files=files, changed_paths=changed, ignored_dirty_paths=sorted(ignored))


class Session:
    def __init__(self, repo, sha, judge, job, locks, config):
        self.repo, self.sha = repo, sha
        self.judge, self.job, self.locks = judge, job, locks
        self.roots = precheck.verify_toolchain.roots_from_config(config)
        self.manifest = precheck.verify_toolchain.load_manifest()
        self._baselines = OrderedDict()
        self._reducer = None
        with judge.Permit(root=locks):
            judge.judge_workers(1)
            self._verify_demangler()
            self.view = judge.GitInputs(judge.BARE, sha)
            self.canonical()
            # The judge's own export: the whole pinned archive, once per session.
            if self.view.sha != sha or judge.export(sha, job) != sha:
                raise ValueError("wrong judge projection")
            self.ledger = judge.ledger(job)

    def _verify_demangler(self):
        # Newer judges pin the demangler binary. Older ones check it on first use.
        verify = getattr(self.judge, "verify_demangler", None)
        if verify is not None:
            verify()

    def canonical(self):
        # The judge's own rule: the pinned config must equal generated main, read afresh.
        judge = self.judge
        self.view.canonical(judge.GitInputs(judge.BARE, "main"))

    def check_inputs(self):
        # Git metadata is immutable. Main, the checker, compiler and SDK
        # inputs can change between queries. Never reuse a verdict.
        self.canonical()
        judge = self.judge
        if judge.checker_hash() != judge.IMPORTED_CHECKER:
            raise RuntimeError("CHECKER_CHANGED: restart focus")
        self._verify_demangler()
        checked = precheck.verify_toolchain.verify(self.roots, self.manifest, binaries_only=True)
        if not checked.ok:
            raise precheck.SetupError("compiler changed: " + ", ".join(checked.errors))
        judge._OVERLAY = None  # Revalidate the shared STLport inputs for this compile.
        judge.build.dxsdk_root.cache_clear()

    def reducer(self):
        # Loaded on the first comparison only. Plain requests never import CI code.
        if self._reducer is None:
            self._reducer = load_reducer(self.view, precheck.REPO_ROOT)
        module, digest = self._reducer
        if sys.modules.get(REDUCER_MODULES[0]) is not module:
            raise RuntimeError("REDUCER_CHANGED: restart focus")
        return module, digest

    def baseline_identity(self, tu, original, reducer_digest):
        """Everything a clean pinned judgment of TU depends on. A cached baseline is reused only while it is equal."""
        judge = self.judge
        return {"pin": self.sha, "tu": tu, "source_sha256": hashlib.sha256(original).hexdigest(),
                "checker": judge.IMPORTED_CHECKER, "compiler_contract": contract(judge, tu, original),
                "reducer": reducer_digest}

    def cached_baseline(self, tu, identity):
        cached = self._baselines.get(tu)
        if cached is None:
            return None
        if not focus.baseline_sealed(cached) or cached["identity"] != identity:
            # Never compare against a stale or altered baseline. Rejudge the pin instead.
            del self._baselines[tu]
            return None
        self._baselines.move_to_end(tu)
        return cached

    def store_baseline(self, tu, snapshot):
        self._baselines[tu] = snapshot
        self._baselines.move_to_end(tu)
        while len(self._baselines) > MAX_BASELINES:
            self._baselines.popitem(last=False)

    def load_baseline(self, tu, originals, identity, reducer):
        """A clean compile of the pinned TU and pinned headers in the same private projection."""
        cached = self.cached_baseline(tu, identity)
        if cached is not None:
            return cached, True
        judge, job = self.judge, self.job
        with projection(judge, job, tu, originals, {}) as obj:
            unit = judge.judge_tu(job, tu, self.ledger)
            judge.resolve_batch_extras({tu: unit})
            for name, data in originals.items():
                path = job / name
                if path.resolve(strict=True) != path or not path.is_file() or path.read_bytes() != data:
                    raise ValueError(f"private input changed during the baseline compile: {name}")
            snapshot = focus.baseline_snapshot(tu, unit, identity=identity, compare_module=reducer, judge=judge,
                                               obj=None if unit.get("error") else obj)
            if judge.checker_hash() != judge.IMPORTED_CHECKER:
                raise RuntimeError("CHECKER_CHANGED: restart focus")
        self.store_baseline(tu, snapshot)
        return snapshot, False

    def _lookup_targets(self, tu, address, rvas):
        if rvas is None:
            rvas = [address]
        elif address is not None or not isinstance(rvas, list) or not 2 <= len(rvas) <= 4:
            raise ValueError("supply two to four distinct rvas without rva")
        targets = []
        for value in rvas:
            tu, rva = focus.lookup(tu, value)
            if rva in targets:
                raise ValueError(f"duplicate RVA 0x{rva:08X}")
            targets.append(rva)
        return tu, tuple(targets)

    def diagnose(self, tu, targets, obj, dirty):
        judge = self.judge
        unit = judge.judge_tu(self.job, tu, self.ledger)
        measured = measure(obj)
        judge.resolve_batch_extras({tu: unit})
        rows = [focus.unit_row(unit, tu, rva) for rva in targets]

        def describe(item):
            body, relocations = judge.read_body(obj, item["symbol"])
            retail = judge.build.read_target_bytes(int(item["rva"], 16), item["comparison_size"])
            return focus.describe_body(item, vars(judge), body, relocations, retail)

        report = focus.diagnostic(self.repo, self.sha, tu, unit, rows, describe, dirty=dirty, resident=True)
        if measure(obj) != measured:
            raise ValueError("compiled object changed during diagnosis")
        if judge.checker_hash() != judge.IMPORTED_CHECKER:
            raise RuntimeError("CHECKER_CHANGED: restart focus")
        return report, measured, unit

    def answer(self, tu, address, dirty, obj_dir, *, rvas=None, dirty_paths=None, expect_dirty_id=None,
               compare_baseline=False):
        judge, job, view = self.judge, self.job, self.view
        if type(compare_baseline) is not bool:
            raise ValueError("compare_baseline must be a boolean")
        tu, targets = self._lookup_targets(tu, address, rvas)
        if view.tree.get(tu, (None,))[0] != "100644" or tu.casefold().startswith("src/code/tools/"):
            raise ValueError(f"expected a regular tracked game source: {tu}")
        if dirty_paths is not None or expect_dirty_id is not None:
            focus.validate_overlay(dirty, dirty_paths, expect_dirty_id, tu)
            if obj_dir is not None:
                raise ValueError("dirty_paths diagnostics are private and cannot export to obj_dir")
            for name in dirty_paths:
                if view.tree.get(name, (None,))[0] != "100644":
                    raise ValueError(f"expected a regular tracked file at the pinned commit: {name}")
        original = view.read(tu)
        source = original.decode("utf-8-sig")
        if len(targets) == 1:
            annotations = focus.check_target(self.sha, tu, targets[0], source, vars(judge),
                                             lambda path: view.read(path) if path in view.tree else None)
        else:
            # Only the single-RVA form accepts emitted rows from an expected sidecar.
            annotations = judge.ANNOT.findall(source)
            annotated = {int(value, 16) for value in annotations}
            owned = {int(row["rva"], 16) for row in judge.object_rows(tu) if row["role"] == "owned"}
            for rva in targets:
                if rva not in annotated or rva not in owned:
                    raise ValueError(f"0x{rva:08X} is not an annotated owned row in {tu} at {self.sha}")
        target = None if obj_dir is None else destination(obj_dir, self.repo, judge.BARE, job.parent)

        with judge.Permit(root=self.locks):
            self.check_inputs()
            originals, edits, info = {tu: original}, {}, {}
            if dirty_paths is not None:
                ignored = dirty_status(self.repo, self.sha).difference(dirty_paths)
                originals.update((name, view.read(name)) for name in dirty_paths if name != tu)
                # Save and restore even unchanged allowlisted headers. They can
                # be dependencies of a later request for a different TU.
                edits = read_overlay(self.repo, dirty_paths, tu, annotations, vars(judge))
                info = overlay_info(self.sha, tu, originals, edits, ignored)
                if expect_dirty_id is not None and info["dirty_id"] != expect_dirty_id:
                    raise ValueError("stale dirty input identity: expect_dirty_id does not match")
            elif dirty:
                with Git(self.repo) as git:
                    focus.check_dirty(git, self.sha, tu)
                    edits[tu] = focus.dirty_bytes(self.repo, tu, annotations, vars(judge))
            source_bytes = edits.get(tu, original)
            profile = None
            if tu in edits or target:
                profile = contract(judge, tu, original)
                if tu in edits and contract(judge, tu, edits[tu]) != profile:
                    raise ValueError("dirty source changes the pinned compiler settings")
            baseline = identity = reducer = None
            baseline_cached = False
            if compare_baseline:
                reducer, reducer_digest = self.reducer()
                identity = self.baseline_identity(tu, original, reducer_digest)
                if dirty:
                    baseline, baseline_cached = self.load_baseline(tu, originals, identity, reducer)

            with projection(judge, job, tu, originals, edits) as obj:
                report, measured, unit = self.diagnose(tu, targets, obj, dirty)
                if dirty_paths is not None:
                    if read_overlay(self.repo, dirty_paths, tu, annotations, vars(judge)) != edits:
                        raise ValueError("dirty inputs changed during compilation")
                    if dirty_status(self.repo, self.sha).difference(dirty_paths) != ignored:
                        raise ValueError("ignored dirty paths changed during compilation")
                    for name, data in originals.items():
                        path = job / name
                        if (path.resolve(strict=True) != path or not path.is_file()
                                or path.read_bytes() != edits.get(name, data)):
                            raise ValueError(f"private input changed during compilation: {name}")
                elif dirty:
                    with Git(self.repo) as git:
                        focus.check_dirty(git, self.sha, tu)
                if compare_baseline:
                    unit_obj = None if unit.get("error") else obj
                    if not dirty:
                        # This compile is itself a clean judgment of the pin.
                        baseline = self.cached_baseline(tu, identity)
                        baseline_cached = baseline is not None
                        if baseline is None:
                            baseline = focus.baseline_snapshot(tu, unit, identity=identity, compare_module=reducer,
                                                               judge=judge, obj=unit_obj)
                    report["baseline_comparison"] = focus.compare_against_baseline(
                        tu, baseline, unit, rev=self.sha, baseline_cached=baseline_cached, targets=targets,
                        compare_module=reducer, judge=judge, obj=unit_obj, dirty_paths=dirty_paths)
                    if measure(obj) != measured:
                        raise ValueError("compiled object changed during the baseline comparison")
                    if not dirty and not baseline_cached:
                        self.store_baseline(tu, baseline)
                report.update(cache_hit=False, source_sha256=hashlib.sha256(source_bytes).hexdigest(), **info)
                if target and report["exit_code"] == 0:
                    report["object_path"] = export_object(judge, job, tu, obj, target, profile, measured)
                return report


def _stage_retail(repo, sha, private):
    # The judge reads the reference image from this staged copy of the pinned
    # Git blob, never from the worktree, even in a sparse or dirty checkout.
    data = focus.retail_blob(repo, sha)
    path = private / "game.dat"
    with path.open("xb") as image:
        image.write(data)
    return path


def run(repo, sha, source, output, *, idle=None):
    with ExitStack() as stack:
        stack.enter_context(redirect_stdout(sys.stderr))  # Reserve output for JSONL.
        with Git(repo) as git:
            if (not focus.OBJECT_ID.fullmatch(sha)
                    or git.run("rev-parse", "--verify", "--end-of-options", sha + "^{commit}").strip() != sha.encode()):
                raise ValueError("expected a full commit ID")
        for tool in ("wine", "wineboot", "wineserver"):
            if not shutil.which(tool):
                raise precheck.SetupError(f"--serve requires {tool} on the host")
        config = precheck.load_toolchain(None, auto_setup=False)
        common = precheck.git_common_dir(repo).resolve()
        locks = (Path(os.environ.get("BFME_JUDGE_STATE", Path.home() / ".cache/bfme2-judge")) / "locks").resolve()
        private = private_stage(stack, repo, common, locks)
        job, state = private / "job", private / "state"
        job.mkdir()
        state.mkdir()
        # This interpreter is dedicated to one session. No settings escape
        # to the invoking process or touch the caller's Wine prefix.
        retail = _stage_retail(repo, sha, private)
        env = backends.judge_environment(config, repo_git_dir=common, retail=retail, state=state)
        env.setdefault("BFME_JUDGE_RUNNER", str(Path.home() / "open-bfme-2-toolchain"))
        (state / "tmp").mkdir()
        os.environ.update(env, HOME=str(private), TMPDIR=str(state / "tmp"))
        sys.path.insert(0, str(backends.JUDGE.parent))
        import host_permits

        # Keep the normal shared-host memory permit while holding the map.
        # Each request releases its work permit before waiting for input.
        permit = host_permits.local_run(root=locks)
        stack.callback(permit.__exit__, None, None, None)
        wine_ready = stack.enter_context(private_wine(state))
        import judge

        if (judge.PILOT != state or judge.WINE_PREFIX != state / "wine"
                or judge.BARE != common or judge.RETAIL != retail):
            raise precheck.SetupError("judge did not bind to the private focus session")
        session = Session(repo, sha, judge, job, locks, config)
        wine_ready()
        stream(sha, session.answer, source, output, idle=idle)


def terminate(signum, frame):
    # Unwind private storage, Wine and permits even while the input pipe is open.
    signal.signal(signum, signal.SIG_IGN)
    raise KeyboardInterrupt


def main(argv=None):
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("sha")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once")
    mode.add_argument("--idle-seconds", type=focus.idle_seconds)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.once is None:
            run(precheck.REPO_ROOT, args.sha, sys.stdin.buffer, sys.stdout, idle=args.idle_seconds)
            return 0
        # The same wire format and error handling as one resident request.
        output = io.StringIO()
        run(precheck.REPO_ROOT, args.sha, io.BytesIO(args.once.encode("utf-8")), output)
        report = json.loads(output.getvalue())
    except IdleExpired:
        print(f"focus: idle input timeout after {args.idle_seconds}s", file=sys.stderr)
        return 124
    except KeyboardInterrupt:
        return 130
    except focus.ERRORS + (ImportError,) as exc:
        if args.once is None:
            print(f"focus: {exc}", file=sys.stderr)
            return 2
        report = dict(focus.error_report(exc, True, overlay=True), rev=args.sha, hosted_verified=False)
    return focus.emit(report, args.json)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, terminate)
    sys.exit(main())
