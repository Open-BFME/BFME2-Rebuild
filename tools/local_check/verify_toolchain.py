#!/usr/bin/env python3
"""Verify a local Visual C++ 7.1 toolchain against docs/compiler-image.md."""
import argparse, hashlib, json, os, re, subprocess, sys, time
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_DOC = REPO_ROOT / "docs" / "compiler-image.md"
DXSDK_MANIFEST = REPO_ROOT / "ci" / "managed-check" / "dxsdk-includes.manifest"
TOOLS_README = REPO_ROOT / "tools" / "README.md"

SECTION_BINARIES = "Required proprietary binary SHA-256 digests"
SECTION_SUBTREES = "Subtree manifest SHA-256 digests"
SECTION_FILES = "Approved STLport 4.6 overlay and allocator file digests"

CONFIG_VERSION = 1
CONFIG_ENV = "BFME_LOCAL_CHECK_CONFIG"
WORKERS_ENV = "BFME_TOOLCHAIN_WORKERS"
MAX_HASH_WORKERS = 8
WINDOWS_DEFAULT_HASH_WORKERS = 4
_HASH_CHUNK_SIZE = 64 * 1024
_HASH_BATCH_LIMIT = 32
_OPEN_READ_FLAGS = os.O_RDONLY | getattr(os, "O_BINARY", 0)

_HEX = r"[0-9a-f]{64}"
_FILE_ROW = re.compile(r"^\|\s*`(tools/[^`]+)`\s*\|\s*`(" + _HEX + r")`\s*\|\s*$")
_SUBTREE_ROW = re.compile(r"^\|\s*`(tools/[^`]+)`\s*\|\s*([\d,]+)\s*\|\s*`(" + _HEX + r")`\s*\|\s*$")
_RUNNER_REVISION = re.compile(r"Use revision `([0-9a-f]{40})`")
GUIDANCE = (
    "Point --vc71-root at your licensed Microsoft Visual Studio .NET 2003 directory outside Git. "
    "Every file must match docs/compiler-image.md byte for byte."
)


class ManifestError(ValueError):
    """docs/compiler-image.md is missing an expected digest table."""


@dataclass
class Manifest:
    binaries: dict
    subtrees: dict
    files: dict
    digest: str = ""


def _section(text, title):
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.lstrip().startswith("#") and line.strip().lstrip("#").strip() == title:
            body = []
            for nxt in lines[i + 1:]:
                if nxt.lstrip().startswith("#"):
                    break
                body.append(nxt)
            return body
    raise ManifestError(f"docs/compiler-image.md has no section titled {title!r}")


def parse_manifest(text):
    binaries = {m[1]: m[2] for l in _section(text, SECTION_BINARIES) if (m := _FILE_ROW.match(l.strip()))}
    subtrees = {m[1]: (int(m[2].replace(",", "")), m[3]) for l in _section(text, SECTION_SUBTREES) if (m := _SUBTREE_ROW.match(l.strip()))}
    files = {m[1]: m[2] for l in _section(text, SECTION_FILES) if (m := _FILE_ROW.match(l.strip()))}
    if "tools/vc/Vc7/bin/cl.exe" not in binaries:
        raise ManifestError("the binary digest table does not pin tools/vc/Vc7/bin/cl.exe")
    return Manifest(binaries, subtrees, files, hashlib.sha256(text.encode("utf-8")).hexdigest())


def load_manifest(path=MANIFEST_DOC):
    return parse_manifest(Path(path).read_text(encoding="utf-8"))


def parse_dxsdk_manifest(text):
    return {p[2]: p[0] for l in text.splitlines() if len(p := l.split()) == 3 and re.fullmatch(_HEX, p[0])}


def sha256_file(path):
    fd = os.open(path, _OPEN_READ_FLAGS)
    try:
        h = hashlib.sha256()
        while chunk := os.read(fd, _HASH_CHUNK_SIZE):
            h.update(chunk)
        return h.hexdigest()
    finally:
        os.close(fd)


def hash_workers(workers=None, *, environ=None, os_name=None, cpu_count=None):
    if workers is not None:
        v = int(workers)
        if v < 1:
            raise ValueError(f"workers must be at least 1, got {v}")
        return min(v, MAX_HASH_WORKERS)
    raw = ((os.environ if environ is None else environ).get(WORKERS_ENV) or "").strip()
    if raw:
        try:
            v = int(raw)
        except ValueError:
            v = 0
        if v >= 1:
            return min(v, MAX_HASH_WORKERS)
    if (os.name if os_name is None else os_name) == "nt":
        return max(1, min((os.cpu_count() if cpu_count is None else cpu_count) or 1, WINDOWS_DEFAULT_HASH_WORKERS))
    return 1


def _digest_key(path):
    return os.fspath(path)


def _hash_batch(paths):
    return [sha256_file(p) for p in paths]


def _hash_paths(key_to_path, workers):
    keys, paths = list(key_to_path), list(key_to_path.values())
    count = min(workers, len(paths))
    if count <= 1:
        return dict(zip(keys, _hash_batch(paths)))
    from concurrent.futures import ThreadPoolExecutor
    size = max(1, min(_HASH_BATCH_LIMIT, len(paths) // (8 * count)))
    batches = [paths[i:i + size] for i in range(0, len(paths), size)]
    pool = ThreadPoolExecutor(max_workers=count)
    try:
        digests = [d for batch in pool.map(_hash_batch, batches) for d in batch]
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
    if len(digests) != len(keys):
        raise RuntimeError("hashed a different number of files than were queued")
    return dict(zip(keys, digests))


def _walk_files(root_dir):
    if not os.path.isdir(root_dir):
        return []
    entries, stack = [], [(os.fspath(root_dir), "")]
    while stack:
        cur, prefix = stack.pop()
        try:
            with os.scandir(cur) as it:
                children = list(it)
        except PermissionError:
            continue
        for e in children:
            rel = f"{prefix}/{e.name}" if prefix else e.name
            if e.is_dir(follow_symlinks=False):
                stack.append((e.path, rel))
            elif e.is_file():
                entries.append((e.path, rel))
    return entries


def _queue_tree(local_dir, queue):
    keyed = []
    for full, rel in _walk_files(local_dir):
        k = _digest_key(full)
        queue.setdefault(k, full)
        keyed.append((k, rel))
    return keyed


def _listing(keyed, manifest_prefix, digests):
    # Match tools/compiler-image/fresh-install.sh: sort by relative path in LC_ALL=C byte order, then hash.
    ordered = sorted(keyed, key=lambda pair: f"{manifest_prefix}/{pair[1]}".encode("utf-8"))
    lines = [f"{digests[key]}  {manifest_prefix}/{relative}\n".encode("utf-8") for key, relative in ordered]
    return len(lines), hashlib.sha256(b"".join(lines)).hexdigest()


def listing_digest(local_dir, manifest_prefix, *, workers=None):
    queue = {}
    keyed = _queue_tree(Path(local_dir), queue)
    return _listing(keyed, manifest_prefix, _hash_paths(queue, hash_workers(workers)))


@dataclass
class Roots:
    vc71: Path
    vcruntime: Path = None
    psdk: Path = None
    dxsdk: Path = None
    stlport46: Path = None
    overlay: Path = None
    allocator: Path = None
    runner: Path = None

    @classmethod
    def from_tools_root(cls, tools_root, **overrides):
        t = Path(tools_root)
        vals = dict(vc71=t / "vc", vcruntime=t / "vcruntime", dxsdk=t / "dx",
                    stlport46=t / "stlport-4.6", overlay=t / "overlay", allocator=t / "allocator")
        vals.update({k: v for k, v in overrides.items() if v is not None})
        return cls(**vals)

    def resolved(self):
        v = {k: (Path(val).expanduser().resolve() if val is not None else None) for k, val in self.__dict__.items()}
        if v["psdk"] is None:
            v["psdk"] = v["vc71"] / "Vc7" / "PlatformSDK"
        if v["runner"] is not None:
            if v["stlport46"] is None and (v["runner"] / "vendor" / "stlport-4.6").is_dir():
                v["stlport46"] = v["runner"] / "vendor" / "stlport-4.6"
            if v["dxsdk"] is None and (v["runner"] / "vendor" / "dxsdk-aug2005").is_dir():
                v["dxsdk"] = v["runner"] / "vendor" / "dxsdk-aug2005"
        if v["vcruntime"] is None:
            v["vcruntime"] = find_vcruntime(v["vc71"])
        return Roots(**v)

    def as_json(self):
        return {k: (str(val) if val is not None else None) for k, val in self.__dict__.items()}


def find_vcruntime(vc71):
    for c in (vc71.parent / "vcruntime", vc71, vc71 / "Vc7" / "bin", vc71 / "Common7" / "IDE",
              vc71.parent, vc71.parents[1] if len(vc71.parents) > 1 else vc71.parent):
        if (c / "msvcp71.dll").is_file():
            return c
    return vc71.parent / "vcruntime"


def local_path(roots, manifest_path):
    rest = manifest_path[len("tools/"):]
    for prefix, root in (("vc/Vc7/PlatformSDK", roots.psdk), ("vc", roots.vc71), ("vcruntime", roots.vcruntime),
                         ("dx", roots.dxsdk), ("stlport-4.6", roots.stlport46), ("overlay", roots.overlay),
                         ("allocator", roots.allocator)):
        if rest == prefix or rest.startswith(prefix + "/"):
            if root is None:
                return None
            tail = rest[len(prefix):].lstrip("/")
            return Path(root, *tail.split("/")) if tail else Path(root)
    return None


@dataclass
class Report:
    roots: Roots
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    checked: dict = field(default_factory=dict)
    cl_sha256: str = ""

    @property
    def ok(self):
        return not self.errors


def _check_file(report, roots, mp, expected, required, digests=None):
    path = local_path(roots, mp)
    if path is None:
        report.checked[mp] = "skipped"; return
    if not path.is_file():
        report.checked[mp] = "missing"
        (report.errors if required else report.warnings).append(f"missing {mp}: expected at {path}")
        return
    actual = (digests.get(_digest_key(path)) if digests else None) or sha256_file(path)
    if actual != expected:
        report.checked[mp] = "mismatch"
        report.errors.append(f"{mp} at {path}: SHA-256 {actual}, Boat pins {expected}")
        return
    report.checked[mp] = "ok"
    if mp == "tools/vc/Vc7/bin/cl.exe":
        report.cl_sha256 = actual


def _dxsdk_pins(roots, dxsdk_entries):
    return sorted(dxsdk_entries.items()) if dxsdk_entries and roots.dxsdk and (roots.dxsdk / "Include").is_dir() else []


def _read_inputs(roots, manifest, dxsdk_entries, binaries_only, workers):
    queue, walks = {}, {}
    def qfile(mp):
        p = local_path(roots, mp)
        if p is not None and p.is_file():
            queue.setdefault(_digest_key(p), os.fspath(p))
    for mp in sorted(manifest.binaries):
        qfile(mp)
    if not binaries_only:
        for mp in sorted(manifest.files):
            qfile(mp)
        for mp in sorted(manifest.subtrees):
            d = local_path(roots, mp)
            if d is not None and d.is_dir():
                walks[mp] = _queue_tree(d, queue)
        for name, _ in _dxsdk_pins(roots, dxsdk_entries):
            qfile("tools/dx/" + name)
    return _hash_paths(queue, hash_workers(workers)), walks


def verify(roots, manifest, *, strict=False, dxsdk_entries=None, binaries_only=False, workers=None):
    roots = roots.resolved()
    report = Report(roots)
    if not (roots.vc71 / "Vc7" / "bin").is_dir():
        report.errors.append(f"{roots.vc71} is not a Visual Studio .NET 2003 root (no Vc7/bin directory)")
    digests, walks = _read_inputs(roots, manifest, dxsdk_entries, binaries_only, workers)
    for mp, exp in sorted(manifest.binaries.items()):
        _check_file(report, roots, mp, exp, True, digests)
    if binaries_only:
        return report
    for mp, exp in sorted(manifest.files.items()):
        _check_file(report, roots, mp, exp, True, digests)
    for mp, (count, exp) in sorted(manifest.subtrees.items()):
        d = local_path(roots, mp)
        if d is None or not d.is_dir():
            report.checked[mp] = "skipped"; continue
        lc, act = _listing(walks[mp], mp, digests) if mp in walks else listing_digest(d, mp, workers=workers)
        if act == exp:
            report.checked[mp] = "ok"
        else:
            report.checked[mp] = "differs"
            (report.errors if strict else report.warnings).append(f"{mp} at {d}: {lc} files, listing SHA-256 {act}; Boat has {count} files, {exp}")
    for name, exp in _dxsdk_pins(roots, dxsdk_entries):
        _check_file(report, roots, "tools/dx/" + name, exp, True, digests)
    for name in ("vc71", "runner"):
        r = getattr(roots, name)
        if r is not None and _inside(r, REPO_ROOT):
            report.errors.append(f"{r} is inside this checkout; keep compilers and SDKs outside Git")
    return report


def _inside(path, parent):
    try:
        Path(path).resolve().relative_to(Path(parent).resolve())
        return True
    except ValueError:
        return False


def runner_revision(readme=TOOLS_README):
    m = _RUNNER_REVISION.search(Path(readme).read_text(encoding="utf-8"))
    return m[1] if m else None


def check_runner(report, runner, readme=TOOLS_README):
    if runner is None:
        return
    if not (runner / "tools").is_dir():
        report.errors.append(f"--runner-root {runner} has no tools/ directory (Open-BFME-2 support tree)"); return
    wanted = runner_revision(readme)
    try:
        actual = subprocess.run(["git", "-C", str(runner), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        actual = None
    if wanted and actual and actual != wanted:
        report.warnings.append(f"support checkout {runner} is at {actual}; tools/README.md measured {wanted}")


def config_path(environ=None, os_name=None, home=None):
    env, osn, hm = os.environ if environ is None else environ, os.name if os_name is None else os_name, Path.home() if home is None else Path(home)
    if env.get(CONFIG_ENV):
        return Path(env[CONFIG_ENV])
    base = (Path(env["LOCALAPPDATA"]) if env.get("LOCALAPPDATA") else hm / "AppData" / "Local") if osn == "nt" else (Path(env["XDG_CONFIG_HOME"]) if env.get("XDG_CONFIG_HOME") else hm / ".config")
    return base / "bfme2-rebuild" / "toolchain.json"


def save_config(report, path, *, demangler=None, demangler_sha256=None, manifest=None):
    path = Path(path)
    if _inside(path, REPO_ROOT):
        raise ValueError(f"refusing to write machine configuration inside the checkout: {path}")
    if demangler and demangler_sha256 is None:
        dem_path = Path(demangler)
        if dem_path.is_file():
            demangler_sha256 = sha256_file(dem_path)
    data = {"version": CONFIG_VERSION, "roots": report.roots.as_json(), "cl_sha256": report.cl_sha256,
            "manifest_sha256": manifest.digest if manifest else "", "demangler": demangler,
            "checked": report.checked, "warnings": report.warnings,
            "verified_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if demangler_sha256:
        data["demangler_sha256"] = demangler_sha256
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return data


def load_config(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("version") != CONFIG_VERSION or not data.get("roots", {}).get("vc71"):
        raise ValueError(f"{path} is not a toolchain configuration written by verify_toolchain.py")
    return data


def roots_from_config(data):
    return Roots(**{k: (Path(v) if v else None) for k, v in data["roots"].items()})


def build_parser():
    p = argparse.ArgumentParser(description=__doc__)
    for flag in ("--vc71-root", "--tools-root", "--vcruntime-root", "--psdk-root", "--dxsdk-root",
                 "--stlport-root", "--overlay-root", "--allocator-root", "--runner-root", "--demangler", "--config"):
        p.add_argument(flag, type=Path)
    p.add_argument("--workers", type=int)
    p.add_argument("--strict", action="store_true")
    p.add_argument("--no-save", action="store_true")
    p.add_argument("--json", action="store_true")
    return p


def main(argv=None):
    p = build_parser()
    args = p.parse_args(argv)
    if args.workers is not None and args.workers < 1:
        p.error("--workers must be at least 1")
    if args.vc71_root is None and args.tools_root is None:
        print("verify_toolchain.py: pass --vc71-root (or --tools-root).\n\n" + GUIDANCE, file=sys.stderr)
        return 2
    ov = dict(vc71=args.vc71_root, vcruntime=args.vcruntime_root, psdk=args.psdk_root, dxsdk=args.dxsdk_root,
              stlport46=args.stlport_root, overlay=args.overlay_root, allocator=args.allocator_root, runner=args.runner_root)
    roots = Roots.from_tools_root(args.tools_root, **ov) if args.tools_root is not None else Roots(**ov)
    try:
        manifest = load_manifest()
    except (OSError, ManifestError) as err:
        print(f"verify_toolchain.py: cannot read the Boat manifest: {err}", file=sys.stderr)
        return 1
    dx = parse_dxsdk_manifest(DXSDK_MANIFEST.read_text(encoding="utf-8")) if DXSDK_MANIFEST.is_file() else {}
    report = verify(roots, manifest, strict=args.strict, dxsdk_entries=dx, workers=args.workers)
    check_runner(report, report.roots.runner)
    if args.demangler is not None and not args.demangler.is_file():
        report.warnings.append(f"--demangler {args.demangler} does not exist yet (see tools/README.md)")
    target = args.config or config_path()
    saved = save_config(report, target, demangler=str(args.demangler) if args.demangler else None, manifest=manifest) if (report.ok and not args.no_save) else None
    if args.json:
        print(json.dumps({"ok": report.ok, "errors": report.errors, "warnings": report.warnings,
                          "checked": report.checked, "config": str(target) if saved else None}, indent=2))
    else:
        counts = {}
        for st in report.checked.values():
            counts[st] = counts.get(st, 0) + 1
        print("Checked against docs/compiler-image.md: " + ", ".join(f"{c} {s}" for s, c in sorted(counts.items())))
        for w in report.warnings: print("WARNING: " + w)
        for e in report.errors: print("ERROR: " + e)
        print((f"OK: cl.exe {report.cl_sha256} is the Boat compiler." + (f" Saved {target}" if saved else "")) if report.ok else "\n" + GUIDANCE)
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
