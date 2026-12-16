#!/usr/bin/env python3
"""Pilot judge: compile TUs of a bfme2-next revision and compare every annotated function to retail.

usage: judge.py REV TU [TU ...] [--diff 0xRVA] [--json] [--obj-dir DIR]
       judge.py REV --all [--json] [--obj-dir DIR]
  REV    a branch or commit in the local checker data
  TU     paths under src/
  --all  every src/**/*.cpp and *.c; an empty file list is refused, never read as "every file"
  --obj-dir  copy each unit's compiled object to DIR (src_path_unit.cpp.obj); a unit that did not compile has none
Statuses: MATCH (masked bytes equal, same length), PARTIAL n% (best compiled symbol), MISSING, COMPILE_ERROR.
"""
import hashlib
import collections, concurrent.futures, contextlib, csv, difflib, heapq, json, os, re, shutil, subprocess, sys, tarfile, io, tempfile, time, uuid, pickle, struct
from pathlib import Path

CODE_ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(CODE_ROOT))
from checker_configuration import DEMANGLER, FARM, REPO, RETAIL, RUNNER, RUNNER_MODULES, STATE, WINE_PREFIX
HOME = Path.home()
PILOT = STATE
PILOT.mkdir(parents=True, exist_ok=True)
os.environ["WINEPREFIX"] = str(WINE_PREFIX)
os.environ["TMPDIR"] = str(PILOT / "tmp")
(PILOT / "tmp").mkdir(exist_ok=True)
tempfile.tempdir = str(PILOT / "tmp")
BARE = REPO
sys.path.insert(1, str(RUNNER_MODULES))
sys.path.append(str(RUNNER / "tools"))
from checker_identity import checker_digest,verdict_digest
from host_permits import Permit,host_slots
CODE_ROOT=Path(__file__).resolve().parents[1]
# The result-cache key and the CHECKER_CHANGED guards use the verdict identity: operational edits (permits, dispatch,
# workers, logging) neither empty the cache nor void in-flight checks. Logs and receipts keep the full digest.
IMPORTED_CHECKER=verdict_digest(CODE_ROOT)
IMPORTED_FULL=checker_digest(CODE_ROOT)
from result_cache import GitInputs,ResultCache,namespace,digest_file,forget_namespaces,remembered_namespace,precompute_control_deps,blob_id,resolve_git_treeish
from binary_model import COFF,PE
from relocation_proof import Resolver
from emission_policy import folded_identity,classify_extras,compiler_local,GENERATED_DESCRIPTIONS,retained_sections,select_any_key,extra_blocker,resolve_batch_extras,verify_demangler,object_findings
from identity_index import map_index,symbol_index,function_span
import compiler_support
from upstream_proof import pristine_c
import asm_policy
import source_constructs
from functools import lru_cache
import build  # noqa: E402  (read-only use: retail bytes, COFF parsing, toolchain paths)

build.EXE = RETAIL
VC = build.vc71_root()
CL = str(VC / "Vc7" / "bin" / "cl.exe")
WINE = shutil.which("wine")
# Native Windows runs cl.exe directly (no Wine, no Z: mapping) and judges with threads instead of fork().
NATIVE = os.name == "nt"
BASE = ["-nologo", "-c", "-O2", "-GR-", "-EHsc-", "-O1", "-arch:SSE", "-G7", "-DNDEBUG", "-MD", "-EHsc", "-Gy"]
ALLOWED = re.compile(r"^[-/](O[12bdgistxy][0-9-]*|Ob[0-2]|Oy-?|G[3-7BRSZdrsyFfhz]-?|GS-?|Gy-?|EH[sca-]+|arch:SSE2?|Zc:[a-zA-Z]+-?|D[A-Za-z_][A-Za-z0-9_]*(=[A-Za-z0-9_]*)?|U[A-Za-z_]+|Zp[1248]?|J|vmg|vm[bsmv]|GX-?|GF|Gm-?|MD|MT|ML)$")
def wine_path(path):
    if NATIVE:return str(Path(path).resolve())
    # This private prefix has a verified Z: mapping to /. Avoid a Wine process for pure path conversion.
    if (WINE_PREFIX/'dosdevices/z:').resolve()!=Path('/'):raise ValueError('gen Wine Z: mapping changed')
    return 'Z:'+str(Path(path).resolve()).replace('/','\\')
# Preserve the reference environment builder, substituting only its pure path conversion locally.
_REFERENCE_WINE_PATH=build.wine_path
build.wine_path=wine_path
ENV = dict(build.compiler_environment(VC, None))
ENV["WINEDEBUG"] = "-all"
ANNOT = re.compile(r"//\s*FUNCTION:\s*BFME2\s+0x([0-9A-Fa-f]+)")
# Source policy (banned keywords, pragmas, __declspec, class bodies in a .cpp) lives in source_constructs.py; every
# gate string is `<reporting.GATES phrase>: <digest>#<ordinal>`, one per occurrence (source_constructs.gate_strings).
# Source shapes that buy bytes instead of recovering source: raw this-offset member access, inlining
# overrides, and per-TU macro switches that reshape shared headers.
SHORTCUTS = [
    (re.compile(r"\(\s*(?:const\s+)?(?:unsigned\s+)?char\s*\*\s*\)\s*this\s*\)?\s*\+"), "raw (char*)this+offset member access"),
    (re.compile(r"^\s*#\s*define\s+BFME_\w+", re.M), "per-TU BFME_ macro switch"),
]
PLACEHOLDER = re.compile(r"[Rr]va[0-9A-Fa-f]{6,8}|Bfme|^\$L\d+$|^uw_|Gen_t_|_0x[0-9A-Fa-f]{6}")
ANON = re.compile(r"\?A0x[0-9A-Fa-f]{8}")
# The similarity pass scores only pairs similarity_candidate can still accept, lazily (tests turn it off to compare
# with scoring every role-compatible pair).
FAST_SIMILARITY = True
class _Greatest:
    """Heap entry ordered largest key first."""
    __slots__ = ("key", "exact")
    def __init__(self, key, exact):
        self.key = key; self.exact = exact
    def __lt__(self, other):
        return self.key > other.key
LOG = PILOT / "log" / "judge.jsonl"


def checker_hash():return verdict_digest(CODE_ROOT)

def remote_judge(argv,misses,cache_only=False,keep_job=False,diff=None):
    if (misses or diff) and not cache_only:
        import host_permits
        remote_judge.held=host_permits.local_run()
    return None


def ledger_names():
    return map_index(MAP)['accepted_names']


def identity(symbol, names, pair):
    """Why a byte-exact body may not be credited, or None. `names` are the ledger's names at the address;
    `pair` maps an EH parent's ledger name to the symbol it matched as."""
    norm = lambda s: ANON.sub("?A0xHASH", s)
    if compiler_local(symbol):
        # A compiled _$E<n> (dynamic initializer or atexit terminator) is numbered per object: no name confirms or
        # refutes it, and the caller binds it by position (.CRT$XCU slot, atexit operand). Only a real name at the
        # address, one neither placeholder, nor _$E<n>, nor a ??__E/??__F description of the same role, contradicts it.
        real = [n for n in names if not PLACEHOLDER.search(n) and not compiler_local(n) and not n.startswith(GENERATED_DESCRIPTIONS)]
        return "compiled compiler-generated %s; the ledger's evidenced name is %s" % (symbol, sorted(real)[0]) if real else None
    if norm(symbol) in {norm(n) for n in names}:
        return None
    # A map row's _$E<n> is not evidence of a name either (every object restarts the count).
    real = [n for n in names if not PLACEHOLDER.search(n) and not compiler_local(n)]
    if any(n.startswith("__ehhandler$") for n in names):
        # a row may carry several handler names (a real parent and a placeholder alias: 148 rows); the old
        # next() over this frozenset chose one by Python's per-process string hash, so the verdict changed run to run.
        # The real parents decide, in sorted order; a placeholder parent only when no real one is listed.
        parents = sorted(n[len("__ehhandler$"):] for n in names if n.startswith("__ehhandler$"))
        real = [x for x in parents if not PLACEHOLDER.search(x)]
        got = symbol[len("__ehhandler$"):] if symbol.startswith("__ehhandler$") else None
        if got is not None and any(got == pair.get(x, x if not PLACEHOLDER.search(x) else got) for x in (real or parents)):
            return None
        parent = (real or parents)[0]
        return "EH handler credited to the wrong parent (expected parent %s, compiled %s)" % (pair.get(parent, parent), symbol)
    if any("?$" in n for n in names) and "?$" not in symbol:
        return "ledger name is a template instantiation; compiled symbol %s is a hand-written stand-in" % symbol
    if real:
        return "compiled as %s; the ledger's evidenced name is %s" % (symbol, sorted(real)[0])
    return None             # every ledger name is a placeholder: a rename is allowed (recorded)


MAP = None
MAP_NAME_INDEX = {}
_JOB_SYMBOLS = {}
_JOB_DRAFTS = {}

def check_configuration(job,verified_blobs=None):
    # Source branches cannot mint boundary evidence by deleting rows or rewriting symbol proof.
    raw_out = {}
    for name in ('map.json','header_manifest.json','symbols.json'):
        actual=(job/'config'/name).read_bytes()
        if verified_blobs is not None and ('config/'+name) in verified_blobs:
            if blob_id(actual)!=verified_blobs['config/'+name][1]:
                raise ValueError('candidate config/'+name+' differs from generated main; rebase/regenerate before judging')
        else:
            expected=subprocess.run(['git','--git-dir',str(BARE),'show','main:config/'+name],capture_output=True,check=True).stdout
            if actual!=expected:raise ValueError('candidate config/'+name+' differs from generated main; rebase/regenerate before judging')
        raw_out['config/'+name] = actual
    return raw_out

def ledger(job,verified_blobs=None):
    global MAP, MAP_NAME_INDEX
    raw = check_configuration(job,verified_blobs=verified_blobs)
    MAP, _ = _config_read(job / 'config/map.json', payload=raw.get('config/map.json'))
    # Warm shared immutable metadata before worker processes fork.
    for name in ('symbols.json','header_manifest.json'):
        p = job/'config'/name
        if p.exists():
            doc, _ = _config_read(p, payload=raw.get('config/'+name))
            if name == 'symbols.json':
                _JOB_SYMBOLS[str(p)] = doc
                symbol_index(doc)
    MAP_NAME_INDEX=map_index(MAP)['names']
    return {int(r['rva'],16):(r['size'],r['name'],'') for r in MAP['rows']}


def check_casefold_collisions(tree):
    """Refuse casefold collisions inside src/ and include/, matching hosted pool_compare.projection."""
    folded = {}
    for p in tree:
        if p.startswith(("src/", "include/")):
            k = p.casefold()
            if k in folded:
                raise ValueError(f"casefold collision in source projection: {folded[k]} and {p}")
            folded[k] = p


def _materialize_config_blobs(dest, tree):
    """Populate dest/config/* via content-addressed hardlinks in PILOT/config-blobs/<oid>."""
    items = [(p, m, oid) for p, (m, oid) in tree.items() if p.startswith("config/")]
    if not items or any(m not in ("100644", "100755") for _, m, _ in items):
        return False
    store = PILOT / "config-blobs"
    store.mkdir(parents=True, exist_ok=True)
    missing_oids = sorted({oid for _, _, oid in items if not (store / oid).is_file()})
    if missing_oids:
        payload = "".join(oid + "\n" for oid in missing_oids).encode("ascii")
        proc = subprocess.run(["git", "--git-dir", str(BARE), "cat-file", "--batch"],
                              input=payload, capture_output=True, check=True)
        buf = proc.stdout; pos = 0
        for oid in missing_oids:
            nl = buf.index(b"\n", pos)
            header = buf[pos:nl].decode("ascii").split()
            pos = nl + 1
            if len(header) < 3 or header[1] != "blob":
                raise ValueError("missing Git blob for config oid " + oid)
            size = int(header[2])
            data = buf[pos:pos + size]
            pos += size + 1
            if blob_id(data) != oid:
                raise ValueError("Git blob content mismatch for config oid " + oid)
            tmp = store / f".{oid}.{os.getpid()}.tmp"
            tmp.write_bytes(data)
            try:
                os.chmod(tmp, 0o444)
            except OSError:
                pass
            os.replace(tmp, store / oid)
    for rel, mode, oid in items:
        target = Path(dest) / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        src_blob = store / oid
        try:
            os.link(src_blob, target)
        except OSError:
            shutil.copyfile(src_blob, target)
    return True


def export(rev, dest, tus=None, tree=None):
    """Export only the hosted Boat projection (src, include, config, and needed expected sidecars)."""
    if tree is not None:
        check_casefold_collisions(tree)
    linked_config = (tree is not None) and _materialize_config_blobs(dest, tree)
    paths = ["src", "include"] if linked_config else ["src", "include", "config"]
    if tus and tree is not None and len(tus) <= 256:
        for tu in tus:
            if not tu.startswith("src/"):
                continue
            for suffix in (".json", ".neighbours.json"):
                candidate = "expected/" + tu[4:] + suffix
                if candidate in tree:
                    paths.append(candidate)
    else:
        paths.append("expected")
    data = subprocess.run(["git", "--git-dir", str(BARE), "archive", rev, "--", *paths], check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        t.extractall(dest, filter="data")
    return resolve_git_treeish(BARE, rev)


def masked(body, relocs, n):
    m = bytearray(body[:n])
    widths = {1: 2, 2: 2, 10: 2}
    for off, _t, _s in relocs:
        if _t==0:continue
        w = widths.get(_t, 4)
        for i in range(max(0, off), min(off + w, n)):
            m[i] = 0
    return bytes(m)


def mask_like(target, compiled_masked, relocs, n):
    t = bytearray(target[:n])
    widths = {1: 2, 2: 2, 10: 2}
    for off, _t, _s in relocs:
        if _t==0:continue
        w = widths.get(_t, 4)
        for i in range(max(0, off), min(off + w, n)):
            t[i] = 0
    return bytes(t)


class _LayoutKey:
    __slots__ = ("layout",)
    def __init__(self, layout):
        self.layout = layout
    def __hash__(self):
        return id(self.layout)
    def __eq__(self, other):
        return isinstance(other, _LayoutKey) and self.layout is other.layout

@lru_cache(maxsize=64)
def _coff_snapshot(path, layout_key):
    return COFF(Path(path), build, layout=layout_key.layout)

def coff(obj):
    path_str = str(obj)
    layout = build._object_layout(path_str)
    return _coff_snapshot(path_str, _LayoutKey(layout))
def read_body(obj,name,detail=False):return coff(obj).body(name,detail)
def code_symbols(obj):return coff(obj).code_symbols()
@lru_cache(maxsize=1)
def retail_pe():
    return PE(RETAIL)
# Content digests are required: this host can preserve both timestamps across rapid same-size writes.
# Keyed by (filename, sha256) so base and head share parsed immutable config JSONs across job directories.
_CONFIG_CACHE={}
_DRAFT_CACHE={}
import threading
_CONFIG_LOCK=threading.RLock()
def _config_read(path, payload=None):
    if payload is None:
        payload=path.read_bytes()
    digest=hashlib.sha256(payload).digest();key=(path.name,digest)
    with _CONFIG_LOCK:
        if key not in _CONFIG_CACHE:
            if len(_CONFIG_CACHE)>=16:_CONFIG_CACHE.pop(next(iter(_CONFIG_CACHE)))
            _CONFIG_CACHE[key]=json.loads(payload)
        return _CONFIG_CACHE[key],digest
def config_json(path, payload=None):return _config_read(path, payload=payload)[0]
def draft_index(job,path, payload=None):
    jkey=(str(job),str(path))
    cached=_JOB_DRAFTS.get(jkey)
    if cached is not None and payload is None:
        return cached
    document,digest=_config_read(path, payload=payload);key=(str(job),path.name,digest)
    with _CONFIG_LOCK:
        if key not in _DRAFT_CACHE:
            if len(_DRAFT_CACHE)>=8:_DRAFT_CACHE.pop(next(iter(_DRAFT_CACHE)))
            job_root=_canonical_disk_path(job) or job.resolve()
            _DRAFT_CACHE[key]={job_root/d['path']:d for d in document.get('drafts',[])}
        res=_DRAFT_CACHE[key]
        if len(_JOB_DRAFTS)>=8:_JOB_DRAFTS.pop(next(iter(_JOB_DRAFTS)))
        _JOB_DRAFTS[jkey]=res
        return res

def relocation_checker(job,obj,paired,unit=None):
    sym_path = job/'config/symbols.json'
    symbols = _JOB_SYMBOLS.get(str(sym_path))
    if symbols is None:
        symbols = config_json(sym_path) if sym_path.exists() else {}
    if symbols and symbols['map_snapshot']!=MAP['snapshot']:raise ValueError('symbols.json snapshot differs from map')
    if symbols and symbols['retail_sha256']!=retail_pe().sha256:raise ValueError('retail image differs from symbol evidence')
    return Resolver(coff(obj),retail_pe(),MAP,symbols,identity,paired,unit)


_DIR_CASE_CACHE={}
def _dir_case_map(directory,refresh=False):
    key=str(directory)
    if not refresh:
        cached=_DIR_CASE_CACHE.get(key)
        if cached is not None:return cached
    exact=set();folded={}
    try:
        with os.scandir(directory) as it:
            for e in it:
                exact.add(e.name)
                k=e.name.casefold()
                folded[k]=None if k in folded else e.name
    except OSError:
        return None
    val=(exact,folded)
    if len(_DIR_CASE_CACHE)>=4096:_DIR_CASE_CACHE.clear()
    _DIR_CASE_CACHE[key]=val
    return val

def _resolve_dir_part(cur,part):
    listing=_dir_case_map(cur)
    if listing is None:
        return part
    exact,folded=listing
    if part in exact:
        return part
    real=folded.get(part.casefold())
    if real is not None:
        return real
    # Directory may have gained new entries (e.g., new /tmp job dir); refresh once.
    listing=_dir_case_map(cur,refresh=True)
    if listing is None:
        return part
    exact,folded=listing
    if part in exact:
        return part
    return folded.get(part.casefold())

def _canonical_disk_path(path):
    """Resolve symlinks and recover true on-disk casing even on case-insensitive mounts (e.g. WSL /mnt/c/)."""
    resolved=Path(os.path.realpath(path))
    parts=resolved.parts
    if not parts:return resolved
    cur=Path(parts[0])
    for part in parts[1:]:
        real=_resolve_dir_part(cur,part)
        if real is None:return None
        cur=cur/real
    return cur

def existing_include(path):
    """Resolve an include path to its real on-disk canonical spelling, refusing ambiguous case matches."""
    try:
        if path.is_file():
            canon=_canonical_disk_path(path)
            return canon if canon is not None and canon.is_file() else None
    except OSError:
        pass
    current=Path(path.anchor)
    try:
        for part in path.parts[1:]:
            if part == '.' or part == '':
                continue
            if part == '..':
                current = current.parent
                continue
            real=_resolve_dir_part(current,part)
            if real is None:return None
            current=current/real
        if not current.is_file():return None
        canon=_canonical_disk_path(current)
        return canon if canon is not None and canon.is_file() else None
    except OSError:return None

def compiler_base(text):
    if re.search(r'^// cl-profile: upstream[ \t]*$',text,re.M):return ['-nologo','-c','-Gy']
    base=BASE
    # `// cl-arch: x87`: retail's object had no /arch:SSE (x87 code and branches where SSE gives cmov); VC7.1 has no
    # flag that turns /arch:SSE off once given, so the file asks for BASE without it.
    if re.search(r'^// cl-arch: x87[ \t]*$',text,re.M):base=[f for f in base if f!='-arch:SSE']
    if re.search(r'^// cl-runtime: static[ \t]*$',text,re.M):base=['-MT' if f=='-MD' else f for f in base]
    return base

# Per-process memos for the cache lookup (each check used to verify the STLport overlay and re-hash the toolchain and
# retail image twice). A tool digest is reused only while size, mtime, inode and ctime are all unchanged; any write
# changes ctime, which a restored mtime cannot hide. The include-namespace walk of a cache lookup is remembered per root
# until the end-of-run recheck (result_cache.remembered_namespace); cache_context's walk is never remembered.
_OVERLAY=None
_TOOL_DIGESTS={}
def stlport46_overlay():
    global _OVERLAY
    import stlport_overlay
    stlport_overlay.ROOT = PILOT
    if _OVERLAY is None:
        _OVERLAY = stlport_overlay.materialize()
    return _OVERLAY

def tool_digest(path):
    st = os.stat(path); key = (str(path), st.st_size, st.st_mtime_ns, st.st_ino, st.st_ctime_ns)
    if key not in _TOOL_DIGESTS:
        _TOOL_DIGESTS[key] = digest_file(path)
    return _TOOL_DIGESTS[key]

# STLport 4.6 is retail's STL, so it is the default for game C++: a .cpp under src/ that names no STL compiles exactly
# as if it ended with these lines (the lines a file used to carry by hand). Exempt: .c files, the pristine C trees,
# and a file that says `// msvcstl` (MSVC's own STL). A file with `// stlport46` or `// stlport` keeps its own lines.
STL_DEFAULT_LINES='\n// stlport46\n// cl: /D_STLP_USE_STATIC_LIB /D_STLP_USE_MALLOC /D_BFME_RETAIL_TREE_INSERT_LAYOUT\n'
STL_DEFAULT_EXEMPT=('src/zlib-1.1.4/','src/lua-4.0.1/')
# Libraries retail shows were built without /MD: their _CRTIMP calls (sprintf, atoi and the like) reach msvcr71 only
# through jmp [import] thunks, never through call [import] (docs/anti-patterns.md). Every unit under these paths
# compiles as if it ended with STATIC_CRT_LINE. /MT stands in for that runtime: the binary does not show /MT from /ML.
STATIC_CRT_LIBRARIES=('src/Code/Libraries/Source/Apt/','src/fesl/','src/Code/Libraries/Source/core/')
STATIC_CRT_LINE='\n// cl-runtime: static\n'
def effective_source(tu,text):
    if tu.startswith(STATIC_CRT_LIBRARIES):text+=STATIC_CRT_LINE
    if not tu.startswith('src/') or not tu.lower().endswith('.cpp') or tu.startswith(STL_DEFAULT_EXEMPT):return text
    if any(compiler_support.marker(text,m) for m in ('stlport46','stlport','msvcstl')):return text
    return text+STL_DEFAULT_LINES

def compile_settings(text):
    flags = [];roots=[VC/"Vc7/include"]
    for line in text.splitlines():
        if line.startswith("// cl:"):
            for tok in line[6:].split():
                tok = tok.replace("/", "-", 1) if tok.startswith("/") else tok
                if tok==compiler_support.ALLOC_TOKEN:flags.append(tok);continue
                if re.fullmatch(r'-W[0-4]',tok):flags.append(tok);continue
                if tok.startswith('-I') and tok[2:].startswith(('include/','src/')) and '..' not in Path(tok[2:]).parts and '\\' not in tok[2:]:flags.append(tok);continue
                if not ALLOWED.match(tok):
                    raise ValueError(f"flag refused: {tok}")
                flags.append(tok)
    allocation=compiler_support.allocator_requested(text,flags)
    flags=[x for x in flags if x!=compiler_support.ALLOC_TOKEN]
    if allocation and not (compiler_support.marker(text,'stlport') or compiler_support.marker(text,'stlport46')):raise ValueError('bfmealloc_alloconly requires // stlport or // stlport46')
    # STLport opt-in exactly as build.py: `// stlport` (4.5.3) or `// stlport46` (4.6 + BFME patch layer)
    # puts STLport ahead of the VC headers; without a marker the TU sees MSVC's own STL.
    env = dict(build.compiler_environment(VC, None))
    env["WINEDEBUG"] = "-all"
    if re.search(r'^// stlport46[ \t]*$', text, re.M):
        import stlport_overlay
        # All materialized overlay files and locks stay in gen; pristine TREE and PATCHES are read-only.
        stlport_overlay.ROOT = PILOT
        overlay = stlport46_overlay()
        if allocation:
            directory=overlay/'bfmealloc_alloconly';flags.append('-I'+wine_path(directory));roots.append(directory)
        flags.extend(['-I' + build.wine_path(overlay / 'base'), '-I' + build.wine_path(stlport_overlay.TREE / 'stlport')]);roots.extend([overlay/'base',stlport_overlay.TREE/'stlport'])
    elif re.search(r'^// stlport[ \t]*$', text, re.M):
        if allocation:
            directory=RUNNER/'reference/shims/bfmealloc_alloconly';flags.append('-I'+wine_path(directory));roots.append(directory)
        flags.append('-I' + build.wine_path(RUNNER / 'vendor/stlport'));roots.append(RUNNER/'vendor/stlport')
    if allocation:flags.extend(compiler_support.allocator_static_flags(flags))
    sdk_flags,sdk_roots=compiler_support.sdk_options(text,VC,RUNNER,wine_path,build)
    return sdk_flags+flags,env,roots+sdk_roots

def compilation_contract(flags,env,base=None):
    value={"flags":(BASE if base is None else base)+["-showIncludes"]+flags+["-Iinclude"],"path_mode":"relative-source-and-project-include-v1","compiler":tool_digest(CL),"environment":{k:env.get(k,"") for k in ("INCLUDE","LIB","WINEPATH","WINEPREFIX","LANG","LC_ALL","WINEDLLOVERRIDES")}}
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()

def compile_tu(job, tu):
    src = job / tu
    on_disk = src.read_text(encoding="utf-8-sig", errors="replace")
    text = effective_source(tu, on_disk)
    try:flags,env,roots=compile_settings(text)
    except ValueError as error:return None,str(error),text
    base=compiler_base(text);contract=compilation_contract(flags,env,base)
    obj = job / "obj" / (tu.replace("/", "_") + ".obj")
    obj.parent.mkdir(parents=True, exist_ok=True)
    for old in (obj,obj.with_suffix(obj.suffix+".compile.json")):
        old.unlink(missing_ok=True)
    cmd = ([] if NATIVE else [WINE]) + [CL] + base + ["-showIncludes"] + flags + ["-Iinclude", "-Fo" + build.wine_path(obj), tu.replace("/","\\")]
    timed_out = False
    with tempfile.NamedTemporaryFile("w+", errors="replace") as log:
        try:
            with _SERIAL.released():
                p = subprocess.run(cmd, cwd=job, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, timeout=420)
            code = p.returncode
        except subprocess.TimeoutExpired:
            code = -9
            timed_out = True
        log.seek(0)
        out = log.read()
    included=[]
    drive_cache={}
    for raw in re.findall(r'Note: including file:\s*(.+)',out):
        raw=raw.strip().replace('\\','/')
        if NATIVE and re.match(r'^[A-Za-z]:/',raw):native=Path(raw)
        elif re.match(r'^[A-Za-z]:/',raw):
            dl=raw[:2].lower()
            base_drive=drive_cache.get(dl)
            if base_drive is None:
                base_drive=(Path(env['WINEPREFIX'])/'dosdevices'/dl).resolve()
                drive_cache[dl]=base_drive
            native=base_drive/raw[3:]
        else:native=job/raw
        resolved=existing_include(native)
        if resolved is not None:included.append(str(resolved))
        else:included.append('!UNRESOLVED! '+raw)
    obj.with_suffix(obj.suffix+'.includes.json').write_text(json.dumps(included))
    if timed_out:
        return None, "__BFME_COMPILE_TIMEOUT__", text
    if code != 0 or not obj.exists():
        lines = [l for l in out.splitlines() if "error" in l.lower() or "warning C4" in l][:25]
        return None, "\n".join(lines) or out[-2000:] or f"cl.exe exited {code} without producing an object", text
    header_hashes={}
    for path in included:
        if not path.startswith('!UNRESOLVED! ') and path not in header_hashes:
            header_hashes[path]=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    receipt={'compiler_contract':contract,'include_capture':'msvc-showIncludes-v1','source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'object_sha256':hashlib.sha256(obj.read_bytes()).hexdigest(),'headers':header_hashes}
    if src.read_text(encoding='utf-8-sig',errors='replace')!=on_disk:return None,'source changed during compilation',text
    obj.with_suffix(obj.suffix+'.compile.json').write_text(json.dumps(receipt))
    return obj, "", text


def caller_bound_targets(obj, bodies, placed, info, occupants=None):
    """{compiled symbol: retail addresses} from the references of bodies whose place is known. PLACED maps a
    compiled body to the rows it can be: one row when step 1 paired it by name, or every row it is byte-identical to;
    OCCUPANTS maps each such row to every body that could take it. A reference to another code symbol of this object
    (REL32/DIR32, not compiler-local, inside the row) counts only when every body that could occupy every candidate row
    makes that same reference at that offset, and the retail operand there, less the compiled addend, is one address in
    all those rows: whatever the final pairing, the symbol called there lives at that address."""
    occupants = occupants or {}
    out = {}
    for s, rvas in placed.items():
        if s not in bodies or not rvas or any(r not in info for r in rvas):
            continue
        data, relocs = bodies[s]
        # a caller whose own references contradict the map where it sits is no witness for its callees.
        # CastleSystem.cpp: CastleBehavior's ctor 0x3983D4 (paired by name; it calls ~vector<void*> where the map has
        # it elsewhere, WRONG) calls set<ObjectID>::clear where retail calls 0x2EE9B7, another instantiation's copy,
        # and b9_4 then barred the clear from 0x39611E, its proven row under a2c0bdcf.
        if any(reference_agreement(obj, bodies[s], r, info[r][0]) < 0 for r in rvas):
            if os.environ.get('GEN5_DEBUG'): print('CALLER-DISTRUSTED', s[:90], [hex(r) for r in rvas], file=sys.stderr)
            continue
        for off, kind, name in relocs:
            if kind not in (6, 20) or name not in bodies or name == s or compiler_local(name):
                continue
            if any((off, kind, name) not in set(bodies[o][1]) for r in rvas for o in occupants.get(r, [s]) if o in bodies):
                continue
            starts = set()
            for rva in rvas:
                if off < 0 or off + 4 > min(info[rva][0], len(data)):
                    starts.add(None); break
                try:
                    operand = int.from_bytes(build.read_target_bytes(rva + off, 4), 'little')
                except Exception:
                    starts.add(None); break
                addend = int.from_bytes(data[off:off + 4], 'little', signed=(kind == 20))
                if kind == 6: starts.add((operand - retail_pe().base - addend) & 0xFFFFFFFF)
                else: starts.add((rva + off + 4 + int.from_bytes(operand.to_bytes(4, 'little'), 'little', signed=True) - addend) & 0xFFFFFFFF)
            if len(starts) == 1 and None not in starts:
                out.setdefault(name, set()).update(starts)
    return out


def lands_elsewhere(body, rva, size, elsewhere):
    """True when one of BODY's references, read at retail RVA, lands where ELSEWHERE says the referenced symbol
    is not (the symbol is placed at another address): this body cannot be the one at RVA (s05: set<int>'s destructor,
    jmp clear, against the thunk 0x2B5FEC that jumps to 0x2B54F9 while clear is placed at 0x72FE6)."""
    data, relocs = body
    for off, kind, name in relocs:
        if name not in elsewhere or kind not in (6, 20) or off < 0 or off + 4 > min(size, len(data)):
            continue
        try:
            operand = int.from_bytes(build.read_target_bytes(rva + off, 4), 'little')
        except Exception:
            continue
        addend = int.from_bytes(data[off:off + 4], 'little', signed=(kind == 20))
        if kind == 6: start = (operand - retail_pe().base - addend) & 0xFFFFFFFF
        else: start = (rva + off + 4 + int.from_bytes(operand.to_bytes(4, 'little'), 'little', signed=True) - addend) & 0xFFFFFFFF
        if start not in elsewhere[name]:
            return True
    return False


def reference_agreement(obj, body, rva, size):
    """How many of a compiled body's references land, in retail at RVA, where the compiled reference says: a mapped
    name at its mapped address, or compiled literal/data bytes equal to retail's (+1 each; -1 for a contradiction).
    Only used to tell byte-identical candidates apart; verification still decides credit."""
    data, relocs = body
    model = coff(obj); score = 0
    for off, kind, name in relocs:
        if kind not in (6, 7, 20) or off < 0 or off + 4 > min(size, len(data)):
            continue
        try:
            operand = int.from_bytes(build.read_target_bytes(rva + off, 4), 'little')
            addend = int.from_bytes(data[off:off+4], 'little', signed=(kind == 20))
            if kind == 6: start = (operand - retail_pe().base - addend) & 0xFFFFFFFF
            elif kind == 7: start = (operand - addend) & 0xFFFFFFFF
            else: start = (rva + off + 4 + int.from_bytes(operand.to_bytes(4, 'little'), 'little', signed=True) - addend) & 0xFFFFFFFF
            known = None if compiler_local(name) else map_index(MAP)['names'].get(name)
            if known:
                score += 1 if start in known else -1
                continue
            defined = [i for i in model.names.get(name, []) if model.symbols[i]['section'] > 0]
            if len(defined) != 1 or model.sections[model.symbols[defined[0]]['section'] - 1]['characteristics'] & 0x20:
                continue                                  # unmapped local code: identity is the verifier's job
            i = defined[0]; n = model.extent(i)
            if n <= 0:
                continue
            score += 1 if model.bytes(model.loc(i), n) == build.read_target_bytes(start, n) else -1
        except Exception:
            continue
    return score


def xcu_initializers(model, tu):
    """{retail initializer rva: compiled symbol} by .CRT$XCU position: the k-th function pointer of the object's
    non-COMDAT .CRT$XCU sections (section order, then offset: the linker keeps one object's slots in that order) against
    the k-th retail slot the map lists for the TU's object (xcu_slots). COMDAT slots are left out (template statics:
    retail kept one slot for all objects). {} unless both lists exist, every slot is one exact DIR32 pointer, and the
    counts agree: a count that differs proves no position."""
    retail = [int(x, 16) for x in (object_for(tu).get('xcu_slots') or '').split(';') if x.strip()]
    ours = []
    for sec, s in enumerate(model.sections, 1):
        if not s['name'].startswith('.CRT$XCU') or s['characteristics'] & 0x1000:
            continue
        rel = sorted(model.relocs((sec, 0), s['raw_size']))
        if s['raw_size'] % 4 or [o for o, _k, _j in rel] != list(range(0, s['raw_size'], 4)) or any(k != 6 for _o, k, _j in rel):
            return {}
        if any(model.bytes((sec, 0), s['raw_size'])):
            return {}
        ours.extend(model.symbols[j]['name'] for _o, _k, j in rel)
    if not ours or len(ours) != len(retail):
        return {}
    base = retail_pe().base
    return {(int.from_bytes(build.read_target_bytes(slot, 4), 'little') - base) & 0xFFFFFFFF: name for name, slot in zip(ours, retail)}


def generated_operands(body, rva, generated):
    """(retail target, compiled symbol) for each reference an exactly paired body at RVA makes to a compiler-generated
    function: retail's operand at the same offset, read as reference_agreement reads it."""
    data, relocs = body; out = []
    for off, kind, name in relocs:
        if name not in generated or kind not in (6, 20) or off < 0 or off + 4 > len(data):
            continue
        operand = int.from_bytes(build.read_target_bytes(rva + off, 4), 'little')
        if kind == 6:
            target = operand - retail_pe().base - int.from_bytes(data[off:off+4], 'little')
        else:
            addend = int.from_bytes(data[off:off+4], 'little', signed=True)
            target = rva + off + 4 + int.from_bytes(operand.to_bytes(4, 'little'), 'little', signed=True) - addend
        out.append((target & 0xFFFFFFFF, name))
    return out


def shortcut_occurrences(code, label):
    """(phrase, key) per SHORTCUTS hit in comment/literal-masked CODE."""
    return [(source_constructs.SHORTCUT, (label, 'shortcut', why, ' '.join(m.group(0).split())))
            for pattern, why in SHORTCUTS for m in pattern.finditer(code)]


def pilot_judge_tu(job, tu, led):
    t0 = time.time()
    obj, err, text = compile_tu(job, tu)
    rvas = active_rvas(tu)
    occurrences = []
    if not pristine_c(text,tu):
        occurrences.extend((source_constructs.CLASS_IN_CPP, (tu, 'class', name)) for name in source_constructs.class_in_cpp(text, tu))
    # Inline assembly only through a named allowlist entry with its evidence comment (asm_policy.py).
    asm_policy.set_job(job)   # the revision's config/asm_allowlist.json entries apply too
    asm_free, asm_problems = asm_policy.strip_allowed(text, tu, tu=tu)
    occurrences.extend(("inline assembly", ('allowance', p)) for p in asm_problems)
    occurrences.extend(shortcut_occurrences(source_constructs.code_only(text), tu))
    # The lexical scan of the unit waits for its headers' macro names (_judge_tu_pinned).
    res = {"tu": tu, "functions": len(rvas), "gates": [], "compile_s": None, "rows": [],
           "_occurrences": occurrences, "_asm_free": asm_free}
    if obj is None:
        if err == "__BFME_COMPILE_TIMEOUT__":
            res["compile_timed_out"] = True
            err = "cl.exe timed out after 420s"
        res["error"] = err
        res["rows"] = [{"rva": hex(r), "status": "COMPILE_ERROR"} for r in rvas]
        res["compile_s"] = round(time.time() - t0, 1)
        return res
    res["compile_s"] = round(time.time() - t0, 1)
    syms = code_symbols(obj)
    bodies = {}
    for s in syms:
        try:
            b, rel = read_body(obj, s)
            bodies[s] = (b, rel)
        except Exception:
            pass
    # Pair annotations with compiled symbols globally, never first-come: 1) exact masked matches,
    # 2) the ledger's own symbol name, 3) best similarity over all remaining (annotation, symbol) pairs.
    info, exact_of = {}, {}
    for rva in rvas:
        size, oldname, _ = led.get(rva, (None, None, None))
        if size is None:
            continue
        size=function_span(MAP,rva)['size']
        info[rva] = (size, oldname, build.read_target_bytes(rva, size))

    # masked() zeroes a byte only by its own position, so a symbol's whole masked body, cut to the compared length,
    # is the same bytes as masking just that prefix; mask_like() depends only on the row's bytes and the symbol's
    # relocation spans. Both are computed once (per symbol, per row and span set) instead of once per pair.
    masked_full, reloc_spans, retail_masked = {}, {}, {}
    def symbol_masks(symbol):
        if symbol not in masked_full:
            body, rel = bodies[symbol]
            masked_full[symbol] = masked(body, rel, len(body))
            reloc_spans[symbol] = tuple(sorted({(off, {1: 2, 2: 2, 10: 2}.get(t, 4)) for off, t, _s in rel if t != 0}))
        return masked_full[symbol], reloc_spans[symbol]
    def masked_pair(rva, symbol):
        size, _, target = info[rva]
        body, rel = bodies[symbol]
        length = len(body)
        if length > size and all(x == 0xcc for x in body[size:]):
            length = size
        full, spans = symbol_masks(symbol)
        key = (rva, spans)
        if key not in retail_masked:
            retail_masked[key] = mask_like(target, full, rel, size)
        return length, full[:length], retail_masked[key]

    # Preserve the full exact-match pass, including relocation checks for
    # bodies that will never be considered for partial matches.
    # Fast length prefilter: exact match requires len(body)==size or trailing 0xCC padding only.
    body_eff = {}
    for s, (body, _rel) in bodies.items():
        body_eff[s] = (len(body), len(body.rstrip(b"\xcc")))
    for rva, (size, _, _) in info.items():
        for s in bodies:
            blen, stripped = body_eff[s]
            if blen < size or (blen > size and stripped > size):
                continue
            length, compiled, retail = masked_pair(rva, s)
            if length == size and compiled == retail:
                exact_of.setdefault(rva, []).append(s)

    def partial_score(rva, s, *, min_ratio=None):
        # Even rejected exact candidates never entered the similarity list.
        if s in exact_of.get(rva, ()):
            return 0.0
        length, compiled, retail = masked_pair(rva, s)
        size = info[rva][0]
        if length > 4 * size + 64 or size > 4 * length + 64:
            return 0.0
        sm = difflib.SequenceMatcher(None, compiled, retail, autojunk=False)
        if min_ratio is not None:
            if sm.real_quick_ratio() < min_ratio or sm.quick_ratio() < min_ratio:
                return 0.0
        return sm.ratio()

    byte_counts = {}
    def counts_of(data):
        if data not in byte_counts:
            byte_counts[data] = collections.Counter(data)
        return byte_counts[data]
    def partial_bound(rva, s, min_ratio):
        # partial_score's filters, returning quick_ratio() (an upper bound of its ratio) where it would compute one.
        # Both bounds use difflib's own arithmetic (_calculate_ratio: 2.0 * matches / total, 1.0 for two empty
        # sequences): real_quick_ratio counts min(len) matches, quick_ratio the bytes the two multisets share.
        if s in exact_of.get(rva, ()):
            return None
        length, compiled, retail = masked_pair(rva, s)
        size = info[rva][0]
        if length > 4 * size + 64 or size > 4 * length + 64:
            return None
        total = len(compiled) + len(retail)
        def ratio_of(matches):
            return 2.0 * matches / total if total else 1.0
        if ratio_of(min(len(compiled), len(retail))) < min_ratio:
            return None
        bound = ratio_of(sum((counts_of(compiled) & counts_of(retail)).values()))
        return None if bound < min_ratio else bound

    used, pair = set(), {}
    # 0) Compiler-generated initializers and terminators (_$E<n>, numbered afresh in every object) pair by position
    #    only, never by name, order or similarity: an initializer by its .CRT$XCU slot against the map object's slot
    #    list (here), a terminator by the atexit operand of a body paired exactly (after step 2). Left unpaired otherwise.
    generated = {s for s in bodies if compiler_local(s)}
    positional = set()
    def pair_by_position(rva, s):
        if rva not in info or rva in pair or s in used or s not in bodies:
            return
        if map_index(MAP)['rows'][rva]['role'] not in ('initializer', 'terminator'):
            return
        if s in exact_of.get(rva, []):
            pair[rva] = ("MATCH", 100.0, s)
        else:
            pair[rva] = ("PARTIAL", round(100 * partial_score(rva, s), 1), s)
        used.add(s); positional.add(rva)
    for rva, s in xcu_initializers(coff(obj), tu).items():
        pair_by_position(rva, s)
    order = sorted(exact_of.items(), key=lambda kv: (map_index(MAP)['rows'][kv[0]]['role']!='owned',len(kv[1])))
    def same_eh_root(rva, syms):
        meta = map_index(MAP)['rows'][rva]
        if meta['role'] not in ('unwind', 'funclet', 'ehhandler'):
            return syms
        parents = set()
        if meta.get('parent'):
            parents.add(int(meta['parent'], 16))
        for tok in str(meta.get('parent_rvas') or '').split(';'):
            tok = tok.strip()
            if tok:
                parents.add(int(tok, 16))
        if not parents:
            return syms
        model = coff(obj)
        def root_of(sym_name):
            try:
                sec = model.symbols[model.index(sym_name)]['section']
            except Exception:
                return None
            return model.root(sec) if sec > 0 else None
        paired_roots = {root_of(pair[p][2]) for p in parents if p in pair} - {None}
        if paired_roots:
            return [n for n in syms if root_of(n) in paired_roots]
        # None of this EH row's parents is paired: drop candidates whose COMDAT root
        # already belongs to a different paired function so unwritten single- or
        # multi-parent EH rows never steal another function's identical funclet/handler.
        rows_ = map_index(MAP)['rows']
        foreign_roots = set()
        for qrva, (_st, _pct, qs) in pair.items():
            if qrva in parents:
                continue
            if rows_.get(qrva, {}).get('role') in ('unwind', 'funclet', 'ehhandler'):
                continue
            qroot = root_of(qs)
            if qroot is not None and bool(model.sections[qroot - 1]['characteristics'] & 0x1000):
                foreign_roots.add(qroot)
        if foreign_roots:
            return [n for n in syms if root_of(n) not in foreign_roots]
        return syms
    # 1) Identity before order: a compiled symbol carrying a row's own map name belongs to that row.
    for rva, syms in order:
        names = {info[rva][1]} | set(map_index(MAP)['rows'][rva].get('accepted_names', ()))
        own = [n for n in same_eh_root(rva, syms) if n in names and n not in used and n not in generated]
        if len(own) == 1:
            used.add(own[0]); pair[rva] = ("MATCH", 100.0, own[0])
    # 2) Byte-identical candidates left over are told apart by where their references land in retail; order only
    #    breaks ties between candidates whose references cannot be told apart.
    #    a symbol a body paired in step 1 calls or addresses, where retail's operand at that site lands at
    #    another address, lives there (one symbol, one address): it is never paired onto this row by bytes (s05: set<int>
    #    clear onto 0x2B54F9 while collectActiveTeams calls 0x72FE6).
    #    A body byte-identical to exactly one row, and that row to it alone, is placed as surely (s05's branch: the
    #    callers' rows still had placeholder names, so step 1 had not paired them).
    #    Placed by bytes: only this file's own functions, never a select-any COMDAT (an inline or template body may live
    #    at an address this file does not annotate, like the emitted clear itself).
    model_ = coff(obj)
    def symbol_root(n_):
        try:
            sec_ = model_.symbols[model_.index(n_)]['section']
        except Exception:
            return None
        return model_.root(sec_) if sec_ > 0 else None
    def own_body(n_):
        root_ = symbol_root(n_)
        return root_ is not None and model_.comdat.get(root_) not in (2, 3, 4, 6)
    rows_index = map_index(MAP)['rows']
    norm_names_index = map_index(MAP)['normalized_names']
    EXTRA_ROLES = ('owned', 'comdat', 'icf_fold', 'thunk', 'import_thunk')
    PLACEHOLDER_ = re.compile(r"[Rr]va[0-9A-Fa-f]{6,8}|Bfme|Gen_t_|_0x[0-9A-Fa-f]{6}")   # emission_policy.PLACEHOLDER
    def role_compatible(rva, n_):
        role_ = rows_index[rva]['role']
        if role_ == 'ehhandler':
            return n_.startswith('__ehhandler$')
        if role_ in ('unwind', 'funclet'):
            return n_.startswith('$L')
        return not n_.startswith('__ehhandler$') and not n_.startswith('$L')
    def known_elsewhere(rva, n_):
        if own_body(n_):
            return False
        known_ = {a for a in norm_names_index.get(ANON.sub('?A0xHASH', n_), ())
                  if rows_index[a]['role'] in EXTRA_ROLES}
        return bool(known_ and rva not in known_)
    placed = {}
    for r_, syms_ in exact_of.items():
        for n_ in syms_:
            if n_ not in generated and own_body(n_): placed.setdefault(n_, []).append(r_)
    occupants = {r_: [n_ for n_ in syms_ if n_ not in generated] for r_, syms_ in exact_of.items()}
    for r_, (st_, _p, s_) in pair.items():
        if st_ == "MATCH": placed[s_] = [r_]; occupants[r_] = [s_]
    elsewhere = caller_bound_targets(obj, bodies, placed, info, occupants)
    step2_live, step2_notes = retained_sections(model_, set(used) | {s for s in bodies if own_body(s) and s not in generated})
    ranked = []
    for position, (rva, syms) in enumerate(order):
        if rva in pair:
            continue
        meta_ = rows_index[rva]
        names_ = {info[rva][1]} | set(meta_.get('accepted_names', ()))
        has_real_name_ = any(n_ and not PLACEHOLDER_.search(n_) for n_ in names_)
        for n in syms:
            if not role_compatible(rva, n):
                continue
            if n in elsewhere and rva not in elsewhere[n]:
                continue
            if lands_elsewhere(bodies[n], rva, info[rva][0], elsewhere):
                continue
            if not own_body(n):
                if known_elsewhere(rva, n) and rva not in elsewhere.get(n, ()) and not (meta_['role'] in ('comdat', 'icf_fold') and folded_identity(n, names_)):
                    continue
                root_ = symbol_root(n)
                live_ = bool(step2_notes) or (root_ is not None and root_ in step2_live)
                if not live_ and rva not in elsewhere.get(n, ()):
                    if meta_['role'] == 'owned' or (has_real_name_ and n not in names_ and not (meta_['role'] in ('comdat', 'icf_fold') and folded_identity(n, names_))):
                        continue
            if n not in used and n not in generated:
                ranked.append((-reference_agreement(obj, bodies[n], rva, info[rva][0]), position, rva, n))
    # Ties between byte-identical $L funclets of one function are broken by their place in the object, the order the
    # linker keeps in retail and the FuncInfo unwind map follows. VC7.1 lists $L symbols highest number first, so the
    # symbol-table order of `syms` pairs them backwards.
    def layout(n_):
        if not n_.startswith('$L'):
            return (0, 0)
        s_ = model_.symbols[model_.index(n_)]
        return (s_['section'], s_['value'])
    # A select-any COMDAT placed by bytes alone onto a row the ledger names for real must carry that name, live or
    # not: every __ehhandler$ stub (mov eax, FuncInfo; jmp __CxxFrameHandler) is byte-identical once masked, so a
    # live template's or inline's handler would otherwise take the handler row of any parent this unit has not
    # written and end MISNAMED, and every row it takes is refused to that row's real handler later (#2193). The test
    # is the final identity() verdict, so only a pairing that would end MISNAMED is skipped: a handler whose parent
    # is the row's parent, a caller-bound target, an ICF fold and a $L funclet pair as before. Non-EH rows sort
    # first, so a handler row is tested against the symbols its parents already paired as. A skipped symbol is
    # left to classify_extras, where its own name decides.
    names_at_ = ledger_names()
    parent_sym_ = {}
    def note_pair(rva_, s_):
        for n_ in names_at_.get(rva_, ()):
            parent_sym_[n_] = s_
    for rva_, (_st, _p, s_) in pair.items():
        note_pair(rva_, s_)
    def misnamed_by_bytes(rva, n_):
        if rva in elsewhere.get(n_, ()):
            return False
        meta_ = rows_index[rva]
        role_ = meta_['role']
        if role_ in ('unwind', 'funclet'):
            return False
        if own_body(n_) and role_ != 'ehhandler':
            return False
        names_ = names_at_.get(rva, frozenset([info[rva][1]]))
        why_ = identity(n_, names_, parent_sym_)
        if why_ and role_ in ('comdat', 'icf_fold') and folded_identity(n_, names_):
            why_ = None
        if why_:
            return True
        if role_ == 'ehhandler' and not own_body(n_) and n_.startswith('__ehhandler$'):
            known_h_ = {a for a in norm_names_index.get(ANON.sub('?A0xHASH', n_), ())
                        if rows_index[a]['role'] == 'ehhandler'}
            if known_h_ and rva not in known_h_:
                return True
            row_parents_ = set()
            if meta_.get('parent'):
                row_parents_.add(int(meta_['parent'], 16))
            for tok_ in str(meta_.get('parent_rvas') or '').split(';'):
                tok_ = tok_.strip()
                if tok_:
                    row_parents_.add(int(tok_, 16))
            if row_parents_:
                p_sym_ = n_[len('__ehhandler$'):]
                known_p_ = {a for a in norm_names_index.get(ANON.sub('?A0xHASH', p_sym_), ())
                            if rows_index[a]['role'] in EXTRA_ROLES}
                if known_p_ and known_p_.isdisjoint(row_parents_):
                    return True
                if all(rows_index.get(p_, {}).get('role') == 'owned' for p_ in row_parents_):
                    return True
        return False
    for _score, _position, rva, n in sorted(ranked, key=lambda x: (rows_index[x[2]]['role'] in ('unwind', 'funclet', 'ehhandler'), x[0], x[1], layout(x[3]))):
        if rva in pair or n in used or n not in same_eh_root(rva, [n]):
            continue
        if misnamed_by_bytes(rva, n):
            continue
        used.add(n); pair[rva] = ("MATCH", 100.0, n); note_pair(rva, n)
    # 0, continued) Terminators: retail's operand where an exactly paired body registers one (an initializer's atexit
    #    argument, a function's local static). Byte-identical bodies have their relocations at the same offsets.
    for rva, (st, _pct, s) in list(pair.items()):
        if st == "MATCH":
            for target, t in generated_operands(bodies[s], rva, generated):
                pair_by_position(target, t)
    for rva, (size, oldname, _) in info.items():
        if rva not in pair and oldname in bodies and oldname not in used and oldname not in generated:
            sc = partial_score(rva, oldname)
            used.add(oldname); pair[rva] = ("PARTIAL", round(100 * sc, 1), oldname)
    live_sections, live_notes = retained_sections(model_, set(used) | {s for s in bodies if own_body(s) and s not in generated})
    def is_live(n_):
        if live_notes:
            return True
        root_ = symbol_root(n_)
        return root_ is not None and root_ in live_sections
    def member_family(n_):
        # (member, class or template base): '?resize@?$hashtable@...' -> ('resize', 'hashtable'); '??0?$list@...' -> ('?0', 'list')
        m_ = re.match(r'\?(\?_[0-9A-Z]|\?[0-9A-Z]|[A-Za-z_]\w*@)(?:\?\$)?([A-Za-z_]\w*)', n_ or '')
        return (m_.group(1).rstrip('@'), m_.group(2)) if m_ else None
    def similarity_candidate(rva, s):
        # Never pair across incompatible structural roles (ehhandler/unwind/funclet vs ordinary code) or contradict
        # a caller-bound retail target. For selectable COMDATs (header inlines, templates, synthesized special members,
        # and their associative EH), refuse symbols already mapped elsewhere in the ledger or unreferenced by this TU's
        # kept/owned code so classify_extras verifies them against their real retail identity or discardability.
        if not role_compatible(rva, s):
            return False
        if s in elsewhere and rva not in elsewhere[s]:
            return False
        if own_body(s):
            return s in same_eh_root(rva, [s])
        if known_elsewhere(rva, s):
            return False
        if not is_live(s):
            return False
        meta_ = rows_index[rva]
        role_ = meta_['role']
        if role_ in ('ehhandler', 'unwind', 'funclet'):
            return s in same_eh_root(rva, [s])
        names_ = {info[rva][1]} | set(meta_.get('accepted_names', ()))
        if s in names_:
            return True
        if role_ in ('initializer', 'terminator'):
            return False
        if not any(n_ and not PLACEHOLDER_.search(n_) for n_ in names_):
            return rva in elsewhere.get(s, ()) or role_ != 'owned'
        fam_ = member_family(s)
        return fam_ is not None and fam_ in {member_family(n_) for n_ in names_}
    # Positional, exact and named pairings are final. Score only remaining
    # pairs with compatible roles. Keep the global greedy order and recheck
    # EH ancestry as each partial pairing can change the available parents.
    # Only pairs similarity_candidate can still accept are scored. For a row outside the EH roles it reads only state
    # fixed before this pass (roles, caller-bound targets, ledger names, liveness), so a pair it refuses now is refused
    # in the greedy loop too; for an EH row only those fixed parts are tested here and the loop still rechecks the
    # parent-dependent same_eh_root. Leaving out pairs the loop always skips keeps every pairing and score.
    def static_candidate(rva, s):
        if rows_index[rva]['role'] not in ('ehhandler', 'unwind', 'funclet'):
            return similarity_candidate(rva, s)
        if not role_compatible(rva, s):
            return False
        if s in elsewhere and rva not in elsewhere[s]:
            return False
        return own_body(s) or (not known_elsewhere(rva, s) and is_live(s))
    available = [s for s in bodies if s not in used and s not in generated]
    if not FAST_SIMILARITY:
        scores = []
        for rva in info:
            if rva not in pair:
                for s in available:
                    if role_compatible(rva, s):
                        score = partial_score(rva, s, min_ratio=0.30)
                        if score >= 0.30:
                            scores.append((score, rva, s))
        for r, rva, s in sorted(scores, reverse=True):
            if rva not in pair and s not in used and s not in generated and similarity_candidate(rva, s):
                used.add(s); pair[rva] = ("PARTIAL", round(100 * r, 1), s)
    else:
        # The same greedy pass in the same order, computing a ratio only for a pair it reaches with both sides free.
        # quick_ratio() bounds ratio() from above (one denominator; matched bytes never exceed the shared multiset),
        # so a heap keyed (bound or exact score, rva, symbol), largest first, yields an exact entry only once every
        # other pair's true key is no larger: the order of sorted(scores, reverse=True). A pair whose row or symbol is
        # taken is skipped there too (pair and used only grow), so its ratio is never needed.
        heap = []
        for rva in info:
            if rva not in pair:
                for s in available:
                    if role_compatible(rva, s) and static_candidate(rva, s):
                        bound = partial_bound(rva, s, 0.30)
                        if bound is not None:
                            heap.append(_Greatest((bound, rva, s), False))
        heapq.heapify(heap)
        while heap:
            entry = heapq.heappop(heap)
            score, rva, s = entry.key
            if rva in pair or s in used or s in generated:
                continue
            if not entry.exact:
                r = partial_score(rva, s, min_ratio=0.30)
                if r >= 0.30:
                    heapq.heappush(heap, _Greatest((r, rva, s), True))
                continue
            if similarity_candidate(rva, s):
                used.add(s); pair[rva] = ("PARTIAL", round(100 * score, 1), s)
    names_at = ledger_names()
    # EH parents: the ledger name of each matched parent -> the symbol it compiled as
    parent_sym = {}
    for rva, (st, _pct, s) in pair.items():
        for n in names_at.get(rva, ()):
            parent_sym[n] = s
    for rva in rvas:
        if rva not in info:
            res["rows"].append({"rva": hex(rva), "status": "UNKNOWN_RVA"}); continue
        size, oldname, _ = info[rva]
        if rva in pair:
            st, pct, s = pair[rva]
            row = {"rva": hex(rva), "status": st, "symbol": s, "size": size}
            if rva in positional:
                row["paired_by"] = "position"
            if st == "MATCH":
                names = names_at.get(rva, frozenset([oldname]))
                role=map_index(MAP)['rows'][rva]['role']
                why = None if s.startswith('$L') and role in ('unwind','funclet') else identity(s, names, parent_sym)
                if why and role in ('comdat','icf_fold') and folded_identity(s,names):why=None
                if why:
                    row.update(status="MISNAMED", why=why)
                elif ANON.sub("", s) not in {ANON.sub("", n) for n in names} and s not in generated:
                    row["renamed_from"] = sorted(names)[0]     # a compiled _$E<n> is no name to rename a row to
            if st == "PARTIAL":
                row.update(pct=pct, old=oldname)
            res["rows"].append(row)
        else:
            res["rows"].append({"rva": hex(rva), "status": "MISSING", "size": size, "old": oldname})
    return res


EMITTED = {'comdat','icf_fold','ehhandler','funclet','unwind','initializer','terminator','thunk','import_thunk'}
def object_for(tu):
    matches=map_index(MAP)['objects'].get(tu,[])
    if len(matches)!=1: raise ValueError('TU must map to exactly one object: '+tu)
    return matches[0]
def object_rows(tu):
    oid=object_for(tu)['object_id']
    return map_index(MAP)['by_object'].get(oid,[])
def active_rvas(tu):
    return [int(r['rva'],16) for r in object_rows(tu) if r['role']=='owned' or r['role'] in EMITTED]
_TRUSTED_ROOTS_CACHE=None
def _trusted_roots():
    global _TRUSTED_ROOTS_CACHE
    key=(str(VC),str(RUNNER),str(PILOT))
    if _TRUSTED_ROOTS_CACHE is not None and _TRUSTED_ROOTS_CACHE[0]==key:
        return _TRUSTED_ROOTS_CACHE[1]
    raw=[VC, RUNNER/'vendor/stlport', RUNNER/'vendor/stlport-4.6', PILOT/'build/stlport46', RUNNER/'reference/shims/bfmealloc_alloconly', RUNNER/'vendor/dxsdk-aug2005/Include']
    resolved=tuple(_canonical_disk_path(r) or r.resolve() for r in raw)
    _TRUSTED_ROOTS_CACHE=(key,resolved)
    return resolved

def included_headers(job,source):
    tu=source.relative_to(job).as_posix()
    deps=job/'obj'/(tu.replace('/','_')+'.obj.includes.json')
    if deps.exists():
        source_real=_canonical_disk_path(source) or source.resolve()
        out=[];seen=set()
        for p in json.loads(deps.read_text()):
            if p.startswith('!UNRESOLVED! ') or p in seen:continue
            seen.add(p)
            path=Path(p)
            if path==source_real:continue
            if path.is_file():
                out.append(path)
        return out
    pending=[source];seen=set();headers=[]
    while pending:
        p=pending.pop();real=p.resolve()
        if real in seen:continue
        seen.add(real)
        if p!=source:headers.append(p)
        for token in re.findall(r'^\s*#\s*include\s*[<"]([^>"]+)[>"]',p.read_text(errors='replace'),re.M):
            candidates=[p.parent/token,job/'include'/token]
            found=next((x for x in candidates if x.is_file()),None)
            if found is not None:pending.append(found)
    return headers
def trusted_external_header(path):
    canon=_canonical_disk_path(path) or path.resolve()
    return any(canon.is_relative_to(root) for root in _trusted_roots())
def header_label(job,path):
    return path.relative_to(job).as_posix() if path.is_relative_to(job) else str(path)
def compiler_receipt_problems(job,tu,obj,*,pinned_data=None):
    path=obj.with_suffix(obj.suffix+'.compile.json')
    if not path.exists():return ['no compiler input/object receipt; recompile this TU']
    receipt=json.loads(path.read_text());problems=[]
    if hashlib.sha256((job/tu).read_bytes()).hexdigest()!=receipt['source_sha256']:problems.append('source changed since compilation')
    on_disk=obj.read_bytes()
    if hashlib.sha256(on_disk).hexdigest()!=receipt['object_sha256']:problems.append('compiled object changed after its receipt')
    elif pinned_data is not None and pinned_data!=on_disk:problems.append('compiled object changed during judgment')
    capture=obj.with_suffix(obj.suffix+'.includes.json')
    if capture.exists():
        raw_inc=json.loads(capture.read_text())
        if isinstance(raw_inc,list) and all(isinstance(p,str) and not p.startswith('!UNRESOLVED! ') for p in raw_inc):
            if set(raw_inc)!=set((receipt.get('headers') or {}).keys()):
                problems.append('compiler include capture differs from receipt headers')
    for name,digest in receipt['headers'].items():
        p=Path(name)
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=digest:problems.append('header changed since compilation: '+name)
    return problems
def judge_tu(job,tu,led):
    with _SERIAL, build.pinned_object_layouts():
        return _judge_tu_pinned(job,tu,led)
def _judge_tu_pinned(job,tu,led):
    if Path(tu).is_absolute() or '..' in Path(tu).parts or not tu.startswith('src/'):
        raise ValueError('invalid TU path')
    source=job/tu
    source_raw=source.read_text(errors='replace')
    # Canonical map lives at the revision being judged; land refuses identity edits.
    rr=object_rows(tu);owned=[int(r['rva'],16) for r in rr if r['role']=='owned']
    annotated=[int(x,16) for x in ANNOT.findall(source_raw)]
    res=pilot_judge_tu(job,tu,led)
    hint=compiler_support.optimization_hint(source_raw,object_for(tu).get('flag_profile',''),BASE)
    if hint:res['optimization_hint']=hint
    occurrences=res.pop('_occurrences');tu_asm_free=res.pop('_asm_free')
    capture=job/'obj'/(tu.replace('/','_')+'.obj.includes.json')
    if capture.exists():occurrences.extend(('generator-owned',('include capture',x)) for x in json.loads(capture.read_text()) if x.startswith('!UNRESOLVED! '))
    side=job/'expected'/(tu[4:]+'.json')
    wanted=[r for r in rr if r['role'] in EMITTED]
    if not side.exists() or json.loads(side.read_text()).get('rows')!=wanted:
        occurrences.append(('generator-owned',('expected sidecar',tu)))
    if annotated!=owned:occurrences.append(('FUNCTION annotations changed',('annotations',tu)))
    # Retain pilot .cpp gates and apply lexical banned/shortcut scans to every shared header too.
    headers=included_headers(job,source)
    job_root=_canonical_disk_path(job) or job.resolve()
    trusted=_trusted_roots()
    header_texts={}
    resolved_headers=[]
    scanned=[]
    for h in headers:
        hc=_canonical_disk_path(h) or h.resolve()
        resolved_headers.append((h,hc))
        if not hc.is_relative_to(job_root):
            if any(hc.is_relative_to(root) for root in trusted):continue
            occurrences.append(('generator-owned',('external header',str(hc))))
        text=hc.read_text(errors='replace')
        header_texts[hc]=text
        label=hc.relative_to(job_root).as_posix() if hc.is_relative_to(job_root) else str(hc)
        asm_free,_asm_problems=asm_policy.strip_allowed(text,label,tu=tu)
        occurrences.extend(("inline assembly", ('allowance', p)) for p in _asm_problems)
        scanned.append((label,text,asm_free))
    # Macro names from the unit and every repository header it includes: a macro defined in one file never renames
    # a pragma or __declspec specifier in another.
    macros=source_constructs.defined_macros(tu_asm_free)
    for _label,text,_free in scanned:macros|=source_constructs.defined_macros(text)
    occurrences.extend(source_constructs.scan(tu_asm_free,tu,macros=macros))
    for label,text,asm_free in scanned:
        occurrences.extend(source_constructs.scan(asm_free,label,macros=macros))
        occurrences.extend(shortcut_occurrences(source_constructs.code_only(text),label))
    meta={int(r['rva'],16):r for r in rr}
    paired={int(r['rva'],16):r['symbol'] for r in res['rows'] if r.get('symbol') and r['status']=='MATCH'}
    obj=job/'obj'/(tu.replace('/','_')+'.obj')
    expected=[];owned_out=[]
    checker=relocation_checker(job,obj,paired,object_for(tu)) if obj.exists() else None
    if checker is not None:checker.source_text=source_raw
    for row in res['rows']:
        rva=int(row['rva'],16);m=meta[rva];row['role']=m['role'];row['credited']=False
        span=function_span(MAP,rva);row['code_size']=span['code_size'];row['comparison_size']=span['size'];row['jump_tables']=[r['rva'] for r in span['inline_tables']]
        if row['status']=='MATCH' and checker:
            parent=int(m['parent'],16) if m.get('parent') else None
            index=checker.obj.index(row['symbol'])
            check=checker.verify(index,rva,parent)
            row['relocation_check']=check
            if check['status']=='MATCH':
                key=select_any_key(checker,index,rva)
                if key and key['object']==key['owner']:
                    res.setdefault('select_any_providers',[]).append(key)
            candidate=folded_identity(row['symbol'],m['accepted_names']) if m['role'] in ('comdat','icf_fold') else None
            if candidate:row['folded_identity_candidate']={**candidate,'rva':'0x%08X'%rva}
            if check['status']=='MATCH':
                folds=[x for x in check.get('proofs',[]) if x.get('kind')=='folded_identity' and int(x['rva'],16)==rva]
                if folds:row['folded_identity']=folds[-1]
            if m['role']!='owned' and check['status']!='MATCH':row.update(status=check['status'],why=check['why'])
            # Equal bytes with a reference proven wrong is not a Function MATCH; it keeps its own status and cause.
            if m['role']=='owned' and check['status']=='WRONG_RELOCATION':row.update(status='WRONG_REFERENCE',why=check['why'])
        (owned_out if m['role']=='owned' else expected).append(row)
    for row in owned_out:
        row['credited']=row['status']=='MATCH'
        if row['credited']:row['proof']='proven' if row.get('relocation_check',{}).get('status')=='MATCH' else 'unproven'
    res['rows']=owned_out;res['expected']=expected;res['functions']=len(owned)
    res['raw_owned_matches']=sum(r['status']=='MATCH' for r in owned_out)
    if obj.exists():
        # Unconditional object policy: every .drectve token and every data select-any COMDAT.
        try:occurrences.extend(object_findings(coff(obj).data,retail_pe().exports))
        except (ValueError,struct.error) as error:occurrences.append(('banned construct',('unreadable object',str(error))))
    if checker_hash()!=IMPORTED_CHECKER:occurrences.append(('generator-owned',('CHECKER_CHANGED: re-run this judge',)))
    res['gates']=source_constructs.gate_strings(occurrences)
    res['gate_details']=[[g,phrase+': '+' '.join(map(str,key))] for g,(phrase,key) in zip(res['gates'],occurrences)]
    blockers=list(res['gates'])
    if obj.exists():blockers.extend(compiler_receipt_problems(job,tu,obj,pinned_data=coff(obj).data))
    blockers.extend(x['rva']+' owned references '+x['relocation_check']['status']+': '+x['relocation_check'].get('why','') for x in owned_out if x.get('relocation_check',{}).get('status','MATCH')!='MATCH')
    blockers.extend('%s owned %s'%(x['rva'],x['status']) for x in owned_out if x['status']!='MATCH')
    blockers.extend('%s emitted %s: %s'%(x['rva'],x['status'],x.get('why','')) for x in expected if x['status']!='MATCH')
    if res.get('error'):blockers.append('compile error: '+res['error'])
    if not owned_out:blockers.append('no owned functions to verify')
    order=[]
    if obj.exists():
        model=coff(obj)
        symbols=model.symbols
        defined_by_name=model._defined_by_name
        for row in owned_out:
            if row.get('symbol'):
                idxs=defined_by_name.get(row['symbol'],())
                positions={(symbols[idx]['section'],symbols[idx]['value']) for idx in idxs}
                if len(positions)==1:order.append((int(row['rva'],16),next(iter(positions))))
                else:blockers.append(row['rva']+' has ambiguous/missing COFF position')
        if [v for _,v in order]!=sorted(v for _,v in order):blockers.append('compiled owned function order differs from retail RVA order')
        paired_symbols={r['symbol'] for r in owned_out+expected if r.get('symbol')}
        if checker is not None:
            # Finalized pairings: equal bytes AND a relocation walk that ended MATCH (not the pre-walk byte pairing).
            checker.proven_paired={int(r['rva'],16):r['symbol'] for r in owned_out+expected
                                   if r.get('symbol') and r['status']=='MATCH' and r.get('relocation_check',{}).get('status')=='MATCH'}
        extras=sorted(set(model.code_symbols())-paired_symbols)
        accepted_extras,rejected_extras=classify_extras(checker,paired_symbols,extras)
        if rejected_extras:blockers.append(extra_blocker(rejected_extras))
    else:
        extras=[];accepted_extras=[];rejected_extras=[];blockers.append('no compiled object for order verification')
    manifest=job/'config/header_manifest.json'
    draft_by_path=draft_index(job,manifest) if headers and manifest.exists() else {}
    draft_dependencies=[]
    for h,hc in resolved_headers:
        d=draft_by_path.get(hc)
        if d:
            draft_dependencies.append(d['path'])
            if d.get('placeholder_virtuals') or d.get('field_conflicts'):
                blockers.append('unresolved draft '+d['path']+': '+'; '.join(d.get('needs',[])))
        else:
            htext=header_texts.get(hc)
            if htext is not None and re.search(r'virtual\s+void\s+vfunc_0x|// - unresolved field conflicts',htext):
                label=hc.relative_to(job_root).as_posix() if hc.is_relative_to(job_root) else str(hc)
                blockers.append('placeholder virtual in '+label)
    res['function_match']=sum(r['credited'] for r in owned_out)
    res['function_match_proven']=sum(r.get('proof')=='proven' for r in owned_out)
    res['function_match_unproven']=sum(r.get('proof')=='unproven' for r in owned_out)
    res['wrong_reference']=sum(r['status']=='WRONG_REFERENCE' for r in owned_out)
    res['owned_order']=[{'rva':hex(a),'section':b[0],'offset':b[1]} for a,b in order]
    res['unexpected_symbols']=[x['symbol'] for x in rejected_extras]
    res['accepted_extras']=accepted_extras
    res['extra_duplicate']=[x for x in accepted_extras if x['classification']=='extra_duplicate']
    res['extra_unreferenced']=[x for x in accepted_extras if x['classification']=='extra_unreferenced']
    res['rejected_extras']=rejected_extras
    res['all_extra_symbols']=extras
    folds=[proof for row in owned_out+expected for proof in row.get('relocation_check',{}).get('proofs',[]) if row.get('relocation_check',{}).get('status')=='MATCH' and proof.get('kind')=='folded_identity']
    folds += [proof for extra in accepted_extras for proof in extra.get('relocation_check',{}).get('proofs',[]) if proof.get('kind')=='folded_identity']
    res['folded_identity']=list({(x['rva'],x['compiled_name'],x['retail_name']):x for x in folds}.values())
    res['extent_evidence']=extent_evidence(tu)
    res['draft_dependencies']=draft_dependencies
    res['verification_blockers']=sorted(set(blockers))
    res['object_verified']=not blockers
    res['source_completeness']={'status':'unproven','reason':'Assigned owned/emitted rows were checked; the map extent and possible unassigned contributions do not prove a complete retail source file.','assigned_owned':len(owned),'matched_owned':res['function_match'],'object_verified':res['object_verified']}
    return res

_EXTENT_MAP=None
_EXTENT_INDEX={}
def extent_evidence(tu):
    global _EXTENT_MAP,_EXTENT_INDEX
    if _EXTENT_MAP is not MAP:
        text=sorted((r for r in MAP['rows'] if r.get('section')=='.text'),key=lambda r:int(r['rva'],16))
        spans={}
        for i,row in enumerate(text):
            oid=row.get('object');spans.setdefault(oid,[i,i])[1]=i
        index={}
        for obj in MAP['objects']:
            span=spans.get(obj['object_id'])
            left=bool(span and span[0]>0 and text[span[0]-1].get('object')=='unknown')
            right=bool(span and span[1]+1<len(text) and text[span[1]+1].get('object')=='unknown')
            index[obj.get('tu')]={'unknown_left':left,'unknown_right':right,'boundary_eligible':not (left and right),
                'reason':'unknown-row neighbours on both sides; assigned-row proof only' if left and right else 'no two-sided unknown-row island'}
        _EXTENT_INDEX=index
        _EXTENT_MAP=MAP
    return _EXTENT_INDEX[tu]


def disasm(blob, base):
    with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as f:
        f.write(blob); name = f.name
    try:
        out = subprocess.run(["objdump", "-D", "-b", "binary", "-mi386", "-Mintel", f"--adjust-vma={base}", name], capture_output=True, text=True).stdout
    finally:
        os.unlink(name)
    lines = []
    for l in out.splitlines():
        m = re.match(r"\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )+)\s*(.*)", l)
        if m:
            lines.append(f"{int(m.group(1),16)-base:5x}: {m.group(3)}")
    return lines


def show_diff(job, res_all, rva_text, led):
    rva = int(rva_text, 16)
    for res in res_all:
        for row in res["rows"]:
            if int(row["rva"], 16) == rva and row.get("symbol"):
                obj = job / "obj" / (res["tu"].replace("/", "_") + ".obj")
                b, rel = read_body(obj, row["symbol"])
                size = led[rva][0]
                body = b[:size] if len(b)>size and all(x==0xcc for x in b[size:]) else b
                ours = disasm(masked(body, rel, len(body)), 0)
                theirs = disasm(build.read_target_bytes(rva, size), 0)
                print(f"--- retail {hex(rva)} ({size} bytes)   +++ compiled {row['symbol']} ({len(body)} bytes); relocations zeroed in compiled")
                for l in difflib.unified_diff(theirs, ours, "retail", "compiled", lineterm="", n=2):
                    print(l)
                return
    print(f"{rva_text}: no compiled symbol paired with this function")


class _ThreadSerial:
    """Threaded workers (native Windows) share one process: everything a judgment does runs under one lock except
    the cl.exe child process itself (compile_tu releases it), so module state (asm_policy's job, the demangler pipe,
    MAP caches) is never touched by two judgments at once. Disabled, it is a no-op (fork workers on POSIX)."""
    def __init__(self):
        self.lock=None;self.local=threading.local()
    def __enter__(self):
        lock=self.lock
        if lock is not None:lock.acquire()
        self.local.held=lock
        return self
    def __exit__(self,*exc):
        lock=getattr(self.local,'held',None);self.local.held=None
        if lock is not None:lock.release()
        return False
    @contextlib.contextmanager
    def released(self):
        lock=getattr(self.local,'held',None)
        if lock is None:
            yield;return
        lock.release()
        try:yield
        finally:lock.acquire()
_SERIAL=_ThreadSerial()

@contextlib.contextmanager
def worker_pool(workers):
    """fork() workers on POSIX (copy-on-write ledger); threads on Windows, which has no fork, serialized by _SERIAL."""
    if not NATIVE:
        import multiprocessing
        with concurrent.futures.ProcessPoolExecutor(max_workers=workers,mp_context=multiprocessing.get_context('fork')) as pool:
            yield pool
        return
    _SERIAL.lock=threading.Lock()
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            yield pool
    finally:
        _SERIAL.lock=None

def judge_workers(task_count):
    try:count=int(os.environ.get('JUDGE_WORKERS','12'))
    except ValueError:raise ValueError('JUDGE_WORKERS must be a positive integer')
    if count<1:raise ValueError('JUDGE_WORKERS must be a positive integer')
    return min(count,max(1,task_count))

def cache_enabled(no_cache=False):
    return not no_cache and os.environ.get('JUDGE_CACHE','1').lower() not in ('0','off','false','no')

def cache_context(source,settings=None,walk=namespace):
    # WALK: namespace (every walk from scratch: the default and the end-of-run recheck) or, for the lookups of one run,
    # result_cache.remembered_namespace (one walk per root shared by the run's settings groups).
    flags,env,roots=compile_settings(source) if settings is None else settings
    tools=[Path(CL),VC/'Vc7/bin/c1.dll',VC/'Vc7/bin/c1xx.dll',VC/'Vc7/bin/c2.dll',VC/'Common7/IDE/mspdb71.dll',VC/'Common7/IDE/msvcr71.dll']+([] if NATIVE else [Path(WINE)])+[Path(DEMANGLER)]
    if len(VC.parents) > 1:
        rt_dir = VC.parents[1]
        tools.extend([rt_dir/'msvcr71.dll', rt_dir/'msvcp71.dll'])
    return {'checker':IMPORTED_CHECKER,'retail':tool_digest(RETAIL),
            'demangler':tool_digest(DEMANGLER) if Path(DEMANGLER).is_file() else '',
            'compiler':{str(p):tool_digest(p) for p in tools if p.is_file()},'base_flags':compiler_base(source),
            'source_flags':flags,
            'compile_paths':'relative-source-and-project-include-v1','compiler_contract':compilation_contract(flags,env,compiler_base(source)),
            'environment':{k:env.get(k,'') for k in ('INCLUDE','LIB','WINEPATH','WINEPREFIX','LANG','LC_ALL','WINEDLLOVERRIDES')},
            'external_roots':[str(p) for p in roots],'external_namespace':walk(roots)}

_WORK_JOB=None
_WORK_LED=None
_WORK_VIEW=None
_WORK_REQUESTS={}
_WORK_USE_CACHE=False
_WORK_IDENTITY={}
_WORK_DEFER_STORE=False

def keep_volatile_object(job, tu, result):
    """A result with no cache entry keeps its compiled object at PILOT/volatile_objects/<sha256>.obj (written once,
    atomically) and names it in result['volatile_object']: land.py's data rule reads compiled objects, and only cached
    results had one. Nothing else reads it; verdicts do not depend on it."""
    if result.get('cache_key'):
        return
    obj = Path(job) / 'obj' / (tu.replace('/', '_') + '.obj')
    try:
        data = obj.read_bytes()
    except OSError:
        return
    sha = hashlib.sha256(data).hexdigest(); store = PILOT / 'volatile_objects'; target = store / (sha + '.obj')
    try:
        if not target.exists():
            store.mkdir(parents=True, exist_ok=True)
            tmp = store / ('.%s.%d.part' % (sha, os.getpid())); tmp.write_bytes(data); os.replace(tmp, target)
        result['volatile_object'] = sha
    except OSError:
        pass


def judge_file(tu):
    with Permit() as permit:
        result=_judge_file(tu)
    result['host_permit_wait_s']=permit.wait_s
    return result

def _judge_file(tu):
    start=time.perf_counter();result=judge_tu(_WORK_JOB,tu,_WORK_LED)
    result['identity']=_WORK_IDENTITY
    result['cache_hit']=False
    if _WORK_USE_CACHE and not _WORK_DEFER_STORE:
        if checker_hash()!=IMPORTED_CHECKER:raise RuntimeError('CHECKER_CHANGED: re-run judge')
        cache=ResultCache(PILOT/'result_cache')
        try:key,why=cache.store(_WORK_VIEW,_WORK_REQUESTS[tu],_WORK_JOB,tu,result)
        except (OSError,ValueError) as error:key,why=None,'cache storage bypassed: '+str(error)
        result.update(cache_key=key,cache_reason=why)
        keep_volatile_object(_WORK_JOB,tu,result)
    result['check_s']=round(time.perf_counter()-start,4)
    return result

class _NoPermit:
    wait_s=0
    def __enter__(self):return self
    def __exit__(self,*exc):return False

def setup_permit(needed):
    # Limit cold snapshot/metadata setup too. Release before fork: children take their own work permits.
    return Permit() if needed else _NoPermit()

_WORK_PAIRED_JOBS = {}

def judge_paired_item(item):
    side, tu = item
    with Permit() as permit:
        start = time.perf_counter()
        result = judge_tu(_WORK_PAIRED_JOBS[side], tu, _WORK_LED)
        result['identity'] = _WORK_IDENTITY
        result['cache_hit'] = False
        result['check_s'] = round(time.perf_counter() - start, 4)
    result['host_permit_wait_s'] = permit.wait_s
    return side, result

def prepare_job(sha,job,needs_ledger,*,tus=None,tree=None,verified_blobs=None,shared_ledger=None):
    raw_config = None
    with setup_permit(needs_ledger) as permit:
        export(sha,job,tus=tus,tree=tree)
        if needs_ledger:
            if shared_ledger is not None:
                raw_config = check_configuration(job,verified_blobs=verified_blobs)
                sym_path = job/'config/symbols.json'
                if sym_path.exists():
                    doc, _ = _config_read(sym_path, payload=raw_config.get('config/symbols.json'))
                    _JOB_SYMBOLS[str(sym_path)] = doc
                    symbol_index(doc)
                loaded = shared_ledger
            else:
                raw_config = check_configuration(job,verified_blobs=verified_blobs)
                global MAP, MAP_NAME_INDEX
                MAP, _ = _config_read(job/'config/map.json', payload=raw_config.get('config/map.json'))
                for name in ('symbols.json','header_manifest.json'):
                    p = job/'config'/name
                    if p.exists():
                        doc, _ = _config_read(p, payload=raw_config.get('config/'+name))
                        if name == 'symbols.json':
                            _JOB_SYMBOLS[str(p)] = doc
                            symbol_index(doc)
                MAP_NAME_INDEX = map_index(MAP)['names']
                loaded = {int(r['rva'],16):(r['size'],r['name'],'') for r in MAP['rows']}
        else:
            loaded = None
    return loaded, permit.wait_s, raw_config

def run_stats(results,misses,prepare_wait,lookup_s):
    return {'cache_hits':sum(bool(r.get('cache_hit')) for r in results),'cache_misses':len(misses),'prepare_permit_wait_s':prepare_wait,'host_slots':host_slots(),'host_permit_wait_s':round(sum(r.get('host_permit_wait_s',0) for r in results if not r.get('cache_hit')),4),'cache_lookup_s':round(lookup_s,4),'workers':judge_workers(len(misses)) if misses else 0}

def log_run(summary,results):
    import portable_lock
    LOG.parent.mkdir(exist_ok=True)
    line=json.dumps({'t':time.time(),**summary,'per_tu':[{'tu':r['tu'],'functions':r['functions'],'compile_s':r['compile_s'],'cache_hit':r['cache_hit']} for r in results]})+'\n'
    with LOG.open('a') as log:
        portable_lock.lock(log,exclusive=True)
        log.write(line)
        log.flush()


def export_objects(destination,job,results):
    """Copy the object and repo-relative header listing behind each result."""
    destination.mkdir(parents=True,exist_ok=True)
    job_root=Path(job).resolve() if job is not None else None
    for result in results:
        name=result['tu'].replace('/','_')+'.obj';target=destination/name
        inc_target=target.with_suffix('.obj.includes.json')
        target.unlink(missing_ok=True)
        inc_target.unlink(missing_ok=True)
        if result.get('cache_hit'):source=Path(result['cache_artifact'])/'object.obj'
        elif job is not None:source=job/'obj'/name
        else:source=None
        if not result.get('error') and source is not None and source.is_file():
            shutil.copyfile(source,target)
            repo_headers=None
            if result.get('cache_hit'):
                entry_path=Path(result['cache_artifact'])/'result.json'
                if entry_path.is_file():
                    try:
                        entry=json.loads(entry_path.read_text(encoding='utf-8'))
                        repo_headers=[d['path'] for d in entry.get('compiler_headers',()) if isinstance(d,dict) and d.get('kind')=='repo' and isinstance(d.get('path'),str)]
                    except (OSError,ValueError):repo_headers=None
            elif job_root is not None:
                inc_src=source.with_suffix('.obj.includes.json')
                if inc_src.is_file():
                    try:
                        raw_list=json.loads(inc_src.read_text(encoding='utf-8'))
                        repo_headers=[]
                        for raw in raw_list if isinstance(raw_list,list) else ():
                            try:repo_headers.append(Path(raw).resolve().relative_to(job_root).as_posix())
                            except (OSError,ValueError):pass
                    except (OSError,ValueError):repo_headers=None
            if repo_headers is not None:
                inc_target.write_text(json.dumps(sorted(set(repo_headers))),encoding='utf-8')


def _lookup_revision(view, tus, use_cache, cache, contexts, context_sources):
    found={};requests={};tu_groups={};misses=[];reasons={}
    view.prefetch(tus)
    for tu in tus:
        raw_text=view.read(tu).decode('utf-8-sig',errors='replace').replace('\r\n','\n').replace('\r','\n')
        source=effective_source(tu,raw_text)
        group=None
        try:
            if use_cache:
                settings=compile_settings(source);flags,environment,roots=settings
                group=json.dumps([compiler_base(source),flags,{k:environment.get(k,'') for k in ('INCLUDE','LIB','WINEPATH','WINEPREFIX','LANG','LC_ALL','WINEDLLOVERRIDES')},list(map(str,roots))],sort_keys=True)
                if group not in contexts:contexts[group]=cache_context(source,settings,walk=remembered_namespace);context_sources[group]=source
                request=view.request(tu,contexts[group])
            else:request=None
        except (OSError,ValueError):request=None
        requests[tu]=request;tu_groups[tu]=group
        hit,why=cache.lookup(view,request) if use_cache else (None,'result cache bypassed')
        if hit is not None and 'identity' in hit:found[tu]=hit
        else:misses.append(tu);reasons[tu]=why
    return found,requests,tu_groups,misses,reasons


def _verify_post_compile_contexts(contexts, context_sources, needed_groups):
    """Recompute complete cache contexts after compilation and return {group: ok}."""
    forget_namespaces()
    ns_ok={}
    for group in needed_groups:
        if group is None or group not in contexts:
            continue
        ns_ok[group]=(cache_context(context_sources[group],walk=remembered_namespace)==contexts[group])
    return ns_ok


def _store_revision_misses(cache, view, job, misses, found, requests, tu_groups, ns_ok, control_deps):
    for tu in misses:
        result=found[tu]
        req=requests[tu]
        grp=tu_groups.get(tu)
        if grp is not None and not ns_ok.get(grp, False):
            result.update(cache_key=None,cache_reason='compiler/include/retail environment changed during compilation')
            keep_volatile_object(job,tu,result)
            continue
        ext_ok=True
        if req is not None:
            ext_roots=req['context'].get('external_roots',[])
            ext_ok=(not ext_roots) or (remembered_namespace(ext_roots)==req['context'].get('external_namespace'))
        if not ext_ok:
            result.update(cache_key=None,cache_reason='external include namespace changed during compilation')
            keep_volatile_object(job,tu,result)
            continue
        try:key,why=cache.store(view,req,job,tu,result,control_deps=control_deps,verify_namespace=False)
        except (OSError,ValueError) as error:key,why=None,'cache storage bypassed: '+str(error)
        result.update(cache_key=key,cache_reason=why)
        keep_volatile_object(job,tu,result)


def _finalize_revision_doc(rev, view, tus, found, misses, prepare_wait, lookup_s, start, job, keep_job, obj_dir, identity_fallback):
    resolve_batch_extras(found)
    results=[found[tu] for tu in tus]
    if obj_dir is not None:export_objects(obj_dir,job,results)
    if checker_hash()!=IMPORTED_CHECKER:raise RuntimeError('CHECKER_CHANGED: re-run judge')
    identity=results[0]['identity'] if results else identity_fallback
    total={'MATCH':0,'MISNAMED':0,'PARTIAL':0,'MISSING':0,'COMPILE_ERROR':0,'UNKNOWN_RVA':0}
    for result in results:
        for row in result['rows']:
            if row.get('credited',False):total['MATCH']+=1
            elif row['status']!='MATCH':total[row['status']]=total.get(row['status'],0)+1
    summary={'rev':rev,'sha':view.sha,'tus':len(tus),'wall_s':round(time.perf_counter()-start,3),**total,
             'FUNCTION_MATCH':sum(r['function_match'] for r in results),'FUNCTION_MATCH_PROVEN':sum(r.get('function_match_proven',0) for r in results),'FUNCTION_MATCH_UNPROVEN':sum(r.get('function_match_unproven',0) for r in results),'WRONG_REFERENCE':sum(r.get('wrong_reference',0) for r in results),'OBJECT_VERIFIED':sum(r['object_verified'] for r in results),
             'gate_failures':sum(bool(r['gates']) for r in results),'expected_failures':sum(x['status']!='MATCH' for r in results for x in r['expected']),
             'user':os.environ.get('PILOT_AGENT',''),'job_dir':str(job) if keep_job else None,**identity,
             'checker_sha256':IMPORTED_FULL,'verdict_sha256':IMPORTED_CHECKER,**run_stats(results,misses,prepare_wait,lookup_s)}
    log_run(summary,results)
    return {'summary':summary,'results':results}


def _run_single_revision(rev,tus,*,argv=(),diff=None,keep_job=False,no_cache=False,cache_only=False,obj_dir=None,shared_ledger=None,verified_main_blobs=None):
    global _WORK_JOB,_WORK_LED,_WORK_VIEW,_WORK_REQUESTS,_WORK_USE_CACHE,_WORK_IDENTITY,_WORK_DEFER_STORE
    start=time.perf_counter();view=GitInputs(BARE,rev)
    if verified_main_blobs is None:
        verified_main_blobs=view.canonical_ref('main')
    else:
        for name in ('config/map.json','config/header_manifest.json','config/symbols.json'):
            if view.tree.get(name)!=verified_main_blobs.get(name):
                raise ValueError('candidate '+name+' differs from generated main; rebase/regenerate before judging')
    # Enforce source projection casefold invariant identically on warm cache hits and cold compiles.
    check_casefold_collisions(view.tree)
    if not tus:tus=sorted(p for p in view.tree if p.startswith('src/') and Path(p).suffix.lower() in ('.cpp','.c'))
    use_cache=cache_enabled(no_cache) and diff is None
    cache=ResultCache(PILOT/'result_cache')
    lookup_start=time.perf_counter();contexts={};context_sources={}
    found,requests,tu_groups,misses,reasons=_lookup_revision(view,tus,use_cache,cache,contexts,context_sources)
    # Only re-walk external namespaces and re-validate hits when at least one cache hit was found.
    if found:
        forget_namespaces()
        for group,context in contexts.items():
            if cache_context(context_sources[group],walk=remembered_namespace)!=context:raise RuntimeError('CHECKER_CHANGED: compiler/include environment changed; retry judge')
        for tu in list(found):
            hit,why=cache.lookup(view,requests[tu])
            if hit is None:found.pop(tu);misses.append(tu);reasons[tu]=why
            else:found[tu]=hit
    lookup_s=time.perf_counter()-lookup_start
    if cache_only:
        if checker_hash()!=IMPORTED_CHECKER:raise RuntimeError('CHECKER_CHANGED: re-run judge')
        resolve_batch_extras(found)
        return {'summary':{'rev':rev,'sha':view.sha,'tus':len(tus),'cache_hits':len(found),'wall_s':round(time.perf_counter()-start,4)},'results':[found[t] for t in tus if t in found],'cache_misses':misses}, None, None, 0
    if argv:
        remote_rc=remote_judge(argv,misses,cache_only,keep_job or obj_dir is not None,diff)
        if remote_rc is not None:return None, None, None, remote_rc
    job=None;led=shared_ledger;prepare_wait=0
    try:
        if misses or keep_job or diff:
            job=PILOT/'jobs'/uuid.uuid4().hex[:10];job.mkdir(parents=True)
            led,prepare_wait,raw_cfg=prepare_job(view.sha,job,bool(misses or diff),tus=tus,tree=view.tree,verified_blobs=verified_main_blobs,shared_ledger=shared_ledger)
            if misses or diff:
                # Pre-warm immutable caches in parent before fork so workers share them copy-on-write.
                retail_pe()
                build.exe_image()
                try:extent_evidence(misses[0])
                except (KeyError,TypeError,ValueError):pass
                manifest=job/'config/header_manifest.json'
                if manifest.is_file():draft_index(job,manifest,payload=(raw_cfg or {}).get('config/header_manifest.json'))
                control_deps=precompute_control_deps(view,job,preverified_raw=raw_cfg) if use_cache else None
                sym_sha=(control_deps['config/symbols.json']['sha256'] if control_deps and 'config/symbols.json' in control_deps else digest_file(job/'config/symbols.json'))
                _WORK_IDENTITY={'map_snapshot':MAP['snapshot'],'symbols_sha256':sym_sha,'checker_sha256':IMPORTED_FULL,'verdict_sha256':IMPORTED_CHECKER}
                _WORK_JOB=job;_WORK_LED=led;_WORK_VIEW=view;_WORK_REQUESTS=requests;_WORK_USE_CACHE=use_cache;_WORK_DEFER_STORE=use_cache
                workers=judge_workers(len(misses))
                if len(misses)>1:
                    with worker_pool(workers) as pool:
                        for result in pool.map(judge_file,misses):found[result['tu']]=result
                elif misses:
                    result=judge_file(misses[0]);found[result['tu']]=result
                _WORK_DEFER_STORE=False
                if use_cache and misses:
                    if checker_hash()!=IMPORTED_CHECKER:raise RuntimeError('CHECKER_CHANGED: re-run judge')
                    needed_groups={tu_groups[tu] for tu in misses if tu_groups.get(tu) is not None}
                    ns_ok=_verify_post_compile_contexts(contexts,context_sources,needed_groups)
                    if any(not ok for ok in ns_ok.values()):
                        raise RuntimeError('CHECKER_CHANGED: compiler/include/retail environment changed during compilation')
                    _store_revision_misses(cache,view,job,misses,found,requests,tu_groups,ns_ok,control_deps)
            if keep_job:
                for tu in tus:
                    if found[tu].get('cache_hit'):cache.materialize(found[tu],job,tu)
        if diff:
            resolve_batch_extras(found)
            results=[found[tu] for tu in tus]
            if obj_dir is not None:export_objects(obj_dir,job,results)
            if checker_hash()!=IMPORTED_CHECKER:raise RuntimeError('CHECKER_CHANGED: re-run judge')
            show_diff(job,results,diff,led);return None, led, verified_main_blobs, 0
        doc=_finalize_revision_doc(rev,view,tus,found,misses,prepare_wait,lookup_s,start,job,keep_job,obj_dir,_WORK_IDENTITY)
        return doc, led, verified_main_blobs, 0
    finally:
        if job is not None:
            _JOB_SYMBOLS.pop(str(job/'config/symbols.json'),None)
            _JOB_DRAFTS.pop((str(job),str(job/'config/header_manifest.json')),None)
            if not keep_job:shutil.rmtree(job,ignore_errors=True)


def _run_paired_revisions(base_rev,head_rev,tus,*,keep_job=False,no_cache=False,base_obj_dir=None,head_obj_dir=None):
    """Judge base and head in one process with a shared worker pool, single ledger/PE load, and verified cache publication."""
    global _WORK_LED,_WORK_IDENTITY,_WORK_PAIRED_JOBS
    t_start=time.perf_counter()
    view_b=GitInputs(BARE,base_rev);view_h=GitInputs(BARE,head_rev)
    main_blobs=view_b.canonical_ref('main')
    for name in ('config/map.json','config/header_manifest.json','config/symbols.json'):
        if view_h.tree.get(name)!=main_blobs.get(name):
            raise ValueError('candidate '+name+' differs from generated main; rebase/regenerate before judging')
    check_casefold_collisions(view_b.tree)
    check_casefold_collisions(view_h.tree)
    use_cache=cache_enabled(no_cache)
    cache=ResultCache(PILOT/'result_cache')
    lookup_start=time.perf_counter();contexts={};context_sources={}
    found_b,req_b,grp_b,miss_b,_=_lookup_revision(view_b,tus,use_cache,cache,contexts,context_sources)
    found_h,req_h,grp_h,miss_h,_=_lookup_revision(view_h,tus,use_cache,cache,contexts,context_sources)
    if found_b or found_h:
        forget_namespaces()
        for group,context in contexts.items():
            if cache_context(context_sources[group],walk=remembered_namespace)!=context:
                raise RuntimeError('CHECKER_CHANGED: compiler/include environment changed; retry judge')
        for view,found,reqs,misses in ((view_b,found_b,req_b,miss_b),(view_h,found_h,req_h,miss_h)):
            for tu in list(found):
                hit,_=cache.lookup(view,reqs[tu])
                if hit is None:found.pop(tu);misses.append(tu)
                else:found[tu]=hit
    lookup_s=time.perf_counter()-lookup_start
    job_b=job_h=None;led=None;prep_b=prep_h=0;raw_b=raw_h=None;held_run=None
    try:
        if miss_b or miss_h:
            import host_permits
            held_run=host_permits.local_run()
        if miss_b or keep_job:
            job_b=PILOT/'jobs'/uuid.uuid4().hex[:10];job_b.mkdir(parents=True)
            led_b,prep_b,raw_b=prepare_job(view_b.sha,job_b,bool(miss_b),tus=tus,tree=view_b.tree,verified_blobs=main_blobs,shared_ledger=led)
            if led_b is not None:led=led_b
        if miss_h or keep_job:
            job_h=PILOT/'jobs'/uuid.uuid4().hex[:10];job_h.mkdir(parents=True)
            led_h,prep_h,raw_h=prepare_job(view_h.sha,job_h,bool(miss_h),tus=tus,tree=view_h.tree,verified_blobs=main_blobs,shared_ledger=led)
            if led_h is not None:led=led_h
        tasks=[('base',tu) for tu in miss_b]+[('head',tu) for tu in miss_h]
        if tasks:
            retail_pe()
            build.exe_image()
            try:extent_evidence(tasks[0][1])
            except (KeyError,TypeError,ValueError):pass
            for job_x,raw_x in ((job_b,raw_b),(job_h,raw_h)):
                if job_x is not None:
                    mf=job_x/'config/header_manifest.json'
                    if mf.is_file():draft_index(job_x,mf,payload=(raw_x or {}).get('config/header_manifest.json'))
            ctrl_b=precompute_control_deps(view_b,job_b,preverified_raw=raw_b) if (use_cache and job_b is not None and miss_b) else None
            ctrl_h=precompute_control_deps(view_h,job_h,preverified_raw=raw_h) if (use_cache and job_h is not None and miss_h) else None
            ref_job=job_b if job_b is not None else job_h
            ref_ctrl=ctrl_b if ctrl_b is not None else ctrl_h
            sym_sha=(ref_ctrl['config/symbols.json']['sha256'] if ref_ctrl and 'config/symbols.json' in ref_ctrl else digest_file(ref_job/'config/symbols.json'))
            _WORK_IDENTITY={'map_snapshot':MAP['snapshot'],'symbols_sha256':sym_sha,'checker_sha256':IMPORTED_FULL,'verdict_sha256':IMPORTED_CHECKER}
            _WORK_LED=led;_WORK_PAIRED_JOBS={'base':job_b,'head':job_h}
            workers=judge_workers(len(tasks))
            if len(tasks)>1:
                with worker_pool(workers) as pool:
                    for side,result in pool.map(judge_paired_item,tasks):
                        (found_b if side=='base' else found_h)[result['tu']]=result
            else:
                side,result=judge_paired_item(tasks[0])
                (found_b if side=='base' else found_h)[result['tu']]=result
            if use_cache:
                if checker_hash()!=IMPORTED_CHECKER:raise RuntimeError('CHECKER_CHANGED: re-run judge')
                needed_groups={grp_b[tu] for tu in miss_b if grp_b.get(tu) is not None}|{grp_h[tu] for tu in miss_h if grp_h.get(tu) is not None}
                ns_ok=_verify_post_compile_contexts(contexts,context_sources,needed_groups)
                if any(not ok for ok in ns_ok.values()):
                    raise RuntimeError('CHECKER_CHANGED: compiler/include/retail environment changed during compilation')
                if miss_b:_store_revision_misses(cache,view_b,job_b,miss_b,found_b,req_b,grp_b,ns_ok,ctrl_b)
                if miss_h:_store_revision_misses(cache,view_h,job_h,miss_h,found_h,req_h,grp_h,ns_ok,ctrl_h)
        if keep_job:
            for found_x,job_x in ((found_b,job_b),(found_h,job_h)):
                if job_x is not None:
                    for tu in tus:
                        if found_x[tu].get('cache_hit'):cache.materialize(found_x[tu],job_x,tu)
        base_doc=_finalize_revision_doc(base_rev,view_b,tus,found_b,miss_b,prep_b,lookup_s,t_start,job_b,keep_job,base_obj_dir,_WORK_IDENTITY)
        head_doc=_finalize_revision_doc(head_rev,view_h,tus,found_h,miss_h,prep_h,lookup_s,t_start,job_h,keep_job,head_obj_dir,_WORK_IDENTITY)
        return base_doc,head_doc
    finally:
        _WORK_PAIRED_JOBS={}
        for job_x in (job_b,job_h):
            if job_x is not None:
                _JOB_SYMBOLS.pop(str(job_x/'config/symbols.json'),None)
                _JOB_DRAFTS.pop((str(job_x),str(job_x/'config/header_manifest.json')),None)
                if not keep_job:shutil.rmtree(job_x,ignore_errors=True)
        if held_run is not None:
            held_run.__exit__(None,None,None)


def main(argv):
    diff=None;as_json=False;args=[];tu_file_tus=[];keep_job=False;no_cache=False;cache_only=False;all_files=False;obj_dir=None
    paired=None;base_obj_dir=None;head_obj_dir=None
    i=0
    while i<len(argv):
        if argv[i]=='--diff':diff=argv[i+1];i+=2;continue
        if argv[i]=='--obj-dir':obj_dir=Path(argv[i+1]);i+=2;continue
        if argv[i]=='--paired':paired=(argv[i+1],argv[i+2]);i+=3;continue
        if argv[i]=='--base-obj-dir':base_obj_dir=Path(argv[i+1]);i+=2;continue
        if argv[i]=='--head-obj-dir':head_obj_dir=Path(argv[i+1]);i+=2;continue
        if argv[i]=='--tu-file':
            tu_file_tus.extend(ln.strip() for ln in Path(argv[i+1]).read_text(encoding='utf-8').splitlines() if ln.strip())
            i+=2;continue
        if argv[i]=='--keep-job':keep_job=True;i+=1;continue
        if argv[i]=='--json':as_json=True;i+=1;continue
        if argv[i]=='--cache-only':cache_only=True;i+=1;continue
        if argv[i]=='--no-cache':no_cache=True;i+=1;continue
        if argv[i]=='--all':all_files=True;i+=1;continue
        args.append(argv[i]);i+=1
    args.extend(tu_file_tus)
    if paired is not None:
        if not args or diff or cache_only or all_files:
            print('judge.py: --paired requires base rev, head rev, and one or more TU paths',file=sys.stderr);return 2
        if checker_hash()!=IMPORTED_CHECKER:raise RuntimeError('CHECKER_CHANGED: re-run judge')
        verify_demangler()
        base_rev,head_rev=paired
        base_doc,head_doc=_run_paired_revisions(base_rev,head_rev,args,keep_job=keep_job,no_cache=no_cache,base_obj_dir=base_obj_dir,head_obj_dir=head_obj_dir)
        print(json.dumps({'base':base_doc,'head':head_doc}))
        return 0
    if not args:print(__doc__);return 2
    # An empty file list is a caller's bug (a branch already landed, a filter that matched nothing), never a request
    # for the whole tree: that takes --all, and --all with files is ambiguous.
    if (len(args)==1)!=all_files:print('judge.py: '+('no files given; pass --all to check every file' if len(args)==1 else '--all takes no file list'),file=sys.stderr);return 2
    if checker_hash()!=IMPORTED_CHECKER:raise RuntimeError('CHECKER_CHANGED: re-run judge')
    if not cache_only:
        verify_demangler()
    rev,tus=args[0],args[1:]
    doc,_,_,rc=_run_single_revision(rev,tus,argv=argv,diff=diff,keep_job=keep_job,no_cache=no_cache,cache_only=cache_only,obj_dir=obj_dir)
    if rc!=0 or doc is None:return rc
    if cache_only or as_json:
        print(json.dumps(doc));return 0
    for result in doc['results']:
        print('== %s: Function MATCH %d/%d (references proven %d, unproven %d; %d equal bytes with a wrong reference); Object VERIFIED %s%s'%(result['tu'],result['function_match'],result['functions'],result.get('function_match_proven',0),result.get('function_match_unproven',0),result.get('wrong_reference',0),result['object_verified'],' [cache]' if result.get('cache_hit') else ''))
        for why in result['verification_blockers']:print('   NOT VERIFIED: '+why)
        for extra in result['accepted_extras']:print('   '+extra['classification']+': '+extra['symbol'])
    print('SUMMARY '+json.dumps(doc['summary']));return 0


if __name__ == "__main__":
    try:sys.exit(main(sys.argv[1:]))
    except RuntimeError as error:
        if 'CHECKER_CHANGED' in str(error):print(str(error),file=sys.stderr);sys.exit(75)
        raise
