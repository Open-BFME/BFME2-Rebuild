import collections
import contextlib
import functools
import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

_JUDGE_DIR = str(Path(__file__).resolve().parents[1])
if _JUDGE_DIR not in sys.path:
    sys.path.append(_JUDGE_DIR)

import cl_flags
import stlport_overlay
from checker_configuration import RUNNER

ROOT = RUNNER

EXE = ROOT / "baselines" / "bfme2" / "workshop-vanilla-1.06" / "files" / "game.dat"

# Open-BFME-1 restructured its tree: Code/ -> game/, reference/ ->
# inputs/reference/, build/toolchains/ -> inputs/toolchains/, baselines/ ->
# inputs/baselines/, vendor/ -> inputs/vendor/. Every path this repo reaches
# into the submodule with goes through bfme1_subtree(), which probes both
# spellings, so a clone pinned to either submodule commit resolves the same
# logical subtree and nothing has to be set by hand.
BFME1_ROOT = ROOT / "reference" / "open-bfme-1"
_BFME1_LAYOUTS = {
    # logical name: (current upstream spelling, legacy spelling)
    "reference": ("inputs/reference", "reference"),
    "toolchains": ("inputs/toolchains", "build/toolchains"),
    "baselines": ("inputs/baselines", "baselines"),
    "vendor": ("inputs/vendor", "vendor"),
    "game": ("game", "Code"),
    "ledger": ("targets/game/reverse", "reverse"),
}

def bfme1_subtree(kind):
    """Relative posix path of one logical open-bfme-1 subtree, layout-agnostic.

    Returns the first spelling that exists, else the current upstream one, so
    a "missing submodule" message names where the tree belongs today rather
    than the location upstream retired.
    """
    candidates = _BFME1_LAYOUTS[kind]
    for relative in candidates:
        if (BFME1_ROOT / relative).exists():
            return relative
    return candidates[0]

def bfme1_path(kind, *parts):
    """Absolute path inside one logical open-bfme-1 subtree."""
    return BFME1_ROOT.joinpath(bfme1_subtree(kind), *parts)

# The default MSVC 7.1 toolchain and headers ship in Open-BFME-1. Explicit
# source compiler profiles may select a pinned service-pack compiler only.
DEFAULT_VC71_ROOT = bfme1_path(
    "toolchains", "vs2003", "Program Files", "Microsoft Visual Studio .NET 2003")
_WINE_PATH_CACHE = {}
_WINE_PATH_LOCK = threading.Lock()

def u16(data, offset):
    return struct.unpack_from("<H", data, offset)[0]

def u32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]

def hash_file(path, algorithm):
    digest = hashlib.new(algorithm)
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def pe_sections(data):
    pe_offset = u32(data, 0x3C)
    coff = pe_offset + 4
    section_count = u16(data, coff + 2)
    optional_size = u16(data, coff + 16)
    section_table = coff + 20 + optional_size

    sections = []
    for index in range(section_count):
        offset = section_table + index * 40
        name = data[offset : offset + 8].rstrip(b"\0").decode("ascii", errors="replace").strip()
        virtual_size = u32(data, offset + 8)
        virtual_address = u32(data, offset + 12)
        raw_size = u32(data, offset + 16)
        raw_pointer = u32(data, offset + 20)
        sections.append(
            {
                "name": name,
                "rva": virtual_address,
                "size": max(virtual_size, raw_size),
                "virtual_size": virtual_size,
                "raw_size": raw_size,
                "raw_pointer": raw_pointer,
            }
        )
    return sections

@functools.lru_cache(maxsize=1)
def exe_image():
    """The retail image and its section table, read once per process.

    The baseline is md5-verified and never rewritten during a run, so this is the
    same bytes every call. It used to be re-read per call: next_work.py asks for
    4,008 candidate bodies and spent 13 of its 14 seconds re-reading the same
    13 MB file and re-parsing the same section table.
    """
    data = EXE.read_bytes()
    return data, pe_sections(data)

# The comparison prints exactly `size` bytes of the compiled body, so a compiled
# length equal to the target length is the printer's doing and not a finding: ask
# for 900 bytes of a 631-byte target and it prints 900. Three banked partials were
# recorded citing an "exact length match" that was this artefact. When you want the
# real size of what cl emitted, read the COMDAT size locate.py reports.
def read_pe_bytes(data, sections, rva, size):
    """Read loaded section bytes, including the loader's zero-filled tail.

    PE VirtualSize can exceed SizeOfRawData. Those bytes have no file offset;
    reading beyond the raw section instead picks unrelated following file data.
    See https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#section-table-section-headers
    """
    if rva < 0 or size < 0 or rva + size > 0x100000000:
        raise ValueError("Invalid PE32 byte range")
    result = bytearray()
    while size:
        section = next((s for s in sections if s["rva"] <= rva < s["rva"] + s["size"]), None)
        if section is None:
            raise ValueError(f"RVA 0x{rva:08X} is outside all PE sections")
        relative = rva - section["rva"]
        count = min(size, section["size"] - relative)
        backed = min(count, max(0, section["raw_size"] - relative))
        if backed:
            offset = section["raw_pointer"] + relative
            contents = data[offset : offset + backed]
            if len(contents) != backed:
                raise ValueError(f"PE section {section['name']} has truncated raw data")
            result.extend(contents)
        result.extend(b"\0" * (count - backed))
        rva += count
        size -= count
    return bytes(result)

def read_target_bytes(rva, size):
    data, sections = exe_image()
    return read_pe_bytes(data, sections, rva, size)

def coff_name(data, symbol_offset, string_table):
    short_name = data[symbol_offset : symbol_offset + 8]
    if short_name[:4] == b"\0\0\0\0":
        string_offset = u32(short_name, 4)
        end = string_table.index(b"\0", string_offset)
        return string_table[string_offset:end].decode("ascii", errors="replace")
    return short_name.rstrip(b"\0").decode("ascii", errors="replace")

def read_object_symbols(data):
    symbol_table = u32(data, 8)
    symbol_count = u32(data, 12)
    string_table = data[symbol_table + symbol_count * 18 :]
    symbols = []
    index = 0
    while index < symbol_count:
        offset = symbol_table + index * 18
        name = coff_name(data, offset, string_table)
        value = u32(data, offset + 8)
        section_number = struct.unpack_from("<h", data, offset + 12)[0]
        aux_count = data[offset + 17]
        symbols.append({"name": name, "value": value, "section": section_number,
                        "storage": data[offset + 16], "aux": aux_count,
                        "type": u16(data, offset + 14)})
        for _ in range(aux_count):
            index += 1
            offset = symbol_table + index * 18
            symbols.append({"name": "", "value": 0, "section": 0, "aux": 0})
        index += 1
    return symbols

def defined_coff_indices(symbols):
    indices = {}
    for index, symbol in enumerate(symbols):
        if symbol["section"] > 0:
            indices.setdefault(symbol["name"], index)
    return indices

class IndexedCoffSymbols(list):
    """COFF records and their first definitions, owned by one parsed layout (and, once
    _function_starts asks, its function starts)."""

    def __init__(self, symbols):
        super().__init__(symbols)
        self.defined_indices = defined_coff_indices(self)
        self.function_starts = None

_LAYOUT_MEMO = collections.OrderedDict()
_LAYOUT_MEMO_SIZE = 256
_LAYOUT_LOCK = threading.Lock()
_LAYOUT_PINS = threading.local()

@contextlib.contextmanager
def pinned_object_layouts():
    """Within it, each object's layout is read once and kept: every later _object_layout of that path in this
    thread returns the bytes the first read saw, eliminating COFF snapshot TOCTOU."""
    outer = getattr(_LAYOUT_PINS, "pins", None)
    _LAYOUT_PINS.pins = {} if outer is None else outer
    try:
        yield
    finally:
        _LAYOUT_PINS.pins = outer


def _object_layout(path_str, mtime_ns=None, size=None):
    """Parsed COFF layout of the object at `path_str` as it is on disk now (_current_object_layout), or, inside
    pinned_object_layouts, as the scope's first read of it saw it."""
    pins = getattr(_LAYOUT_PINS, "pins", None)
    if pins is not None and path_str in pins:
        return pins[path_str]
    layout = _current_object_layout(path_str)
    if pins is not None:
        pins[path_str] = layout
    return layout

def _current_object_layout(path_str):
    """Parsed COFF layout of the object at `path_str` as it is on disk now.

    The gate reads the SAME multi-MB object once per ledger row; with generated
    claims putting hundreds of rows on one TU, re-parsing per row came to
    dominate full-gate wall time (91k rows over ~4k objects), so the last
    _LAYOUT_MEMO_SIZE layouts are kept. The memo is keyed on content: every call
    reads the file, and a layout is reused only when its bytes are the bytes just
    read. No stat field vouches for a file: a same-size rewrite within one tick
    of coarse file times, a restored mtime, Windows' creation-time ctime and
    clock skew all leave them as they were. A read the file changed during is
    not kept. (_object_layout keeps its callers' `mtime_ns` and `size`
    arguments.)"""
    with _LAYOUT_LOCK:
        cached = _LAYOUT_MEMO.get(path_str)
        if cached is not None:
            _LAYOUT_MEMO.move_to_end(path_str)
    before = os.stat(path_str)
    data = Path(path_str).read_bytes()
    after = os.stat(path_str)
    if cached is not None and len(cached[0]) == len(data) and cached[0] == data:
        return cached                           # the bytes it parsed: still them, read again now
    layout = _read_object_layout(path_str, data=data)
    stamp = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
    if stamp == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        with _LAYOUT_LOCK:
            _LAYOUT_MEMO[path_str] = layout
            _LAYOUT_MEMO.move_to_end(path_str)
            while len(_LAYOUT_MEMO) > _LAYOUT_MEMO_SIZE:
                _LAYOUT_MEMO.popitem(last=False)
    return layout

def _read_object_layout(path_str, mtime_ns=None, size=None, *, data=None):
    """The COFF layout (bytes, sections, IndexedCoffSymbols) of `data`, else of the file at `path_str`; no memo."""
    data = Path(path_str).read_bytes() if data is None else data
    section_count = u16(data, 2)
    symbol_table = u32(data, 8)
    symbol_count = u32(data, 12)
    string_table_offset = symbol_table + symbol_count * 18
    section_table = 20

    sections = []
    for index in range(section_count):
        offset = section_table + index * 40
        raw_name = data[offset : offset + 8].rstrip(b"\0")
        if raw_name.startswith(b"/") and raw_name[1:].isdigit():
            str_off = string_table_offset + int(raw_name[1:])
            end = data.find(b"\0", str_off)
            if end < 0:
                raise ValueError(f"unterminated long COFF section name at string offset {str_off}")
            sec_name = data[str_off:end].decode("ascii", errors="replace")
        else:
            sec_name = raw_name.decode("ascii", errors="replace")
        reloc_count = u16(data, offset + 32)
        reloc_pointer = u32(data, offset + 24)
        characteristics = u32(data, offset + 36)
        # IMAGE_SCN_LNK_NRELOC_OVFL (0x01000000): first 10-byte entry stores true 32-bit count.
        if characteristics & 0x01000000:
            if reloc_pointer + 10 > len(data):
                raise ValueError("COFF relocation overflow header exceeds object bounds")
            extended = u32(data, reloc_pointer)
            if extended <= reloc_count or reloc_pointer + extended * 10 > len(data):
                raise ValueError(f"invalid COFF relocation overflow count {extended}")
            reloc_pointer += 10
            reloc_count = extended - 1
        sections.append(
            {
                "name": sec_name,
                "raw_size": u32(data, offset + 16),
                "raw_pointer": u32(data, offset + 20),
                "reloc_count": reloc_count,
                "reloc_pointer": reloc_pointer,
                "characteristics": characteristics,
            }
        )

    return data, sections, IndexedCoffSymbols(read_object_symbols(data))

def vc71_root():
    root = Path(os.environ.get("VC71_ROOT", DEFAULT_VC71_ROOT))
    compiler = root / "Vc7" / "bin" / "cl.exe"
    if not compiler.exists():
        raise SystemExit(
            "MSVC 7.1 cl.exe not found. Set VC71_ROOT to a Visual Studio .NET 2003 "
            f"install root, or place it at {DEFAULT_VC71_ROOT.relative_to(ROOT)}."
        )
    return root

def wine_path(path):
    key = str(path)
    if os.name == "nt":
        return key
    with _WINE_PATH_LOCK:
        cached = _WINE_PATH_CACHE.get(key)
        if cached is not None:
            return cached
        winepath = shutil.which("winepath")
        if winepath is None:
            raise SystemExit("winepath not found. Install Wine to run MSVC 7.1 on this host.")
        # winepath is usually a run's first Wine program, so the Wine services
        # it boots (services.exe, winedevice.exe, plugplay, rpcss) inherit its
        # stdio, and under a persistent wineserver (`wineserver -p`) they
        # outlive this process: a pipe they hold never reaches EOF, so whatever
        # waits on this process's output never returns. Files, never pipes, and
        # named ones: Wine 8 drops what a program writes to an unnamed
        # (O_TMPFILE) file, so TemporaryFile came back empty.
        with tempfile.NamedTemporaryFile("w+") as out, tempfile.NamedTemporaryFile("w+") as err:
            code = subprocess.run([winepath, "-w", key], stdin=subprocess.DEVNULL, stdout=out,
                                  stderr=err).returncode
            out.seek(0)
            err.seek(0)
            if code:
                raise subprocess.CalledProcessError(code, [winepath, "-w", key], out.read(), err.read())
            converted = out.read().strip()
        _WINE_PATH_CACHE[key] = converted
        return converted

def stlport_include_dir():
    """Directory of STLport 4.5.3 headers, or None. The game linked STLport, so
    files using std:: containers must compile against it to byte-match (MSVC's own
    STL emits different code). Prefer a vendored copy; fall back to an env var."""
    candidates = [ROOT / "vendor" / "stlport"]
    env_root = os.environ.get("STLPORT_ROOT")
    if env_root:
        candidates.append(Path(env_root))
    for path in candidates:
        if (path / "list").exists():
            return path
    return None

# The vendored Zero Hour tree. Its whole value is being unmodified upstream, so
# its files carry neither the `// stlport` marker nor a `// cl:` line that a
# Code/ source uses to declare its build settings; a row sourced from here gets
# its flags from the path instead. Both settings below are what the 420-TU sweep
# compiled and matched with.
ZH_REFERENCE_ROOT = bfme1_path("reference", "CnC_Generals_Zero_Hour", "GeneralsMD", "Code")
# The base game beside it. BFME forked the SAGE engine before Zero Hour did, so
# where the expansion's copy of a translation unit drifted, the base game's copy
# is the one whose bodies still compile byte-true.
GENERALS_REFERENCE_ROOT = bfme1_path("reference", "CnC_Generals_Zero_Hour", "Generals", "Code")

def zh_reference_source(source):
    """`source` relative to whichever vendored SAGE tree holds it, or None.

    Lexical, not resolved(): a seat's reference/open-bfme-1 entries are
    symlinks into the main checkout, and resolving them escapes the tree this
    path was spelled in, so the containment check would miss every ZH source.
    """
    if source is None:
        return None
    for root in (ZH_REFERENCE_ROOT, GENERALS_REFERENCE_ROOT):
        try:
            return Path(os.path.abspath(source)).relative_to(root).as_posix()
        except ValueError:
            continue
    return None

def source_needs_stlport(source):
    """A source declares it needs STLport with a `// stlport` line near the top.
    STLport shadows standard headers (<cmath>, <cstring>, ...), so it must be
    opt-in per file — never on the global include path for STL-free matched files.

    This used to read only the first 2048 bytes looking for that line, the same
    fixed-window trap `source_extra_flags` below guards against for `// cl:`: a
    long leading comment block (e.g. a source with a long `// cl:` include-path
    line above its `// stlport` line) can push the marker past the window, and
    the file then silently builds without STLport with no error. Read the whole
    file instead — these are small text sources, so the cost is negligible."""
    if source is None:
        return False
    relative = zh_reference_source(source)
    if relative is not None:
        # The sweep's split over 420 vendored TUs, with no exceptions either way:
        # the WWVegas libraries match against MSVC's own STL, and every GameEngine
        # TU needs STLport (which took their compile rate from 29% to 94.6%).
        return not relative.startswith("Libraries/Source/WWVegas/")
    try:
        with Path(source).open("r", encoding="utf-8", errors="replace") as handle:
            head = handle.read()
    except OSError:
        return False
    return "// stlport" in head

def source_needs_platformsdk(source):
    """A source declares it needs the toolchain's Vc7/PlatformSDK/Include
    (windows.h and friends) with a `// platformsdk` line near the top. Opt-in
    per file, like `// stlport`: on the global path the SDK headers would
    replace the header set that cached exact objects were built against."""
    if source is None:
        return False
    try:
        with Path(source).open("r", encoding="utf-8", errors="replace") as handle:
            head = handle.read()
    except OSError:
        return False
    return re.search(r"^// platformsdk[ \t]*$", head, re.M) is not None

# The DirectX 9.0c SDK, August 2005: a compatible reconstruction input, not a
# recovered build input. game.dat imports d3dx9_27.dll, and this release's
# d3dx9core.h defines D3DX_SDK_VERSION 27. The repository vendors it; the file
# list in its PROVENANCE.txt is checked before a `// dxsdk` unit compiles, so a
# damaged or edited checkout stops the build instead of changing its bytes.
DXSDK_DIR = ROOT / "vendor" / "dxsdk-aug2005"
DXSDK_MANIFEST = DXSDK_DIR / "PROVENANCE.txt"
_DXSDK_ROW = re.compile(r"^([0-9a-f]{64})\s+(\d+)\s+(\S.*?)\s*$")

def dxsdk_manifest(path=DXSDK_MANIFEST):
    """[(relative path, sha256, size)] the SDK directory must hold."""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = _DXSDK_ROW.match(line)
        if match:
            rows.append((match.group(3), match.group(1), int(match.group(2))))
    if not rows:
        raise SystemExit(f"{path.relative_to(ROOT)}: no file rows")
    return rows

def verify_dxsdk(root, manifest):
    """Problems with `root` against `manifest`; empty when it is the SDK."""
    problems = []
    listed = set()
    for rel, sha256, size in manifest:
        path = root / rel
        if rel.startswith("Include/"):
            listed.add(rel.split("/", 1)[1].lower())
        if not path.is_file():
            problems.append(f"missing {rel}")
        elif path.stat().st_size != size or hash_file(path, "sha256") != sha256:
            problems.append(f"differs {rel}")
    include = root / "Include"
    if include.is_dir():
        # an extra header in Include/ can shadow one a unit expects elsewhere
        problems += [f"unlisted Include/{p.name}" for p in sorted(include.iterdir())
                     if p.name.lower() not in listed]
    return problems

@functools.lru_cache(maxsize=1)
def dxsdk_root():
    """The vendored SDK directory, once it matches its PROVENANCE.txt. Exits
    otherwise; there is no fallback to the reference/shims stand-ins."""
    problems = verify_dxsdk(DXSDK_DIR, dxsdk_manifest(DXSDK_MANIFEST))
    if problems:
        shown = "\n  ".join(problems[:8]) + (f"\n  ... {len(problems) - 8} more" if len(problems) > 8 else "")
        raise SystemExit(
            f"DirectX SDK (August 2005) at {DXSDK_DIR} does not match its "
            f"PROVENANCE.txt:\n  {shown}\n"
            "A `// dxsdk` unit needs it. Restore the tracked files with "
            "`git checkout -- vendor/dxsdk-aug2005`.")
    return DXSDK_DIR

def compiler_environment(root, source=None):
    # Never the caller's CL, _CL_, LINK, ML, CCC_OVERRIDE_OPTIONS...: cl.exe, link.exe, ml.exe and
    # clang read flags from them (tools/cl_flags.py OPTION_ENV), in any case.
    env = {name: value for name, value in os.environ.items() if name.upper() not in cl_flags.OPTION_ENV}
    bin_dir = root / "Vc7" / "bin"
    ide_dir = root / "Common7" / "IDE"
    base_dir = root.parents[1]

    if stlport_overlay.selected(source):
        stlport_overlay.materialize()
        stlport = stlport_overlay.TREE / "stlport"
    else:
        stlport = stlport_include_dir() if source_needs_stlport(source) else None

    if os.name == "nt":
        include = str(root / "Vc7" / "include")
        if source_needs_platformsdk(source):
            include += os.pathsep + str(root / "Vc7" / "PlatformSDK" / "Include")
        if stlport:
            include = str(stlport) + os.pathsep + include
        env["INCLUDE"] = include
        env["LIB"] = str(root / "Vc7" / "lib")
        # MSVC 7.1 runtime DLLs (msvcp71.dll) live in the toolchain root, not
        # bin/ or Common7/IDE/. Add base_dir so the compiler back-ends load.
        env["PATH"] = os.pathsep.join([str(bin_dir), str(ide_dir), str(base_dir), env.get("PATH", "")])
        return env

    include = wine_path(root / "Vc7" / "include")
    if source_needs_platformsdk(source):
        include += ";" + wine_path(root / "Vc7" / "PlatformSDK" / "Include")
    if stlport:
        include = wine_path(stlport) + ";" + include
    env["INCLUDE"] = include
    env["LIB"] = wine_path(root / "Vc7" / "lib")
    env["WINEPATH"] = ";".join(
        path
        for path in [wine_path(bin_dir), wine_path(ide_dir), wine_path(base_dir), env.get("WINEPATH", "")]
        if path
    )
    return env
