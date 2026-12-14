"""How the local pre-check runs the judge and the compiler on each host.

Judge backends (full Boat-equivalent comparison through tools/judge/bin/judge.py):
  host    Linux (or WSL itself) with Wine on PATH, the documented tools/README.md setup; or native
          Windows, where judge.py runs cl.exe directly and the pinned Linux demangler through WSL.
  wsl     Windows: the same judge inside WSL, reading this checkout through /mnt/<drive>.
  docker  Any host: tools/local_check/Dockerfile (Ubuntu 24.04 + the Boat Wine pin), with the
          verified VC7.1 root, the support checkout and the Git directory mounted read-only.

Compiler backends (compile-only smoke check, no byte comparison):
  native  Windows: cl.exe runs directly, no Wine.
  wine    Linux: wine cl.exe, the Boat command line.

On native Windows the judge uses msvcrt locks and thread workers (one judgment at a time, only
the cl.exe processes overlap) instead of fcntl and fork. Every judge backend can copy its COFF
objects to a host directory (judge.py --obj-dir), which ObjectReader reads on any host.
Both compiler backends build their flags with the
judge's own rule functions, read from tools/judge/bin/judge.py (load_judge_rules),
so no compile rule is restated here.
"""
import ast
import contextlib
import functools
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import types
from pathlib import Path, PureWindowsPath

REPO_ROOT = Path(__file__).resolve().parents[2]
JUDGE = REPO_ROOT / "tools/judge/bin/judge.py"
OBJECT_PARSER = REPO_ROOT / "tools/judge/runner-tools/build.py"
JUDGE_RELATIVE = "tools/judge/bin/judge.py"
DEFAULT_IMAGE = "bfme2-local-check"
STATE_VOLUME = "bfme2-judge-state"

RULE_NAMES = ("BASE", "ALLOWED", "STL_DEFAULT_LINES", "STL_DEFAULT_EXEMPT",
              "STATIC_CRT_LIBRARIES", "STATIC_CRT_LINE", "compiler_base", "effective_source", "compile_settings")
PARSER_NAMES = ("u16", "u32", "coff_name", "read_object_symbols", "defined_coff_indices",
                "IndexedCoffSymbols", "_read_object_layout")
sys.path[:0] = [str(REPO_ROOT / "tools/judge"), str(REPO_ROOT / "tools/judge/runner-tools")]
import binary_model, compiler_support  # noqa: E402
from cl_flags import OPTION_ENV  # noqa: E402

_WSL_SCRIPT = ('p="${BFME_JUDGE_WINEPREFIX:-$HOME/.cache/bfme2-judge/wine}"; '
               '[ -e "$p/dosdevices/z:" ] || { mkdir -p "$p" && WINEPREFIX="$p" WINEDEBUG=-all wineboot -i '
               '>/dev/null 2>&1 && WINEPREFIX="$p" wineserver -w; }; exec python3 "$@"')


def wsl_path(path):
    text = str(path)
    if text.startswith("/"):
        return text
    w = PureWindowsPath(text)
    if w.drive.startswith("\\\\"):
        if w.drive.lstrip("\\").split("\\")[0].lower() in ("wsl$", "wsl.localhost"):
            return "/" + "/".join(w.parts[1:])
        raise ValueError(f"{text}: network paths are not reachable from WSL")
    if not w.drive:
        raise ValueError(f"{text}: expected an absolute Windows path")
    return "/mnt/" + w.drive[0].lower() + "/" + "/".join(w.parts[1:])


def wine_z_path(path):
    return "Z:" + str(Path(path)).replace("/", "\\")


def judge_environment(config, *, repo_git_dir, retail, state=None, convert=str):
    roots = config["roots"]
    env = {"BFME_JUDGE_REPO": convert(repo_git_dir), "BFME_JUDGE_RETAIL": convert(retail),
           "VC71_ROOT": convert(roots["vc71"]), "LANG": "C", "LC_ALL": "C"}
    if roots.get("runner"):
        env["BFME_JUDGE_RUNNER"] = convert(roots["runner"])
    if config.get("demangler"):
        env["BFME_JUDGE_DEMANGLER"] = convert(config["demangler"])
    if config.get("demangler_sha256"):
        env["BFME_EXPECTED_DEMANGLER_SHA256"] = config["demangler_sha256"]
    if config.get("cl_sha256"):
        env["BFME_EXPECTED_CL_SHA256"] = config["cl_sha256"]
    for key in ("JUDGE_WORKERS", "JUDGE_CACHE", "JUDGE_HOST_SLOTS"):
        if key in os.environ:
            env[key] = os.environ[key]
    if state is not None:
        env["BFME_JUDGE_STATE"] = convert(state)
        env["BFME_JUDGE_WINEPREFIX"] = convert(Path(state) / "wine")
    return env


def windows_demangler_environment(env, *, run=subprocess.run, wsl="wsl.exe"):
    """Native Windows host judge: a toolchain.json demangler recorded as a WSL (POSIX) path becomes its
    \\wsl.localhost share path, which judge.py hashes from Windows and runs through WSL. Fails closed if
    WSL cannot map the configured demangler to an existing file so a configured pin is never silently dropped."""
    path = env.get("BFME_JUDGE_DEMANGLER")
    if not path or not path.startswith("/"):
        return env
    try:
        done = run([wsl, "-e", "wslpath", "-w", path], capture_output=True, text=True, timeout=60)
        share = (done.stdout or "").strip() if done.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError) as err:
        raise ValueError(f"configured WSL demangler {path!r} could not be resolved via {wsl}: {err}") from err
    if not share or not Path(share).is_absolute() or not Path(share).is_file():
        raise ValueError(f"configured WSL demangler {path!r} could not be resolved to an existing Windows file")
    env["BFME_JUDGE_DEMANGLER"] = share
    return env


def judge_arguments(revision, tus, objects=None, *, tu_file=None):
    export = [] if objects is None else ["--obj-dir", str(objects)]
    if tu_file is not None:
        return ["--json", *export, revision, "--tu-file", str(tu_file)]
    return ["--json", *export, revision, *tus]


def paired_judge_arguments(base, head, tus, *, base_objects=None, head_objects=None, tu_file=None):
    export = []
    if base_objects is not None:
        export += ["--base-obj-dir", str(base_objects)]
    if head_objects is not None:
        export += ["--head-obj-dir", str(head_objects)]
    if tu_file is not None:
        return ["--json", "--paired", base, head, *export, "--tu-file", str(tu_file)]
    return ["--json", "--paired", base, head, *export, *tus]


def host_judge_command(revision, tus, *, python=None, repo_root=REPO_ROOT, objects=None, tu_file=None):
    return [python or sys.executable, str(Path(repo_root) / JUDGE_RELATIVE),
            *judge_arguments(revision, tus, objects, tu_file=tu_file)]


def host_paired_judge_command(base, head, tus, *, python=None, repo_root=REPO_ROOT,
                              base_objects=None, head_objects=None, tu_file=None):
    return [python or sys.executable, str(Path(repo_root) / JUDGE_RELATIVE),
            *paired_judge_arguments(base, head, tus, base_objects=base_objects,
                                    head_objects=head_objects, tu_file=tu_file)]


# Initialize the judge's Wine prefix (Z: -> /) under an flock lock with a pending marker,
# auto-discover/build the pinned LLVM-18 Linux demangler when unset, and optionally adopt a
# native Linux ext4 toolchain ONLY after verifying its real compiler binaries and support
# tree against docs/compiler-image.md and BFME_EXPECTED_CL_SHA256 inside WSL.
_WSL_NATIVE_VERIFY_PY = (
    'import json,os,pathlib,re,shlex,sys; '
    'want=os.environ.get("BFME_EXPECTED_CL_SHA256",""); '
    'sys.exit(0) if not re.fullmatch(r"[0-9a-f]{64}",want) else None; '
    'cfg=pathlib.Path(os.path.expanduser("~/.config/bfme2-rebuild/toolchain.json")); '
    'sys.exit(0) if not cfg.is_file() else None; '
    'c=json.loads(cfg.read_text(encoding="utf-8")); '
    'r=c.get("roots") or {}; '
    'vc=r.get("vc71") or ""; rn=r.get("runner") or ""; dm=c.get("demangler") or ""; '
    'sys.exit(0) if not (vc.startswith("/") and not vc.startswith("/mnt/")) else None; '
    'repo=pathlib.Path(sys.argv[1]).resolve().parents[3]; '
    'sys.path.insert(0,str(repo/"tools"/"local_check")); '
    'import verify_toolchain as vt; '
    'manifest=vt.load_manifest(); '
    'rep=vt.verify(vt.roots_from_config(c),manifest,binaries_only=True); '
    'vc_p=pathlib.Path(vc); '
    'rt_ok=(len(vc_p.parents)>1 and vt.verify(vt.Roots(vc71=vc_p,vcruntime=vc_p.parents[1]),manifest,binaries_only=True).ok); '
    'sys.exit(0) if not (rep.ok and rt_ok and rep.cl_sha256==want) else None; '
    'out=["export VC71_ROOT="+shlex.quote(vc)]; '
    'rn_ok=bool(rn.startswith("/") and not rn.startswith("/mnt/") and pathlib.Path(rn,"tools").is_dir()); '
    'vt.check_runner(rep,pathlib.Path(rn)) if rn_ok else None; '
    'out.append("export BFME_JUDGE_RUNNER="+shlex.quote(rn)) if (rn_ok and rep.ok) else None; '
    'dm_sha=c.get("demangler_sha256") or ""; '
    'dm_ok=bool(not os.environ.get("BFME_JUDGE_DEMANGLER") and dm.startswith("/") and pathlib.Path(dm).is_file()); '
    'out.append("export BFME_JUDGE_DEMANGLER="+shlex.quote(dm)) if dm_ok else None; '
    'out.append("export BFME_EXPECTED_DEMANGLER_SHA256="+shlex.quote(dm_sha)) if (dm_ok and re.fullmatch(r"[0-9a-f]{64}",dm_sha)) else None; '
    'print("; ".join(out))'
)

_WSL_SCRIPT = (
    's="${BFME_JUDGE_STATE:-$HOME/.cache/bfme2-judge}"; '
    'p="${BFME_JUDGE_WINEPREFIX:-$s/wine}"; '
    'mkdir -p "$s"; '
    'if [ "${BFME_WSL_NATIVE_TOOLCHAIN:-1}" != "0" ] && [ -f "$HOME/.config/bfme2-rebuild/toolchain.json" ]; then '
    '  eval "$(python3 -B -c \'' + _WSL_NATIVE_VERIFY_PY + '\' "$1" 2>/dev/null || true)"; '
    'fi; '
    'if [ -z "${BFME_JUDGE_DEMANGLER:-}" ] || [ ! -x "${BFME_JUDGE_DEMANGLER:-}" ]; then '
    '  for cand in "$s/demangle" "$HOME/.cache/bfme2-judge/demangle" "$HOME/bin/bfme2-demangle"; do '
    '    if [ -x "$cand" ]; then export BFME_JUDGE_DEMANGLER="$cand"; break; fi; '
    '  done; '
    '  if [ -z "${BFME_JUDGE_DEMANGLER:-}" ] || [ ! -x "${BFME_JUDGE_DEMANGLER:-}" ]; then '
    '    src="$(dirname "$1")/../demangle.cpp"; '
    '    if [ -f "$src" ]; then '
    '      cxx="$(command -v c++ || command -v g++ || command -v clang++ || true)"; '
    '      lcfg="$(command -v llvm-config-18 || true)"; '
    '      if [ -z "$lcfg" ] && [ "${BFME_ALLOW_ANY_LLVM:-0}" = "1" ]; then lcfg="$(command -v llvm-config || true)"; fi; '
    '      if [ -n "$cxx" ] && [ -n "$lcfg" ]; then '
    '        out="$s/demangle"; '
    '        flock "$s/.demangle.lock" sh -c \'[ -x "$1" ] || { "$2" -std=c++17 -O2 "$3" $("$4" --ldflags --libs --system-libs) -o "$1.$$.tmp" && mv -f "$1.$$.tmp" "$1"; }\' sh "$out" "$cxx" "$src" "$lcfg" >/dev/null 2>&1 || true; '
    '        [ -x "$out" ] && export BFME_JUDGE_DEMANGLER="$out"; '
    '      fi; '
    '    fi; '
    '  fi; '
    'fi; '
    'if [ ! -e "$p/dosdevices/z:" ] || [ -e "$p/.bfme-boot-pending" ]; then '
    '  flock "$s/.wine.lock" sh -c \'p="$1"; if [ ! -e "$p/dosdevices/z:" ] || [ -e "$p/.bfme-boot-pending" ]; then mkdir -p "$p" "$p/.bfme-boot-pending" && WINEPREFIX="$p" WINEDEBUG=-all wineboot -i >/dev/null 2>&1 && WINEPREFIX="$p" wineserver -w && rmdir "$p/.bfme-boot-pending"; fi\' sh "$p"; '
    'fi; '
    'exec python3 -B "$@"'
)


def wsl_judge_command(revision, tus, env, *, repo_root=REPO_ROOT, wsl="wsl.exe", objects=None, tu_file=None):
    assignments = [f"{key}={value}" for key, value in sorted(env.items())]
    return [wsl, "-e", "env", *assignments, "sh", "-c", _WSL_SCRIPT, "sh",
            wsl_path(Path(repo_root) / JUDGE_RELATIVE),
            *judge_arguments(revision, tus, None if objects is None else wsl_path(objects),
                             tu_file=None if tu_file is None else wsl_path(tu_file))]


def wsl_paired_judge_command(base, head, tus, env, *, repo_root=REPO_ROOT, wsl="wsl.exe",
                             base_objects=None, head_objects=None, tu_file=None):
    assignments = [f"{key}={value}" for key, value in sorted(env.items())]
    return [wsl, "-e", "env", *assignments, "sh", "-c", _WSL_SCRIPT, "sh",
            wsl_path(Path(repo_root) / JUDGE_RELATIVE),
            *paired_judge_arguments(base, head, tus,
                                    base_objects=None if base_objects is None else wsl_path(base_objects),
                                    head_objects=None if head_objects is None else wsl_path(head_objects),
                                    tu_file=None if tu_file is None else wsl_path(tu_file))]


def docker_judge_command(revision, tus, config, *, repo_root, git_common_dir, image=DEFAULT_IMAGE,
                         docker="docker", state_volume=STATE_VOLUME, objects=None, tu_file=None):
    """Read-only mounts of the checkout, its Git objects, VC7.1 and the support tree; no network.

    OBJECTS, an existing host directory, is the only writable bind mount."""
    roots = config["roots"]

    def bind(source, target):
        return ["--mount", f"type=bind,source={source},target={target},readonly"]

    command = [docker, "run", "--rm", "--network", "none",
               *bind(repo_root, "/work"), *bind(git_common_dir, "/git"), *bind(roots["vc71"], "/opt/vc71"),
               "--mount", f"type=volume,source={state_volume},target=/state"]
    if roots.get("vcruntime"):
        command += bind(roots["vcruntime"], "/opt/vcruntime")
    if roots.get("runner"):
        command += bind(roots["runner"], "/opt/runner")
    if objects is not None:
        command += ["--mount", f"type=bind,source={objects},target=/objects"]
    if tu_file is not None:
        command += bind(tu_file, "/tus.txt")
    command += [image, *judge_arguments(revision, tus, None if objects is None else "/objects",
                                        tu_file=None if tu_file is None else "/tus.txt")]
    return command


def docker_build_command(*, image=DEFAULT_IMAGE, docker="docker", repo_root=REPO_ROOT):
    tools = Path(repo_root) / "tools"
    return [docker, "build", "-f", str(tools / "local_check/Dockerfile"), "-t", image, str(tools)]


def default_backend(*, compile_only, os_name=None, which=shutil.which):
    osn = os.name if os_name is None else os_name
    if osn == "nt":
        return "native" if compile_only else ("wsl" if (which("wsl.exe") or which("wsl")) else "docker")
    return "wine" if compile_only else ("host" if which("wine") else "docker")


def load_judge_rules(namespace, judge_path=JUDGE, names=RULE_NAMES):
    tree = ast.parse(Path(judge_path).read_text(encoding="utf-8"), str(judge_path))
    picked, found, wanted_set = [], set(), set(names)
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in wanted_set:
            picked.append(node); found.add(node.name)
        elif isinstance(node, ast.Assign):
            w = {t.id for t in node.targets if isinstance(t, ast.Name)} & wanted_set
            if w:
                picked.append(node); found |= w
    missing = sorted(wanted_set - found)
    if missing:
        raise RuntimeError(f"{judge_path} no longer defines {', '.join(missing)}; update tools/local_check")
    exec(compile(ast.Module(body=picked, type_ignores=[]), str(judge_path), "exec"), namespace)
    return namespace


@functools.lru_cache(maxsize=4)
def _object_parser_rules(parser_path):
    """Compile and cache COFF parser definitions once per parser path; never caches object bytes."""
    rules = load_judge_rules({"struct": struct, "Path": Path}, Path(parser_path), PARSER_NAMES)
    return rules["_read_object_layout"]


class ObjectReader:
    def __init__(self, parser_path=OBJECT_PARSER):
        self._read_layout = _object_parser_rules(str(Path(parser_path).resolve()))
        self._parser = types.SimpleNamespace(_object_layout=self._read_layout)
        self._by_content = {}

    def coff(self, obj):
        obj_path = Path(obj)
        data = obj_path.read_bytes()
        import hashlib as _hashlib
        key = (str(obj_path), _hashlib.sha256(data).digest())
        model = self._by_content.get(key)
        if model is None:
            layout = self._read_layout(str(obj_path), data=data)
            model = binary_model.COFF(obj_path, self._parser, layout=layout)
            if len(self._by_content) >= 64:
                self._by_content.pop(next(iter(self._by_content)))
            self._by_content[key] = model
        return model

    def read_body(self, obj, name):
        return self.coff(obj).body(name)


class RunnerView:
    def __init__(self, runner=None, *, stlport45=None, allocator=None):
        self.runner = Path(runner) if runner else None
        self.mapped = {"vendor/stlport": stlport45, "reference/shims/bfmealloc_alloconly": allocator}

    def __truediv__(self, name):
        m = self.mapped.get(str(name).replace("\\", "/"))
        if m is not None:
            return Path(m)
        if self.runner is None:
            raise ValueError(f"this unit needs {name} from the support checkout; pass --runner-root")
        return self.runner / name


_STLPORT_LOCK = threading.RLock()


def _default_overlay_state_root():
    if os.name == "nt":
        base = Path(os.environ["LOCALAPPDATA"]) if os.environ.get("LOCALAPPDATA") else Path.home() / "AppData" / "Local"
        return base / "bfme2-rebuild"
    base = Path(os.environ["XDG_CACHE_HOME"]) if os.environ.get("XDG_CACHE_HOME") else Path.home() / ".cache"
    return base / "bfme2-rebuild"


def materialize_stlport_overlay(runner, *, state_root=None):
    """Materialize the exact STLport 4.6 BFME overlay from RUNNER using stlport_overlay.py."""
    runner = Path(runner)
    tree = runner / "vendor" / "stlport-4.6"
    patches = runner / "vendor" / "stlport-4.6-bfme"
    if not (tree.is_dir() and patches.is_dir()):
        return None
    runner_tools = str(runner / "tools")
    judge_dir = str(REPO_ROOT / "tools" / "judge")
    runner_mod_dir = str(REPO_ROOT / "tools" / "judge" / "runner-tools")
    with _STLPORT_LOCK:
        added = []
        for d in (runner_mod_dir, judge_dir, runner_tools):
            if d not in sys.path:
                sys.path.append(d)
                added.append(d)
        prev_mod = sys.modules.pop("stlport_overlay", None)
        try:
            import stlport_overlay as so
            prev_root, prev_tree, prev_patches = so.ROOT, so.TREE, so.PATCHES
            try:
                so.ROOT = Path(state_root) if state_root else _default_overlay_state_root()
                so.TREE = tree
                so.PATCHES = patches
                return so.materialize()
            finally:
                so.ROOT, so.TREE, so.PATCHES = prev_root, prev_tree, prev_patches
        finally:
            if prev_mod is not None:
                sys.modules["stlport_overlay"] = prev_mod
            for d in added:
                if d in sys.path:
                    sys.path.remove(d)


class CompilerBackend:
    def __init__(self, kind, roots, *, overlay=None, stlport45=None, allocator=None, wine="wine",
                 wineprefix=None, judge_path=JUDGE):
        if kind not in ("native", "wine"):
            raise ValueError(f"unknown compiler backend {kind!r}")
        self.kind = kind
        self.roots = roots
        self.vc = Path(roots.vc71)
        self.overlay = Path(overlay) if overlay else None
        self._materialized_overlay = None
        self.wine = wine
        self.wineprefix = wineprefix
        self.rules = load_judge_rules({
            "re": re, "Path": Path, "compiler_support": compiler_support, "VC": self.vc,
            "build": types.SimpleNamespace(compiler_environment=self.environment, wine_path=self.path, dxsdk_root=self._dxsdk_root),
            "wine_path": self.path, "PILOT": None, "stlport46_overlay": self._overlay,
            "RUNNER": RunnerView(roots.runner, stlport45=stlport45, allocator=allocator)}, judge_path)

    @property
    def cl(self):
        return self.vc / "Vc7/bin/cl.exe"

    def path(self, path):
        return str(Path(path)) if self.kind == "native" else wine_z_path(Path(path).resolve())

    def _dxsdk_root(self):
        if self.roots.dxsdk is None:
            raise ValueError("a // dxsdk unit needs --dxsdk-root (DirectX SDK, August 2005)")
        return Path(self.roots.dxsdk)

    def _overlay(self):
        if self.overlay is not None:
            return self.overlay
        with _STLPORT_LOCK:
            if self._materialized_overlay is not None:
                return self._materialized_overlay
            if self.roots.runner is not None:
                built = materialize_stlport_overlay(self.roots.runner)
                if built is not None:
                    self._materialized_overlay = built
                    return built
        raise ValueError("a // stlport46 unit needs the approved overlay; pass --overlay-root "
                         "(the overlay/ directory of a compiler-image inputs tree)")

    def environment(self, root=None, source=None, base=None):
        root = Path(root or self.vc)
        env = {k: v for k, v in (os.environ if base is None else base).items() if k.upper() not in OPTION_ENV}
        dlls = [root / "Vc7/bin", root / "Common7/IDE"] + ([Path(self.roots.vcruntime)] if self.roots.vcruntime else [])
        env.update(INCLUDE=self.path(root / "Vc7/include"), LIB=self.path(root / "Vc7/lib"), LANG="C", LC_ALL="C")
        if self.kind == "native":
            env["PATH"] = os.pathsep.join([*map(str, dlls), env.get("PATH", "")])
        else:
            env.update(WINEPATH=";".join(self.path(d) for d in dlls), WINEDEBUG="-all", WINEDLLOVERRIDES="mscoree,mshtml=")
            if self.wineprefix:
                env["WINEPREFIX"] = str(self.wineprefix)
        return env

    @contextlib.contextmanager
    def _stlport_module(self):
        """compile_settings imports stlport_overlay for TREE; give it the verified STLport 4.6 tree."""
        with _STLPORT_LOCK:
            module = types.ModuleType("stlport_overlay")
            module.TREE = Path(self.roots.stlport46) if self.roots.stlport46 else Path("stlport-4.6-not-configured")
            module.ROOT = None
            previous = sys.modules.get("stlport_overlay")
            sys.modules["stlport_overlay"] = module
            try:
                yield
            finally:
                if previous is None:
                    sys.modules.pop("stlport_overlay", None)
                else:
                    sys.modules["stlport_overlay"] = previous

    def command(self, tu, text, obj):
        r = self.rules
        src = r["effective_source"](tu, text)
        with self._stlport_module():
            flags, env, _ = r["compile_settings"](src)
        argv = [str(self.cl), *r["compiler_base"](src), "-showIncludes", *flags, "-Iinclude", "-Fo" + self.path(obj), tu.replace("/", "\\")]
        return ([self.wine] + argv if self.kind == "wine" else argv), env


def compile_unit(backend, job, tu, *, timeout=420, run=subprocess.run):
    job = Path(job)
    text = (job / tu).read_text(encoding="utf-8-sig", errors="replace")
    obj = job / "obj" / (tu.replace("/", "_") + ".obj")
    obj.parent.mkdir(parents=True, exist_ok=True)
    obj.unlink(missing_ok=True)
    try:
        argv, env = backend.command(tu, text, obj)
    except ValueError as err:
        return False, [str(err)]
    wine = getattr(backend, "kind", None) == "wine"
    try:
        capture = tempfile.NamedTemporaryFile() if wine else contextlib.nullcontext(subprocess.PIPE)
    except OSError as err:
        return False, [f"cannot create compiler output file: {err}"]
    try:
        with capture as log:
            done = run(argv, cwd=job, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, timeout=timeout)
            if done.returncode == 0 and obj.exists():
                return True, []
            if wine:
                try:
                    log.seek(0); output = log.read()
                except OSError as err:
                    return False, [f"cannot read compiler output: {err}"]
            else:
                output = done.stdout or b""
        if isinstance(output, bytes):
            output = output.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return False, [f"cl.exe did not finish within {timeout} s"]
    except OSError as err:
        return False, [f"cannot start {argv[0]}: {err}"]
    lines = [l for l in output.splitlines() if "error" in l.lower() or "warning C4" in l][:25]
    return False, lines or output.strip().splitlines()[-25:]
