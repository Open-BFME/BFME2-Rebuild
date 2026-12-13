#!/usr/bin/env python3
"""Fetch and verify the VC++ 7.1 toolchain from Open-BFME-1 and Open-BFME-2."""
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import verify_toolchain  # noqa: E402

CACHE_ENV = "BFME_TOOLCHAIN_CACHE"
DEFAULT_BFME1_URL = "https://github.com/Open-BFME/Open-BFME-1.git"
DEFAULT_BFME2_URL = "https://github.com/Open-BFME/Open-BFME-2.git"
FALLBACK_RUNNER_REV = "39cdd2ca5c409c01b9c08d5dae7b3835c59a8b25"
BFME1_SPARSE_PATHS = ("inputs/toolchains/vs2003",)
BFME2_SPARSE_PATHS = ("tools", "vendor/stlport", "vendor/stlport-4.6", "vendor/stlport-4.6-bfme", "vendor/dxsdk-aug2005", "reference/shims")
_GIT_OPTS = ("-c", "core.autocrlf=false", "-c", "core.longpaths=true")


class ToolchainSetupError(RuntimeError):
    """Automatic toolchain fetch or verification failed."""


def default_cache_dir(environ=None, os_name=None, home=None):
    env, osn, hm = os.environ if environ is None else environ, os.name if os_name is None else os_name, Path.home() if home is None else Path(home)
    if env.get(CACHE_ENV):
        return Path(env[CACHE_ENV]).expanduser()
    base = (Path(env["LOCALAPPDATA"]) if env.get("LOCALAPPDATA") else hm / "AppData" / "Local") if osn == "nt" else (Path(env["XDG_CACHE_HOME"]) if env.get("XDG_CACHE_HOME") else hm / ".cache")
    return base / "bfme2-rebuild" / "toolchain"


def default_demangler_path(environ=None, home=None):
    env, hm = os.environ if environ is None else environ, Path.home() if home is None else Path(home)
    return Path(env.get("BFME_JUDGE_STATE", hm / ".cache" / "bfme2-judge")) / "demangle"


def _run(argv, *, cwd=None, run=subprocess.run, description="command"):
    try:
        done = run(argv, cwd=str(cwd) if cwd else None, capture_output=True, text=True)
    except OSError as err:
        raise ToolchainSetupError(f"cannot start {argv[0]} ({description}): {err}") from err
    if done.returncode:
        tail = "\n".join((done.stderr or done.stdout or "").strip().splitlines()[-15:])
        raise ToolchainSetupError(f"{description} failed (exit {done.returncode}):\n{tail}")
    return done


def _sparse_checkout_bfme1(dest, url, *, refresh=False, run=subprocess.run):
    cl_exe = dest / "inputs/toolchains/vs2003/Program Files/Microsoft Visual Studio .NET 2003/Vc7/bin/cl.exe"
    if cl_exe.is_file() and not refresh:
        return dest
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    _run(["git", *_GIT_OPTS, "clone", "--filter=blob:none", "--no-checkout", "--depth=1", "--sparse", url, str(dest)], run=run, description="sparse-clone Open-BFME-1")
    _run(["git", "-C", str(dest), "sparse-checkout", "set", "--cone", *BFME1_SPARSE_PATHS], run=run, description="configure Open-BFME-1 sparse paths")
    _run(["git", "-C", str(dest), *_GIT_OPTS, "checkout"], run=run, description="checkout Open-BFME-1 vs2003 toolchain")
    return dest


def _sparse_checkout_bfme2(dest, url, revision, *, refresh=False, run=subprocess.run):
    if (dest / "vendor/stlport-4.6/stlport").is_dir() and (dest / "tools").is_dir() and not refresh:
        try:
            if _run(["git", "-C", str(dest), "rev-parse", "HEAD"], run=run, description="check Open-BFME-2 HEAD").stdout.strip() == revision:
                return dest
        except ToolchainSetupError:
            pass
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    _run(["git", "-C", str(dest), "init", "-q"], run=run, description="init Open-BFME-2 cache")
    _run(["git", "-C", str(dest), "remote", "add", "origin", url], run=run, description="set Open-BFME-2 remote")
    _run(["git", "-C", str(dest), "sparse-checkout", "set", "--cone", *BFME2_SPARSE_PATHS], run=run, description="configure Open-BFME-2 sparse paths")
    _run(["git", "-C", str(dest), "fetch", "--filter=blob:none", "--depth=1", "origin", revision], run=run, description=f"fetch Open-BFME-2 {revision[:12]}")
    _run(["git", "-C", str(dest), *_GIT_OPTS, "checkout", "-q", "FETCH_HEAD"], run=run, description="checkout Open-BFME-2 support tree")
    return dest


def try_build_wsl_demangler(*, repo_root=REPO_ROOT, which=shutil.which, run=subprocess.run):
    """On Windows with WSL installed, locate or compile the native Linux LLVM demangler inside WSL."""
    wsl = which("wsl.exe") or which("wsl")
    source = Path(repo_root) / "tools" / "judge" / "demangle.cpp"
    if not (wsl and source.is_file()):
        return None, None
    import backends as _backends
    wsl_src = _backends.wsl_path(source.resolve())
    script = (
        'set -e; '
        'out="${BFME_JUDGE_STATE:-$HOME/.cache/bfme2-judge}/demangle"; '
        'src="$1"; '
        'mkdir -p "$(dirname "$out")"; '
        'if [ ! -x "$out" ] || [ "$src" -nt "$out" ]; then '
        '  cxx="$(command -v c++ || command -v g++ || command -v clang++ || true)"; '
        '  lcfg="$(command -v llvm-config-18 || true)"; '
        '  if [ -z "$lcfg" ] && [ "${BFME_ALLOW_ANY_LLVM:-0}" = "1" ]; then lcfg="$(command -v llvm-config || true)"; fi; '
        '  if [ -n "$cxx" ] && [ -n "$lcfg" ]; then '
        '    tmp="$out.$$.tmp"; '
        '    "$cxx" -std=c++17 -O2 "$src" $("$lcfg" --ldflags --libs --system-libs) -o "$tmp" && mv -f "$tmp" "$out"; '
        '  fi; '
        'fi; '
        'if [ -x "$out" ]; then '
        '  printf "%s\\n%s\\n" "$out" "$(sha256sum "$out" | cut -d" " -f1)"; '
        'elif [ -x "$HOME/bin/bfme2-demangle" ]; then '
        '  printf "%s\\n%s\\n" "$HOME/bin/bfme2-demangle" "$(sha256sum "$HOME/bin/bfme2-demangle" | cut -d" " -f1)"; '
        'fi'
    )
    try:
        done = run([wsl, "-e", "sh", "-c", script, "sh", wsl_src], capture_output=True, text=True)
    except OSError:
        return None, None
    if done.returncode != 0:
        return None, None
    lines = [ln.strip() for ln in (done.stdout or "").splitlines() if ln.strip()]
    if len(lines) >= 2 and lines[0].startswith("/"):
        return lines[0], lines[1]
    return (lines[0], None) if lines and lines[0].startswith("/") else (None, None)


def try_build_demangler(output_path, *, repo_root=REPO_ROOT, which=shutil.which, run=subprocess.run, os_name=None, refresh=False):
    """On POSIX, compile tools/judge/demangle.cpp if c++ and llvm-config are installed."""
    os_name = os.name if os_name is None else os_name
    output_path = Path(output_path)
    if (os.name if os_name is None else os_name) == "nt":
        return None
    source = Path(repo_root) / "tools" / "judge" / "demangle.cpp"
    if output_path.is_file() and not refresh:
        if not source.is_file() or output_path.stat().st_mtime_ns >= source.stat().st_mtime_ns:
            return output_path
    cxx = which("c++") or which("g++") or which("clang++")
    llvm_cfg = which("llvm-config-18") or (which("llvm-config") if os.environ.get("BFME_ALLOW_ANY_LLVM") == "1" else None)
    if not (cxx and llvm_cfg and source.is_file()):
        return output_path if output_path.is_file() else None
    try:
        flags = _run([llvm_cfg, "--ldflags", "--libs", "--system-libs"], run=run, description="llvm-config").stdout.split()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_out = output_path.with_name(output_path.name + f".{os.getpid()}.tmp")
        _run([cxx, "-std=c++17", "-O2", str(source), *flags, "-o", str(tmp_out)], run=run, description="build demangler")
        os.replace(tmp_out, output_path)
        return output_path if output_path.is_file() else None
    except ToolchainSetupError:
        return output_path if output_path.is_file() else None


def setup(*, cache_dir=None, config_file=None, refresh=False, build_demangler=True,
          bfme1_url=DEFAULT_BFME1_URL, bfme2_url=DEFAULT_BFME2_URL, runner_rev=None,
          repo_root=REPO_ROOT, run=subprocess.run, which=shutil.which, os_name=None, quiet=False):
    cache_root = Path(cache_dir).expanduser().resolve() if cache_dir else default_cache_dir().resolve()
    if verify_toolchain._inside(cache_root, Path(repo_root)):
        raise ToolchainSetupError(f"{cache_root} is inside this checkout; keep the toolchain cache outside Git")
    target_config = Path(config_file).expanduser().resolve() if config_file else verify_toolchain.config_path()
    if verify_toolchain._inside(target_config, Path(repo_root)):
        raise ToolchainSetupError(f"refusing to write configuration inside this checkout: {target_config}")
    rev = runner_rev or verify_toolchain.runner_revision() or FALLBACK_RUNNER_REV
    bfme1_dir, bfme2_dir = cache_root / "open-bfme-1", cache_root / "open-bfme-2"
    if not quiet:
        print(f"Setting up VC++ 7.1 toolchain cache in {cache_root} ...", file=sys.stderr)
    _sparse_checkout_bfme1(bfme1_dir, bfme1_url, refresh=refresh, run=run)
    _sparse_checkout_bfme2(bfme2_dir, bfme2_url, rev, refresh=refresh, run=run)
    vc_base = bfme1_dir / "inputs/toolchains/vs2003"
    roots = verify_toolchain.Roots(vc71=vc_base / "Program Files/Microsoft Visual Studio .NET 2003", vcruntime=vc_base, runner=bfme2_dir)
    manifest = verify_toolchain.load_manifest()
    dx = verify_toolchain.parse_dxsdk_manifest(verify_toolchain.DXSDK_MANIFEST.read_text(encoding="utf-8")) if verify_toolchain.DXSDK_MANIFEST.is_file() else {}
    report = verify_toolchain.verify(roots, manifest, dxsdk_entries=dx)
    verify_toolchain.check_runner(report, report.roots.runner)
    if not report.ok:
        raise ToolchainSetupError("downloaded toolchain failed Boat manifest verification:\n  " + "\n  ".join(report.errors))

    demangler = None
    demangler_sha256 = None
    if build_demangler:
        effective_os = os.name if os_name is None else os_name
        if effective_os == "nt":
            demangler, demangler_sha256 = try_build_wsl_demangler(repo_root=repo_root, which=which, run=run)
        else:
            built = try_build_demangler(default_demangler_path(), repo_root=repo_root, which=which, run=run,
                                        os_name=os_name, refresh=refresh)
            if built is not None:
                demangler = str(built)
                if built.is_file():
                    demangler_sha256 = verify_toolchain.sha256_file(built)

    saved = verify_toolchain.save_config(report, target_config, demangler=demangler,
                                         demangler_sha256=demangler_sha256, manifest=manifest)
    return {
        "ok": True,
        "cache_dir": str(cache_root),
        "config_path": str(target_config),
        "config": saved,
        "cl_sha256": report.cl_sha256,
        "demangler": demangler,
        "warnings": report.warnings,
    }


def build_parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache-dir", type=Path)
    p.add_argument("--config", type=Path)
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--no-demangler", action="store_true")
    p.add_argument("--bfme1-url", default=DEFAULT_BFME1_URL)
    p.add_argument("--bfme2-url", default=DEFAULT_BFME2_URL)
    p.add_argument("--json", action="store_true")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        res = setup(cache_dir=args.cache_dir, config_file=args.config, refresh=args.refresh,
                    build_demangler=not args.no_demangler, bfme1_url=args.bfme1_url, bfme2_url=args.bfme2_url, quiet=args.json)
    except (ToolchainSetupError, verify_toolchain.ManifestError, OSError, ValueError) as err:
        print(json.dumps({"ok": False, "error": str(err)}, indent=2) if args.json else f"setup_toolchain.py: {err}", file=sys.stdout if args.json else sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"ok": True, "cache_dir": res["cache_dir"], "config": res["config_path"],
                          "cl_sha256": res["cl_sha256"], "demangler": res["demangler"], "warnings": res["warnings"]}, indent=2))
    else:
        print(f"OK: cl.exe {res['cl_sha256']} verified against docs/compiler-image.md.\nSaved toolchain config: {res['config_path']}")
        if res["demangler"]:
            print(f"Demangler ready: {res['demangler']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
