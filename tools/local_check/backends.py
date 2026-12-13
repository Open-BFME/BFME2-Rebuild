"""Backends for local pre-check: host, wsl, docker (full judge) and native, wine (compile-only)."""
import ast, contextlib, functools, os, re, shutil, struct, subprocess, sys, tempfile, types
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
        env["BFME_JUDGE_DEMANGLER"] = config["demangler"]
    if state is not None:
        env["BFME_JUDGE_STATE"] = convert(state)
        env["BFME_JUDGE_WINEPREFIX"] = convert(Path(state) / "wine")
    return env


def judge_arguments(revision, tus, objects=None):
    return ["--json", *([] if objects is None else ["--obj-dir", str(objects)]), revision, *tus]


def host_judge_command(revision, tus, *, python=None, repo_root=REPO_ROOT, objects=None):
    return [python or sys.executable, str(Path(repo_root) / JUDGE_RELATIVE), *judge_arguments(revision, tus, objects)]


def wsl_judge_command(revision, tus, env, *, repo_root=REPO_ROOT, wsl="wsl.exe", objects=None):
    return [wsl, "-e", "env", *(f"{k}={v}" for k, v in sorted(env.items())), "sh", "-c", _WSL_SCRIPT, "sh",
            wsl_path(Path(repo_root) / JUDGE_RELATIVE),
            *judge_arguments(revision, tus, None if objects is None else wsl_path(objects))]


def docker_judge_command(revision, tus, config, *, repo_root, git_common_dir, image=DEFAULT_IMAGE,
                         docker="docker", state_volume=STATE_VOLUME, objects=None):
    roots = config["roots"]
    bind = lambda s, t: ["--mount", f"type=bind,source={s},target={t},readonly"]
    cmd = [docker, "run", "--rm", "--network", "none",
           *bind(repo_root, "/work"), *bind(git_common_dir, "/git"), *bind(roots["vc71"], "/opt/vc71"),
           "--mount", f"type=volume,source={state_volume},target=/state"]
    if roots.get("vcruntime"): cmd += bind(roots["vcruntime"], "/opt/vcruntime")
    if roots.get("runner"): cmd += bind(roots["runner"], "/opt/runner")
    if objects is not None: cmd += ["--mount", f"type=bind,source={objects},target=/objects"]
    return cmd + [image, *judge_arguments(revision, tus, None if objects is None else "/objects")]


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


class ObjectReader:
    def __init__(self, parser_path=OBJECT_PARSER):
        rules = load_judge_rules({"struct": struct, "Path": Path}, parser_path, PARSER_NAMES)
        self._parser = types.SimpleNamespace(_object_layout=rules["_read_object_layout"])
        self.coff = functools.lru_cache(maxsize=64)(self._coff)

    def _coff(self, obj):
        return binary_model.COFF(obj, self._parser)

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


class CompilerBackend:
    def __init__(self, kind, roots, *, overlay=None, stlport45=None, allocator=None, wine="wine",
                 wineprefix=None, judge_path=JUDGE):
        if kind not in ("native", "wine"):
            raise ValueError(f"unknown compiler backend {kind!r}")
        self.kind, self.roots, self.vc = kind, roots, Path(roots.vc71)
        self.overlay, self.wine, self.wineprefix = (Path(overlay) if overlay else None), wine, wineprefix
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
        if self.overlay is None:
            raise ValueError("a // stlport46 unit needs the approved overlay; pass --overlay-root")
        return self.overlay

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
        mod = types.ModuleType("stlport_overlay")
        mod.TREE = Path(self.roots.stlport46) if self.roots.stlport46 else Path("stlport-4.6-not-configured")
        mod.ROOT = None
        prev = sys.modules.get("stlport_overlay")
        sys.modules["stlport_overlay"] = mod
        try:
            yield
        finally:
            if prev is None: sys.modules.pop("stlport_overlay", None)
            else: sys.modules["stlport_overlay"] = prev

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
