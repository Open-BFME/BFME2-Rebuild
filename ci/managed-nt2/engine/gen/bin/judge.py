#!/usr/bin/env python3
"""Pilot judge: compile TUs of a bfme2-next revision and compare every annotated function to retail.

usage: judge.py REV TU [TU ...] [--diff 0xRVA] [--json] [--wine-prefix DIR ...]
       judge.py REV --all [--json] [--wine-prefix DIR ...]
  REV    a branch or commit in ~/pilot/next2.git
  TU     paths under src/
  --all  every src/**/*.cpp and *.c; an empty file list is refused, never read as "every file"
  --wine-prefix  opt-in Linux local prefix (repeat 2-8 times with preinitialized unique physical paths)
Statuses: MATCH (masked bytes equal, same length), PARTIAL n% (best compiled symbol), MISSING, COMPILE_ERROR.
"""
import hashlib
import concurrent.futures, csv, difflib, json, os, re, shutil, subprocess, sys, tarfile, io, tempfile, time, uuid, pickle
from pathlib import Path

HOME = Path.home()
PILOT = HOME / "pilot" / "gen"
PILOT.mkdir(exist_ok=True)
os.environ["WINEPREFIX"] = str(PILOT / "wine")
os.environ["TMPDIR"] = str(PILOT / "tmp")
(PILOT / "tmp").mkdir(exist_ok=True)
tempfile.tempdir = str(PILOT / "tmp")
BARE = PILOT.parent / "next2.git"
RUNNER = HOME / "bfme2-runner" / "repo"
sys.path.insert(0, str(RUNNER / "tools"))
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from checker_identity import checker_digest,verdict_digest
from compiler_inputs import receipt_agrees
from host_permits import Permit,host_slots
CODE_ROOT=Path(__file__).resolve().parents[1]
# The result-cache key and the CHECKER_CHANGED guards use the verdict identity: operational edits (permits, dispatch,
# workers, logging) neither empty the cache nor void in-flight checks. Logs and receipts keep the full digest.
IMPORTED_CHECKER=verdict_digest(CODE_ROOT)
IMPORTED_FULL=checker_digest(CODE_ROOT)
from result_cache import GitInputs,ResultCache,LookupPass,namespace,digest_file,prime_store,CANONICAL_CONFIGS,blob_id,dir_identity,read_staged_file,verify_staged_file
import struct
from stat import S_ISREG
from types import MappingProxyType
from binary_model import COFF, PE, InvalidCompilerObject
from byte_similarity import matching_bytes
from relocation_proof import Resolver
from emission_policy import verify_demangler,folded_identity,classify_extras,compiler_local,GENERATED_DESCRIPTIONS,retained_sections,select_any_key,extra_blocker,resolve_batch_extras
from identity_index import map_index,symbol_index,function_span
import compiler_support
from upstream_proof import pristine_c
import asm_policy
from source_constructs import banned, code_only as lexical_code
from bisect import bisect_left, bisect_right
from functools import lru_cache
import build  # noqa: E402  (read-only use: retail bytes, COFF parsing, toolchain paths)

VC = build.vc71_root()
CL = str(VC / "Vc7" / "bin" / "cl.exe")
WINE = shutil.which("wine")
BASE = ["-nologo", "-c", "-O2", "-GR-", "-EHsc-", "-O1", "-arch:SSE", "-G7", "-DNDEBUG", "-MD", "-EHsc", "-Gy"]
ALLOWED = re.compile(r"^[-/](O[12bdgistxy][0-9-]*|Ob[0-2]|Oy-?|G[3-7BRSZdrsyFfhz]-?|GS-?|Gy-?|EH[sca-]+|arch:SSE2?|Zc:[a-zA-Z]+-?|D[A-Za-z_][A-Za-z0-9_]*(=[A-Za-z0-9_]*)?|U[A-Za-z_]+|Zp[1248]?|J|vmg|vm[bsmv]|GX-?|GF|Gm-?|MD|MT|ML)$")
_ENV_KEYS = ('INCLUDE', 'LIB', 'WINEPATH', 'WINEPREFIX', 'LANG', 'LC_ALL', 'WINEDLLOVERRIDES')
_SETTINGS_PHASE = None
class _SettingsPhase:
    """Share path resolutions and the base environment within one lookup pass."""
    def __enter__(self):
        global _SETTINGS_PHASE
        self.z_root = self.base_env = None
        self.paths = {}
        self.previous, _SETTINGS_PHASE = _SETTINGS_PHASE, self
        return self

    def __exit__(self, *exc):
        global _SETTINGS_PHASE
        _SETTINGS_PHASE = self.previous
        self.paths.clear()
        self.base_env = None

def wine_path(path):
    # This private prefix has a verified Z: mapping to /. Avoid a Wine process for pure path conversion.
    z_root = PILOT/'wine'
    phase = _SETTINGS_PHASE
    if phase is None or phase.z_root != z_root:
        if (z_root/'dosdevices/z:').resolve()!=Path('/'):raise ValueError('gen Wine Z: mapping changed')
        if phase is not None:
            phase.z_root = z_root
            phase.paths.clear()
    if phase is not None:
        key = os.fspath(path)
        if key not in phase.paths:
            phase.paths[key] = 'Z:'+str(Path(path).resolve()).replace('/','\\')
        return phase.paths[key]
    return 'Z:'+str(Path(path).resolve()).replace('/','\\')
# Preserve the reference environment builder, substituting only its pure path conversion locally.
_REFERENCE_WINE_PATH=build.wine_path
build.wine_path=wine_path
ENV = dict(build.compiler_environment(VC, None))
ENV["WINEDEBUG"] = "-all"
ANNOT = re.compile(r"//\s*FUNCTION:\s*BFME2\s+0x([0-9A-Fa-f]+)")
CLASS_IN_CPP = re.compile(r"^\s*(class|struct)\s+[A-Za-z_]\w*\s*(:[^;{]*)?\{", re.M)
BANNED = re.compile(r"__asm|__declspec\s*\(\s*naked|__emit|#\s*pragma\s+optimize|alternatename", re.I)
# Source shapes that buy bytes instead of recovering source: raw this-offset member access, inlining
# overrides, and per-TU macro switches that reshape shared headers.
SHORTCUTS = [
    (re.compile(r"\(\s*(?:const\s+)?(?:unsigned\s+)?char\s*\*\s*\)\s*this\s*\)?\s*\+"), "raw (char*)this+offset member access"),
    (re.compile(r"__declspec\s*\(\s*noinline\s*\)"), "__declspec(noinline)"),
    (re.compile(r"\b__assume\s*\("), "__assume (compiler-shaping hint)"),
    (re.compile(r"^\s*#\s*define\s+BFME_\w+", re.M), "per-TU BFME_ macro switch"),
]
PLACEHOLDER = re.compile(r"[Rr]va[0-9A-Fa-f]{6,8}|Bfme|^\$L\d+$|^uw_|Gen_t_|_0x[0-9A-Fa-f]{6}")
ANON = re.compile(r"\?A0x[0-9A-Fa-f]{8}")
LOG = PILOT / "log" / "judge.jsonl"


def checker_hash():return verdict_digest(CODE_ROOT)

def remote_judge(argv,misses,cache_only=False,keep_job=False,diff=None):
    # Local hits and under-lock cache-only probes never wait for a sandbox.
    # --diff runs on the pool too (its compile and comparison are the same; the sandbox prints the disassembly diff and the
    # farm returns its stdout); only --keep-job, which needs the job dir here, and cache-only probes stay local.
    # A run left to this host with work to do (misses, or a --diff) first takes one of its local-run slots and waits for
    # memory (host_permits.local_run, held until exit), before main loads config/map.json and forks workers: runs queued
    # here then hold ~30 MB, not the parsed map (2026-11-18: srv1 at 64 GB, 325 judge processes needed 111 GB).
    def here():
        if (misses or diff) and not cache_only:
            import host_permits
            remote_judge.held=host_permits.local_run()
        return None
    if not misses or cache_only or keep_job or os.environ.get('PILOT_REMOTE')=='0':return here()
    farm=Path(os.environ.get('PILOT_FARM_DIR',str(HOME/'pilot/farm')))
    if os.environ.get('PILOT_REMOTE')!='1' and not (farm/'run/remote.on').exists():return here()
    sys.path.append(str(farm))
    try:
        import farm_client
        rc=farm_client.judge_remote(argv,PILOT,BARE,HOME)
    except Exception as error:
        print('[farm] remote judge unavailable ('+str(error)+'); judging locally on srv1',file=sys.stderr)
        return here()
    return rc if rc is not None else here()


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
        # gen4 b9_6: a row may carry several handler names (a real parent and a placeholder alias: 148 rows); the old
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

def check_configuration(job):
    # Source branches cannot mint boundary evidence by deleting rows or rewriting symbol proof.
    verified={}
    for rel in CANONICAL_CONFIGS:
        expected=subprocess.run(['git','--git-dir',str(BARE),'show','main:'+rel],capture_output=True,check=True).stdout
        actual,inode=read_staged_file(job,rel)
        if actual!=expected:raise ValueError('candidate '+rel+' differs from generated main; rebase/regenerate before judging')
        verified[rel]=(actual,inode)
    return verified

def ledger(job, *, batch_view=None):
    global MAP, MAP_NAME_INDEX
    # All three documents come from the bytes checked against main. Only
    # an eligible fork batch pays for additional Git and cache digests.
    verified=check_configuration(job)
    MAP=json.loads(verified['config/map.json'][0])
    symbols=_cache_config('symbols.json',verified['config/symbols.json'][0])
    manifest=_cache_config('header_manifest.json',verified['config/header_manifest.json'][0])
    if batch_view is not None:
        _freeze_batch(batch_view,job,verified,{'config/symbols.json':symbols,'config/header_manifest.json':manifest})
    MAP_NAME_INDEX=map_index(MAP)['names']
    symbol_index(symbols[0])
    return {int(r['rva'],16):(r['size'],r['name'],'') for r in MAP['rows']}


def export(rev, dest):
    # Resolve a moving ref once. Use Git's archive in both paths so attributes,
    # substitution and directory membership are identical. Only stream regular
    # trees into a fresh, private directory. Links still go through data_filter.
    view=GitInputs(BARE,rev)
    sha=view.sha
    command=["git","--git-dir",str(BARE),"archive","--format=tar",sha]
    tar=shutil.which("tar",path=os.defpath)
    if (tar and sys.platform.startswith("linux") and Path(dest).is_dir()
            and not Path(dest).is_symlink() and not any(Path(dest).iterdir())
            and all(mode in ("100644","100755") and not {"",".",".."}.intersection(p.split("/"))
                    for p,(mode,_) in view.tree.items())):
        with subprocess.Popen(command,stdout=subprocess.PIPE) as archive:
            try:
                # A caller's TAR_OPTIONS must not alter the extracted snapshot.
                subprocess.run([tar,"--extract","--file=-","--no-same-owner","--same-permissions",
                                "--directory",str(dest)],stdin=archive.stdout,check=True,
                               env={"PATH":os.defpath,"LC_ALL":"C"})
            finally:
                archive.stdout.close()
        if archive.returncode:raise subprocess.CalledProcessError(archive.returncode,command)
    else:
        data=subprocess.run(command,check=True,capture_output=True).stdout
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            t.extractall(dest, filter="data")
    return sha

def _mask_offsets(body, offsets, n):
    if not offsets:
        return bytes(body[:n])
    m = bytearray(body[:n])
    for off in offsets:
        for i in range(off, min(off + 4, n)):
            m[i] = 0
    return bytes(m)


def masked(body, relocs, n):
    return _mask_offsets(body, tuple(off for off, kind, _ in relocs if kind), n)


def mask_like(target, compiled_masked, relocs, n):
    return masked(target, relocs, n)


def _exact_candidates(info, masked_bodies, unpadded):
    """Compare each retail row once per applicable relocation mask."""
    rows_by_size = {}
    for rva, (size, _, _) in info.items():
        rows_by_size.setdefault(size, []).append(rva)
    sizes = sorted(rows_by_size)
    groups = {}
    for s, (body, offsets) in masked_bodies.items():
        lo, hi = bisect_left(sizes, unpadded[s]), bisect_right(sizes, len(body))
        for size in sizes[lo:hi]:
            groups.setdefault(size, {}).setdefault(offsets, []).append(s)

    matches = {}
    for size, shapes in groups.items():
        for offsets, symbols in shapes.items():
            by_bytes = {}
            for s in symbols:
                by_bytes.setdefault(masked_bodies[s][0][:size], []).append(s)
            for rva in rows_by_size[size]:
                target = _mask_offsets(info[rva][2], offsets, size)
                if target in by_bytes:
                    matches.setdefault(rva, []).extend(by_bytes[target])
    # Different masks can match the same row. Both the row order and the
    # original COFF order within each row break ties in later stable sorts.
    order = {s: i for i, s in enumerate(masked_bodies)}
    return {rva: dict.fromkeys(sorted(matches[rva], key=order.__getitem__))
            for rva in info if rva in matches}


@lru_cache(maxsize=64)
def _coff_snapshot(path, data):
    model = COFF(Path(path), build)
    if model.data != data:
        raise InvalidCompilerObject('compiler object changed while being parsed')
    return model

def coff(obj):
    # A same-length rewrite can preserve the timestamp. Use the actual
    # contents pinned for this judgment, including on a reused worker.
    return _coff_snapshot(str(obj), build._object_layout(str(obj))[0])
def read_body(obj,name,detail=False):return coff(obj).body(name,detail)
def code_symbols(obj):return coff(obj).code_symbols()
@lru_cache(maxsize=1)
def retail_pe():
    return PE(HOME/'bfme2-runner/repo/baselines/bfme2/workshop-vanilla-1.06/files/game.dat')
# Content digests are required: this host can preserve both timestamps across rapid same-size writes.
_CONFIG_CACHE={}
_CONFIG_IMAGES={}
_DRAFT_CACHE={}
import threading
_CONFIG_LOCK=threading.RLock()
def _cache_config(name,payload):
    digest=hashlib.sha256(payload).digest()
    with _CONFIG_LOCK:
        if digest not in _CONFIG_CACHE:
            if len(_CONFIG_CACHE)>=16:_CONFIG_CACHE.pop(next(iter(_CONFIG_CACHE)))
            _CONFIG_CACHE[digest]=json.loads(payload)
        result=_CONFIG_CACHE[digest],digest
        if name in ('header_manifest.json','symbols.json') and len(payload)<=64*1024**2:
            _CONFIG_IMAGES[name]=(payload,result)
        return result
def _config_read(path):
    # Hold at most the two large, repeatedly read inputs. Equal bytes can
    # share the parsed document and digest across independent stage paths.
    # Outside an explicitly frozen batch, read every time, including same-size and backdated changes.
    hit=_batch_doc(path)
    if hit is not None:
        return hit
    name=path.name
    with _CONFIG_LOCK:
        image=_CONFIG_IMAGES.get(name)
    if image is None:
        payload=path.read_bytes()
    else:
        cached,cached_result=image
        with path.open('rb',buffering=0) as stream:
            buf=bytearray(min(262144,len(cached)+1))
            view=memoryview(buf)
            offset=0
            while True:
                n=stream.readinto(buf)
                if not n:
                    if offset==len(cached):
                        return cached_result
                    payload=cached[:offset]
                    break
                piece=view if n==len(buf) else view[:n]
                if not cached.startswith(piece,offset):
                    payload=b''.join((memoryview(cached)[:offset],piece,stream.read()))
                    break
                offset+=n
    return _cache_config(name,payload)
def config_json(path):return _config_read(path)[0]
def draft_index(job,path):
    document,digest=_config_read(path);key=(str(job),str(path),digest)
    with _CONFIG_LOCK:
        if key not in _DRAFT_CACHE:
            if len(_DRAFT_CACHE)>=8:_DRAFT_CACHE.pop(next(iter(_DRAFT_CACHE)))
            _DRAFT_CACHE[key]={(job/d['path']).resolve():d for d in document.get('drafts',[])}
        return _DRAFT_CACHE[key]

_ASM_ALLOWLIST='config/asm_allowlist.json'

def _batch_doc(path):
    active=_WORK_BATCH_CONFIG
    if active is None or not isinstance(path,(str,os.PathLike)):return None
    raw=Path(os.fspath(path))
    if '..' in raw.parts:return None
    abs_p=Path(os.path.abspath(os.fspath(raw)))
    if abs_p.parent.name!='config':return None
    try:
        if dir_identity(abs_p.parent.parent)!=active['job']:return None
    except (OSError,ValueError):return None
    return active['docs'].get('config/'+abs_p.name)

def _freeze_batch(view,job,verified,docs):
    global _WORK_BATCH_CONFIG
    try:
        prepared=_setup_batch(view,job,verified,docs)
        if prepared is None:return
        _WORK_BATCH_CONFIG,asm_bytes=prepared
        try:draft_index(job,job/'config/header_manifest.json')
        except (TypeError,KeyError,AttributeError):
            _WORK_BATCH_CONFIG=None
            return
        asm_policy.freeze_job(job,asm_bytes)
    except (OSError,ValueError) as error:
        raise RuntimeError('CHECKER_CHANGED: staged config verification failed before batch: '+str(error)) from error

def _setup_batch(view,job,verified,docs):
    sha=getattr(view,'sha',None); cfg=getattr(view,'_config',{})
    if (not isinstance(sha,str) or len(sha)!=40 or any(c not in '0123456789abcdef' for c in sha)
            or any(cfg.get(r,('',))[0] not in ('100644','100755') for r in CANONICAL_CONFIGS)):
        return None
    asm_meta=cfg.get(_ASM_ALLOWLIST)
    if asm_meta is not None and asm_meta[0] not in ('100644','100755'):return None
    job_id=dir_identity(job)
    files={}
    for rel in CANONICAL_CONFIGS:
        mode,oid=cfg[rel]; payload,inode=verified[rel]
        if blob_id(payload)!=oid:raise ValueError('staged config differs from committed Git blob: '+rel)
        sha_hex=docs[rel][1].hex() if rel in docs else hashlib.sha256(payload).hexdigest()
        st=os.lstat(os.fspath(Path(job)/rel))
        if not S_ISREG(st.st_mode) or (inode is not None and (st.st_dev,st.st_ino)!=inode):
            raise ValueError('staged config changed before batch: '+rel)
        files[rel]=(mode,oid,sha_hex,inode)
    if asm_meta is not None:
        asm_bytes,_=read_staged_file(job,_ASM_ALLOWLIST)
        if blob_id(asm_bytes)!=asm_meta[1]:raise ValueError('staged config differs from committed Git blob: '+_ASM_ALLOWLIST)
        asm_check=(asm_meta[1],hashlib.sha256(asm_bytes).hexdigest())
    else:
        if os.path.lexists(os.fspath(Path(job)/_ASM_ALLOWLIST)):raise ValueError('unexpected staged config file present: '+_ASM_ALLOWLIST)
        asm_bytes=None; asm_check=None
    if getattr(view,'_by_name',None) is None and hasattr(view,'scoped_namespace'):view.scoped_namespace(())
    return MappingProxyType({'sha':sha,'job':job_id,'files':MappingProxyType(files),'docs':MappingProxyType(docs),'asm':asm_check}),asm_bytes

def _verify_batch(batch_cfg,job):
    if dir_identity(job)!=batch_cfg['job']:raise ValueError('staged job changed during batch')
    for rel,(_mode,oid,sha_hex,_inode) in batch_cfg['files'].items():verify_staged_file(job,rel,oid,sha_hex)
    if batch_cfg['asm'] is not None:verify_staged_file(job,_ASM_ALLOWLIST,*batch_cfg['asm'])
    elif os.path.lexists(os.fspath(Path(job)/_ASM_ALLOWLIST)):raise ValueError('unexpected staged config file appeared: '+_ASM_ALLOWLIST)

def relocation_checker(job,obj,paired,unit=None):
    doc=_batch_doc(job/'config/symbols.json')
    symbols=doc[0] if doc is not None else (config_json(job/'config/symbols.json') if (job/'config/symbols.json').exists() else {})
    if symbols and symbols['map_snapshot']!=MAP['snapshot']:raise ValueError('symbols.json snapshot differs from map')
    if symbols and symbols['retail_sha256']!=retail_pe().sha256:raise ValueError('retail image differs from symbol evidence')
    return Resolver(coff(obj),retail_pe(),MAP,symbols,identity,paired,unit)


def existing_include(path, directories=None):
    if path.is_file():return path.resolve()
    current=Path(path.anchor)
    try:
        for part in path.parts[1:]:
            direct=current/part
            if direct.exists():current=direct;continue
            # A compiler log can mention hundreds of case-insensitive SDK names
            # in one directory. Share enumeration only within this capture.
            listing=directories.get(current) if directories is not None else None
            if listing is None:
                listing={}
                for name in os.listdir(current):
                    folded=name.casefold()
                    listing[folded]=None if folded in listing else name
                if directories is not None:directories[current]=listing
            match=listing.get(part.casefold())
            if match is None:return None
            current=current/match
        return current.resolve() if current.is_file() else None
    except OSError:return None

def capture_include_paths(job, prefix, output):
    # Preserve order, duplicates and unresolved includes in the compiler evidence.
    # Drive mappings and case-folded directory contents never outlive this log.
    included=[];drives={};directories={};paths={}
    for raw in re.findall(r'Note: including file:\s*(.+)',output):
        raw=raw.strip().replace('\\','/')
        if raw not in paths:
            if re.match(r'^[A-Za-z]:/',raw):
                key=raw[:2].lower()
                if key not in drives:drives[key]=(Path(prefix)/'dosdevices'/key).resolve()
                native=drives[key]/raw[3:]
            else:native=job/raw
            resolved=existing_include(native,directories)
            paths[raw]=str(resolved) if resolved is not None else '!UNRESOLVED! '+raw
        included.append(paths[raw])
    return included

def compiler_base(text):
    if '// cl-profile: upstream' in text and re.search(r'^// cl-profile: upstream[ \t]*$',text,re.M):return ['-nologo','-c','-Gy']
    base=BASE
    # `// cl-arch: x87`: retail's object had no /arch:SSE (x87 code and branches where SSE gives cmov); VC7.1 has no
    # flag that turns /arch:SSE off once given, so the file asks for BASE without it.
    if '// cl-arch: x87' in text and re.search(r'^// cl-arch: x87[ \t]*$',text,re.M):base=[f for f in base if f!='-arch:SSE']
    if '// cl-runtime: static' in text and re.search(r'^// cl-runtime: static[ \t]*$',text,re.M):base=['-MT' if f=='-MD' else f for f in base]
    return base

# Per-process memos for the cache lookup (each check used to verify the STLport overlay and re-hash the toolchain and
# retail image twice). A tool digest is reused only while size, mtime, inode and ctime are all unchanged; any write
# changes ctime, which a restored mtime cannot hide. The include-namespace walk of a cache lookup is remembered per root
# until the end-of-run recheck, which uses a separate LookupPass.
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
    # Match Path.read_text() on the staged source. The request still binds its exact Git bytes.
    if '\r' in text:text=text.replace('\r\n','\n').replace('\r','\n')
    if tu.startswith(STATIC_CRT_LIBRARIES):text+=STATIC_CRT_LINE
    if not tu.startswith('src/') or not tu.lower().endswith('.cpp') or tu.startswith(STL_DEFAULT_EXEMPT):return text
    if any(('// '+m) in text and compiler_support.marker(text,m) for m in ('stlport46','stlport','msvcstl')):return text
    return text+STL_DEFAULT_LINES

_MIN_WINE_PREFIXES = 2
_MAX_WINE_PREFIXES = 8

def _check_wine_z_drive(prefix):
    z_drive = Path(prefix) / 'dosdevices' / 'z:'
    try:
        if not z_drive.is_symlink() or z_drive.resolve(strict=True) != Path('/'):
            raise ValueError('wine prefix dosdevices/z: must point to /: ' + str(prefix))
    except OSError as error:
        raise ValueError('wine prefix dosdevices/z: must point to /: ' + str(prefix)) from error

def _verify_wine_prefix(prefix):
    if not (prefix / 'system.reg').is_file():
        raise ValueError('wine prefix missing system.reg: ' + str(prefix))
    _check_wine_z_drive(prefix)
    if not any((prefix / 'drive_c' / name).is_dir() for name in ('windows', 'Windows')):
        raise ValueError('wine prefix missing Windows directory: ' + str(prefix))

def validate_wine_prefixes(raw_prefixes):
    """Validate explicit preinitialized Linux Wine prefixes (no provisioning or management)."""
    if not raw_prefixes:
        return ()
    if not sys.platform.startswith('linux'):
        raise ValueError('--wine-prefix is supported only on Linux')
    if not (_MIN_WINE_PREFIXES <= len(raw_prefixes) <= _MAX_WINE_PREFIXES):
        raise ValueError(f'--wine-prefix requires {_MIN_WINE_PREFIXES} to {_MAX_WINE_PREFIXES} prefixes')
    resolved_prefixes = []
    seen_paths = set()
    seen_inodes = set()
    for raw in raw_prefixes:
        if not isinstance(raw, str) or not raw or '\x00' in raw:
            raise ValueError('invalid wine prefix path')
        raw_path = Path(raw)
        if not raw_path.is_absolute():
            raise ValueError('wine prefix must be an absolute path: ' + raw)
        try:
            resolved = raw_path.resolve(strict=True)
            st = resolved.stat()
        except OSError as error:
            raise ValueError(f'invalid wine prefix {raw}: {error}') from error
        if not resolved.is_dir():
            raise ValueError('wine prefix must be a directory: ' + raw)
        inode_key = (st.st_dev, st.st_ino)
        if resolved in seen_paths or (st.st_ino and inode_key in seen_inodes):
            raise ValueError('duplicate wine prefix physical path: ' + raw)
        _verify_wine_prefix(resolved)
        seen_paths.add(resolved)
        seen_inodes.add(inode_key)
        resolved_prefixes.append(resolved)
    # CLI order must not change a TU's compile contract.
    return tuple(sorted(resolved_prefixes, key=os.fsencode))

def select_wine_prefix(tu, prefixes):
    """Deterministically map a TU path to one of the validated prefixes."""
    if not prefixes:
        return None
    digest = hashlib.sha256(tu.encode('utf-8')).digest()
    return prefixes[int.from_bytes(digest[:8], 'big') % len(prefixes)]

def compile_settings(text, wine_prefix=None):
    # The native backend also loads this function without the Wine scheduler.
    phase = globals().get('_SETTINGS_PHASE')
    flags = []
    roots = [VC / "Vc7/include"]
    if "// cl:" in text:
        line_breaks = "\n\r\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029"
        # Find the few directive lines without splitting every line of C++.
        for match in re.finditer(r"// cl:[^\n\r\x0b\x0c\x1c-\x1e\x85\u2028\u2029]*", text):
            if match.start() and text[match.start()-1] not in line_breaks:
                continue
            for tok in match[0][6:].split():
                tok = tok.replace("/", "-", 1) if tok.startswith("/") else tok
                if tok==compiler_support.ALLOC_TOKEN:flags.append(tok);continue
                if re.fullmatch(r'-W[0-4]',tok):flags.append(tok);continue
                if tok.startswith('-I') and tok[2:].startswith(('include/','src/')) and '..' not in Path(tok[2:]).parts and '\\' not in tok[2:]:flags.append(tok);continue
                if not ALLOWED.match(tok):
                    raise ValueError(f"flag refused: {tok}")
                flags.append(tok)
    allocation=('// bfmealloc_alloconly' in text and compiler_support.marker(text,'bfmealloc_alloconly')) or compiler_support.ALLOC_TOKEN in flags
    if compiler_support.ALLOC_TOKEN in flags:
        flags=[x for x in flags if x!=compiler_support.ALLOC_TOKEN]
    has_stl46=text.endswith(STL_DEFAULT_LINES) or ('// stlport46' in text and re.search(r'^// stlport46[ \t]*$', text, re.M) is not None)
    has_stl=(not has_stl46) and '// stlport' in text and re.search(r'^// stlport[ \t]*$', text, re.M) is not None
    if allocation and not (has_stl or has_stl46):raise ValueError('bfmealloc_alloconly requires // stlport or // stlport46')
    # STLport opt-in exactly as build.py: `// stlport` (4.5.3) or `// stlport46` (4.6 + BFME patch layer)
    # puts STLport ahead of the VC headers; without a marker the TU sees MSVC's own STL.
    if phase is not None and phase.base_env is not None:
        env = phase.base_env.copy()
    else:
        env = dict(build.compiler_environment(VC, None))
        env["WINEDEBUG"] = "-all"
        if phase is not None:
            phase.base_env = env.copy()
    if wine_prefix is not None:
        env["WINEPREFIX"] = str(wine_prefix)
    if has_stl46:
        import stlport_overlay
        # All materialized overlay files and locks stay in gen; pristine TREE and PATCHES are read-only.
        stlport_overlay.ROOT = PILOT
        overlay = stlport46_overlay()
        if allocation:
            directory=overlay/'bfmealloc_alloconly';flags.append('-I'+wine_path(directory));roots.append(directory)
        stl_roots = (overlay / 'base', stlport_overlay.TREE / 'stlport')
        flags.extend('-I' + build.wine_path(p) for p in stl_roots)
        roots.extend(stl_roots)
    elif has_stl:
        if allocation:
            directory=RUNNER/'reference/shims/bfmealloc_alloconly';flags.append('-I'+wine_path(directory));roots.append(directory)
        flags.append('-I' + build.wine_path(RUNNER / 'vendor/stlport'));roots.append(RUNNER/'vendor/stlport')
    if allocation:flags.extend(compiler_support.allocator_static_flags(flags))
    if '// dxsdk' in text or '// psdk' in text or '// platformsdk' in text:
        sdk_flags,sdk_roots=compiler_support.sdk_options(text,VC,RUNNER,wine_path,build)
    else:
        sdk_flags,sdk_roots=[],[]
    return sdk_flags+flags,env,roots+sdk_roots

def compilation_contract(flags,env,base=None):
    value={"flags":(BASE if base is None else base)+["-showIncludes"]+flags+["-Iinclude"],"path_mode":"relative-source-and-project-include-v1","compiler":tool_digest(CL),"environment":{k:env.get(k,"") for k in ("INCLUDE","LIB","WINEPATH","WINEPREFIX","LANG","LC_ALL","WINEDLLOVERRIDES")}}
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()

def _wait_for_compiler(proc, timeout):
    """Wait for the child itself, without polling Wine's inherited output handles."""
    end = time.monotonic() + timeout
    if hasattr(os, "pidfd_open"):
        # A Linux process descriptor wakes on exit. Popen.wait(timeout) alone
        # can leave a slot idle for almost 50 ms between short compilations.
        import select
        try:
            fd = os.pidfd_open(proc.pid)
            try:
                ready = select.poll()
                ready.register(fd, select.POLLIN)
                ready.poll(max(0, int((end - time.monotonic()) * 1000 + 0.999)))
            finally:
                os.close(fd)
        except OSError:
            # Unsupported kernel or descriptor budget. Still enforce the
            # original deadline and collect the actual child exit code.
            pass
    return proc.wait(timeout=max(0, end - time.monotonic()))


def _compiler_status(cmd, job, env, log, timeout=420):
    # A named file stays valid across Wine's child processes. Never use
    # stdout=PIPE here. Long-lived services can inherit its write end.
    with subprocess.Popen(cmd, cwd=job, env=env, stdin=subprocess.DEVNULL,
                          stdout=log, stderr=subprocess.STDOUT) as proc:
        try:
            return _wait_for_compiler(proc, timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            return -9
        except BaseException:
            proc.kill()
            raise


def compile_tu(job, tu):
    src = job / tu
    on_disk = src.read_text(encoding="utf-8-sig", errors="replace")
    text = effective_source(tu, on_disk)
    prefix = select_wine_prefix(tu, _WORK_WINE_PREFIXES)
    if prefix is not None:
        try:
            _verify_wine_prefix(prefix)
        except ValueError as error:
            raise RuntimeError(f'CHECKER_CHANGED: {error}') from error
    try:flags,env,roots=compile_settings(text, wine_prefix=prefix)
    except ValueError as error:return None,str(error),text
    base=compiler_base(text);contract=compilation_contract(flags,env,base)
    obj = job / "obj" / (tu.replace("/", "_") + ".obj")
    obj.parent.mkdir(parents=True, exist_ok=True)
    for old in (obj,obj.with_suffix(obj.suffix+".compile.json")):
        old.unlink(missing_ok=True)
    cmd = [WINE, CL] + base + ["-showIncludes"] + flags + ["-Iinclude", "-Fo" + build.wine_path(obj), tu.replace("/","\\")]
    with tempfile.NamedTemporaryFile("w+", errors="replace") as log:
        code = _compiler_status(cmd, job, env, log)
        log.seek(0)
        out = log.read()
    included=capture_include_paths(job,env['WINEPREFIX'],out)
    obj.with_suffix(obj.suffix+'.includes.json').write_text(json.dumps(included))
    if code != 0 or not obj.exists():
        lines = [l for l in out.splitlines() if "error" in l.lower() or "warning C4" in l][:25]
        return None, "\n".join(lines) or out[-2000:], text
    receipt={'compiler_contract':contract,'include_capture':'msvc-showIncludes-v1','source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'object_sha256':hashlib.sha256(obj.read_bytes()).hexdigest(),'headers':{path:hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in dict.fromkeys(included) if not path.startswith('!UNRESOLVED! ')}}
    if src.read_text(encoding='utf-8-sig',errors='replace')!=on_disk:return None,'source changed during compilation',text
    obj.with_suffix(obj.suffix+'.compile.json').write_text(json.dumps(receipt))
    return obj, "", text


def _retail_operand(address):
    return int.from_bytes(build.read_target_bytes(address, 4), 'little')


def caller_bound_targets(obj, bodies, placed, info, occupants=None, operand_at=_retail_operand):
    """gen4 b9_4: {compiled symbol: retail addresses} from the references of bodies whose place is known. PLACED maps a
    compiled body to the rows it can be: one row when step 1 paired it by name, or every row it is byte-identical to;
    OCCUPANTS maps each such row to every body that could take it. A reference to another code symbol of this object
    (REL32/DIR32, not compiler-local, inside the row) counts only when every body that could occupy every candidate row
    makes that same reference at that offset, and the retail operand there, less the compiled addend, is one address in
    all those rows: whatever the final pairing, the symbol called there lives at that address."""
    occupants = occupants or {}
    @lru_cache(maxsize=None)
    def common_references(rva):
        # A caller can witness only triples shared by every possible occupant.
        # No listed body imposes no constraint (the caller has the triple).
        shared = None
        for other in occupants.get(rva, ()):
            if other not in bodies:
                continue
            if shared is None:
                shared = set(bodies[other][1])
            else:
                shared.intersection_update(bodies[other][1])
            if not shared:
                break
        return shared

    out = {}
    for s, rvas in placed.items():
        if s not in bodies or not rvas or any(r not in info for r in rvas):
            continue
        data, relocs = bodies[s]
        # gen5 b9_7: a caller whose own references contradict the map where it sits is no witness for its callees.
        # CastleSystem.cpp: CastleBehavior's ctor 0x3983D4 (paired by name; it calls ~vector<void*> where the map has
        # it elsewhere, WRONG) calls set<ObjectID>::clear where retail calls 0x2EE9B7, another instantiation's copy,
        # and b9_4 then barred the clear from 0x39611E, its proven row under a2c0bdcf.
        calls = [(off, kind, name) for off, kind, name in relocs
                 if kind in (6, 20) and name in bodies and name != s and not compiler_local(name)]
        # A caller without a local callee can only produce the debug diagnostic.
        if not calls and not os.environ.get('GEN5_DEBUG'):
            continue
        if any(reference_agreement(obj, bodies[s], r, info[r][0], operand_at)[0] < 0 for r in rvas):
            if os.environ.get('GEN5_DEBUG'): print('CALLER-DISTRUSTED', s[:90], [hex(r) for r in rvas], file=sys.stderr)
            continue
        constraints = [common_references(r) for r in rvas if r in occupants and occupants[r] != [s]]
        for off, kind, name in calls:
            if any(refs is not None and (off, kind, name) not in refs for refs in constraints):
                continue
            starts = set()
            for rva in rvas:
                if off + 4 > min(info[rva][0], len(data)):
                    starts.add(None); break
                try:
                    operand = operand_at(rva + off)
                except Exception:
                    starts.add(None); break
                addend = int.from_bytes(data[off:off + 4], 'little', signed=(kind == 20))
                if kind == 6: starts.add((operand - retail_pe().base - addend) & 0xFFFFFFFF)
                else: starts.add((rva + off + 4 + int.from_bytes(operand.to_bytes(4, 'little'), 'little', signed=True) - addend) & 0xFFFFFFFF)
            if len(starts) == 1 and None not in starts:
                out.setdefault(name, set()).update(starts)
    return out


def lands_elsewhere(body, rva, size, elsewhere, operand_at=_retail_operand):
    """gen4 b9_4: True when one of BODY's references, read at retail RVA, lands where ELSEWHERE says the referenced symbol
    is not (the symbol is placed at another address): this body cannot be the one at RVA (s05: set<int>'s destructor,
    jmp clear, against the thunk 0x2B5FEC that jumps to 0x2B54F9 while clear is placed at 0x72FE6)."""
    data, relocs = body
    for off, kind, name in relocs:
        if name not in elsewhere or kind not in (6, 20) or off + 4 > min(size, len(data)):
            continue
        try:
            operand = operand_at(rva + off)
        except Exception:
            continue
        addend = int.from_bytes(data[off:off + 4], 'little', signed=(kind == 20))
        if kind == 6: start = (operand - retail_pe().base - addend) & 0xFFFFFFFF
        else: start = (rva + off + 4 + int.from_bytes(operand.to_bytes(4, 'little'), 'little', signed=True) - addend) & 0xFFFFFFFF
        if start not in elsewhere[name]:
            return True
    return False


def reference_agreement(obj, body, rva, size, operand_at=_retail_operand, *, callee_rows=None):
    """How many of a compiled body's references land, in retail at RVA, where the compiled reference says: a mapped
    name at its mapped address, or compiled literal/data bytes equal to retail's (+1 each; -1 for a contradiction).
    Return a separate tie-break score for otherwise indistinguishable rows.
    Neither score proves a reference or awards credit."""
    data, relocs = body
    model = coff(obj); score = 0; anchors = 0
    for off, kind, name in relocs:
        if kind not in (6, 7, 20) or off + 4 > min(size, len(data)):
            continue
        try:
            operand = operand_at(rva + off)
            addend = int.from_bytes(data[off:off+4], 'little', signed=(kind == 20))
            if kind == 6: start = (operand - retail_pe().base - addend) & 0xFFFFFFFF
            elif kind == 7: start = (operand - addend) & 0xFFFFFFFF
            else: start = (rva + off + 4 + int.from_bytes(operand.to_bytes(4, 'little'), 'little', signed=True)) & 0xFFFFFFFF
            known = None if compiler_local(name) else map_index(MAP)['names'].get(name)
            if known:
                score += 1 if start in known else -1
                continue
            defined = [i for i in model.names.get(name, []) if model.symbols[i]['section'] > 0]
            if len(defined) != 1:
                continue
            if model.sections[model.symbols[defined[0]]['section'] - 1]['characteristics'] & 0x20:
                # Rank otherwise equal callers by an exact local callee.
                if callee_rows and kind == 20 and not addend and callee_rows.get(name) == start:
                    anchors += 1
                continue
            i = defined[0]; n = model.extent(i)
            if n <= 0:
                continue
            value = model.bytes(model.loc(i), n)
            if value == build.read_target_bytes(start, n):
                score += 1
            else:
                score -= 1
                # Distinguish a wrong addend at the right literal from a
                # different literal altogether. Neither earns credit here.
                if (kind == 6 and addend and name.startswith(('??_C@', '$SG'))
                        and value == build.read_target_bytes(operand - retail_pe().base, n)):
                    anchors += 1
        except Exception:
            continue
    return score, anchors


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
        if name not in generated or kind not in (6, 20) or off + 4 > len(data):
            continue
        operand = int.from_bytes(build.read_target_bytes(rva + off, 4), 'little')
        if kind == 6:
            target = operand - retail_pe().base - int.from_bytes(data[off:off+4], 'little')
        else:
            target = rva + off + 4 + int.from_bytes(operand.to_bytes(4, 'little'), 'little', signed=True)
        out.append((target & 0xFFFFFFFF, name))
    return out


VENDORED_TU = re.compile(r'^src/[A-Za-z][A-Za-z0-9_.+]*-[0-9][A-Za-z0-9_.]*/')
_LOCAL_SCAN = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|/\*.*?\*/|//[^\n]*|[{};]', re.S)
def _code_depths(text):
    """For each '{' / '}' in TEXT (strings, chars and comments skipped): the stack of opener kinds, 'ns' (namespace,
    extern "C"), 'type' (class/struct/union/enum) or 'code' (anything else: a function body, an initializer).
    Returns a list of (offset, inside_code) for every CLASS_IN_CPP match position check."""
    events=[];stack=[];last=0
    for m in _LOCAL_SCAN.finditer(text):
        tok=m.group(0)
        if tok=='{':
            head=text[last:m.start()]
            if re.search(r'\bnamespace\b[^;{}]*$|\bextern\s*"C"\s*$',head):kind='ns'
            elif re.search(r'\b(class|struct|union|enum)\b[^;{}()]*$',head):kind='type'
            else:kind='code'
            stack.append(kind);events.append((m.start(),'code' in stack[:-1] or False));last=m.end()
        elif tok=='}':
            if stack:stack.pop()
            last=m.end()
        elif tok==';':last=m.end()
    return events
def class_in_cpp(text,tu):
    """CLASS_IN_CPP over TEXT with // comments removed, except that in a vendored library unit a type whose body
    opens inside a function body (or an initializer) is upstream's own local declaration and allowed (gen8 vls)."""
    code=re.sub(r"//.*", "", text)
    hits=list(CLASS_IN_CPP.finditer(code))
    if not hits:return False
    if not VENDORED_TU.match(tu):return True
    opens=dict(_code_depths(code))
    for h in hits:
        brace=code.find('{',h.start(),h.end())
        if not opens.get(brace,False):return True
    return False


def _similarity(a, b):
    """Exact SequenceMatcher ratio, avoiding a quadratic majority-block search."""
    n = len(a)
    if n == len(b) and n > 512:
        # Every matching window of length k > n/2 contains [n-k:k].
        # If that core occurs once in b, no equal or longer match can
        # be off this diagonal. The longest block is then unique.
        left = right = n // 2
        while left and a[left - 1] == b[left - 1]:
            left -= 1
        while right < n and a[right] == b[right]:
            right += 1
        k = right - left
        if k == n:
            return 1.0
        if 2 * k > n:
            core = a[n-k:k]
            if b.find(core) == b.rfind(core) == n - k:
                matches = k
                for x, y in ((a[:left], b[:left]), (a[right:], b[right:])):
                    if x:
                        matches += matching_bytes(x, y)
                return 2.0 * matches / (2 * n)
    total = n + len(b)
    return 2.0 * matching_bytes(a, b) / total if total else 1.0


def pilot_judge_tu(job, tu, led):
    t0 = time.time()
    obj, err, text = compile_tu(job, tu)
    rvas = active_rvas(tu)
    gates = []
    if class_in_cpp(text,tu) and not pristine_c(text,tu):
        gates.append("class/struct with a body defined in a .cpp (move it to include/)")
    # Inline assembly only through a named allowlist entry with its evidence comment (asm_policy.py).
    asm_policy.set_job(job)   # gen5 b10_3: the revision's config/asm_allowlist.json entries apply too
    asm_free, asm_problems = asm_policy.strip_allowed(text, tu)
    if banned(asm_free, BANNED):
        gates.append("banned construct (asm/naked/emit/pragma optimize/alternatename)")
    gates.extend("inline assembly allowance: " + p for p in asm_problems)
    code_only = lexical_code(text)
    for pattern, why in SHORTCUTS:
        if pattern.search(code_only):
            gates.append("shortcut: " + why)
    res = {"tu": tu, "functions": len(rvas), "gates": gates, "compile_s": None, "rows": []}
    res["compile_s"] = round(time.time() - t0, 1)
    def compilation_failure(message):
        res["error"] = message
        res["rows"] = [{"rva": hex(r), "status": "COMPILE_ERROR"} for r in rvas]
        return res
    if obj is None:
        return compilation_failure(err)
    bodies = {}
    try:
        for s in code_symbols(obj):
            try:
                bodies[s] = read_body(obj, s)
            except InvalidCompilerObject:
                raise
            except ValueError:
                # Ambiguous symbols remain unpaired and go through extras.
                continue
    except (ValueError, IndexError, struct.error) as error:
        return compilation_failure("invalid compiler object: " + str(error))
    # Pair annotations with compiled symbols globally, never first-come: 1) exact masked matches,
    # 2) the ledger's own symbol name, 3) best similarity over all remaining (annotation, symbol) pairs.
    info = {}
    for rva in rvas:
        size, oldname, _ = led.get(rva, (None, None, None))
        if size is None:
            continue
        size=function_span(MAP,rva)['size']
        info[rva] = (size, oldname, build.read_target_bytes(rva, size))
    # VC7 can pad a function with INT3 bytes. A target can consume any prefix
    # through the end of that padding, but never truncate a non-padding byte.
    unpadded = {s: len(b.rstrip(b'\xcc')) for s, (b, _) in bodies.items()}
    largest = max((size for size, _, _ in info.values()), default=0)
    masked_bodies = {}
    for s, (b, rel) in bodies.items():
        # The old all-pairs mask also rejected a relocation extending past
        # the available bytes when comparing against a longer target.
        if len(b) < largest and any(kind and off + 4 > len(b) for off, kind, _ in rel):
            return compilation_failure('invalid compiler object: truncated COFF relocation operand')
        offsets = tuple(off for off, kind, _ in rel if kind)
        masked_bodies[s] = (_mask_offsets(b, offsets, len(b)), offsets)
    exact_of = _exact_candidates(info, masked_bodies, unpadded)

    # Identical short masked stubs recur under different names and parents.
    # Bound both entry count and payload and keep the sequences in order.
    short_ratio = lru_cache(maxsize=2048)(_similarity)

    def partial_score(rva, s, *, ranking=False):
        # Exact candidates never participated in the similarity ranking, even
        # if a later structural check rejected their identity.
        if s in exact_of.get(rva, ()):
            return 0.0
        size, _, target = info[rva]
        b, offsets = masked_bodies[s]
        length = size if unpadded[s] <= size <= len(b) else len(b)
        if length > 4 * size + 64 or size > 4 * length + 64:
            return 0.0
        # Even a complete match of the shorter sequence cannot reach 30%.
        # Named and positional partials still report their full percentage.
        if ranking and 20 * min(length, size) < 3 * (length + size):
            return 0.0
        mt = _mask_offsets(target, offsets, size)
        score = short_ratio if length + size <= 1024 else _similarity
        return score(b[:length], mt)

    used, pair = set(), {}
    model_ = coff(obj)
    rows_index = map_index(MAP)['rows']
    eh_roles = ('unwind', 'funclet', 'ehhandler')

    @lru_cache(maxsize=None)
    def symbol_root(n_):
        try:
            sec_ = model_.symbols[model_.index(n_)]['section']
        except Exception:
            return None
        return model_.root(sec_) if sec_ > 0 else None

    @lru_cache(maxsize=None)
    def eh_parents(rva):
        meta = rows_index[rva]
        if meta['role'] not in eh_roles:
            return ()
        parents = set()
        if meta.get('parent'):
            parents.add(int(meta['parent'], 16))
        for tok in str(meta.get('parent_rvas') or '').split(';'):
            tok = tok.strip()
            if tok:
                parents.add(int(tok, 16))
        return parents

    @lru_cache(maxsize=1)
    def paired_comdats():
        roots = set()
        for rva, (_, _, s) in pair.items():
            if rows_index[rva]['role'] in eh_roles:
                continue
            root = symbol_root(s)
            if root is not None and model_.sections[root - 1]['characteristics'] & 0x1000:
                roots.add(root)
        return roots

    def assign(rva, s, status, pct):
        pair[rva] = (status, pct, s)
        used.add(s)
        if rows_index[rva]['role'] not in eh_roles:
            paired_comdats.cache_clear()

    # 0) Compiler-generated initializers and terminators (_$E<n>, numbered afresh in every object) pair by position
    #    only, never by name, order or similarity: an initializer by its .CRT$XCU slot against the map object's slot
    #    list (here), a terminator by the atexit operand of a body paired exactly (after step 2). Left unpaired otherwise.
    generated = {s for s in bodies if compiler_local(s)}
    positional = set()
    def pair_by_position(rva, s):
        if rva not in info or rva in pair or s in used or s not in bodies:
            return
        if rows_index[rva]['role'] not in ('initializer', 'terminator'):
            return
        if s in exact_of.get(rva, []):
            assign(rva, s, "MATCH", 100.0)
        else:
            assign(rva, s, "PARTIAL", round(100 * partial_score(rva, s), 1))
        positional.add(rva)
    for rva, s in xcu_initializers(model_, tu).items():
        pair_by_position(rva, s)
    order = sorted(exact_of.items(), key=lambda kv: (rows_index[kv[0]]['role']!='owned',len(kv[1])))
    def same_eh_root(rva, syms):
        parents = eh_parents(rva)
        if not parents:
            return syms
        paired_roots = {symbol_root(pair[p][2]) for p in parents if p in pair} - {None}
        if paired_roots:
            return [n for n in syms if symbol_root(n) in paired_roots]
        # No parent contributes a root, so every paired non-EH COMDAT is
        # foreign. Reuse this set only until the next non-EH assignment.
        foreign_roots = paired_comdats()
        if foreign_roots:
            return [n for n in syms if symbol_root(n) not in foreign_roots]
        return syms
    # 1) Identity before order: a compiled symbol carrying a row's own map name belongs to that row.
    for rva, syms in order:
        names = {info[rva][1]} | set(rows_index[rva].get('accepted_names', ()))
        own = [n for n in same_eh_root(rva, syms) if n in names and n not in used and n not in generated]
        # An alias can supply a missing implementation. It cannot excuse
        # different bytes in the primary definition emitted alongside it.
        primary = info[rva][1]
        if (own and rows_index[rva]['role'] == 'owned' and primary in bodies
                and primary not in syms and primary not in generated and primary not in used
                and map_index(MAP)['names'].get(primary) == {rva}):
            assign(rva, primary, "PARTIAL", round(100 * partial_score(rva, primary), 1))
            continue
        if len(own) == 1:
            assign(rva, own[0], "MATCH", 100.0)
    # 2) Byte-identical candidates left over are told apart by where their references land in retail; order only
    #    breaks ties between candidates whose references cannot be told apart.
    #    gen4 b9_4: a symbol a body paired in step 1 calls or addresses, where retail's operand at that site lands at
    #    another address, lives there (one symbol, one address): it is never paired onto this row by bytes (s05: set<int>
    #    clear onto 0x2B54F9 while collectActiveTeams calls 0x72FE6).
    #    A body byte-identical to exactly one row, and that row to it alone, is placed as surely (s05's branch: the
    #    callers' rows still had placeholder names, so step 1 had not paired them).
    #    Only this file's own functions establish caller targets by bytes. A live select-any COMDAT may still
    #    be a candidate below once the old placeholder is absent, subject to the remaining checks.
    @lru_cache(maxsize=None)
    def own_body(n_):
        root_ = symbol_root(n_)
        return root_ is not None and model_.comdat.get(root_) not in (2, 3, 4, 6)
    norm_names_index = map_index(MAP)['normalized_names']
    EXTRA_ROLES = ('owned', 'comdat', 'icf_fold', 'thunk', 'import_thunk')
    PLACEHOLDER_ = re.compile(r"[Rr]va[0-9A-Fa-f]{6,8}|Bfme|Gen_t_|_0x[0-9A-Fa-f]{6}")   # emission_policy.PLACEHOLDER
    def symbol_kind(n_):
        if n_.startswith('__ehhandler$'):
            return 'ehhandler'
        return 'funclet' if n_.startswith('$L') else 'ordinary'
    def row_kind(rva):
        role_ = rows_index[rva]['role']
        if role_ == 'ehhandler':
            return 'ehhandler'
        return 'funclet' if role_ in ('unwind', 'funclet') else 'ordinary'
    symbol_kinds = {s: symbol_kind(s) for s in bodies}
    @lru_cache(maxsize=None)
    def known_targets(n_):
        return frozenset(a for a in norm_names_index.get(ANON.sub('?A0xHASH', n_), ())
                         if rows_index[a]['role'] in EXTRA_ROLES)
    def known_elsewhere(rva, n_):
        if own_body(n_):
            return False
        known_ = known_targets(n_)
        return bool(known_ and rva not in known_)
    placed = {}
    for r_, syms_ in exact_of.items():
        for n_ in syms_:
            if n_ not in generated and own_body(n_): placed.setdefault(n_, []).append(r_)
    occupants = {r_: [n_ for n_ in syms_ if n_ not in generated] for r_, syms_ in exact_of.items()}
    for r_, (st_, _p, s_) in pair.items():
        if st_ == "MATCH": placed[s_] = [r_]; occupants[r_] = [s_]
    # Repeated sites across masks and phases share only the raw retail word.
    # Each relocation still applies its own kind, addend and symbol evidence.
    operand_at = lru_cache(maxsize=4096)(_retail_operand)
    elsewhere = caller_bound_targets(obj, bodies, placed, info, occupants, operand_at)
    step2_kept = used | {s for s in bodies if own_body(s) and s not in generated}
    step2_live, step2_notes = retained_sections(model_, step2_kept)
    # Rank ambiguous callers only when one callee fits exactly one row
    # and that row has no other byte candidate. This is a tie-breaker,
    # never a substitute for proving the callee and its references.
    unique_callees = {}
    seen_owned, repeated_owned = set(), set()
    for a, candidates in order:
        if rows_index[a]['role'] == 'owned':
            repeated_owned.update(seen_owned.intersection(candidates))
            seen_owned.update(candidates)
        for candidate in candidates:
            if candidate in unique_callees or len(candidates) != 1:
                unique_callees[candidate] = None
            else:
                unique_callees[candidate] = a
    ranked = []
    for position, (rva, syms) in enumerate(order):
        if rva in pair:
            continue
        meta_ = rows_index[rva]
        names_ = {info[rva][1]} | set(meta_.get('accepted_names', ()))
        has_real_name_ = any(n_ and not PLACEHOLDER_.search(n_) for n_ in names_)
        kind = row_kind(rva)
        # A placeholder may be renamed once the old definition disappears.
        # While this object still defines it, a byte-identical unrelated
        # instantiation cannot hide a change to the annotated function.
        if (meta_['role'] == 'owned' and kind == 'ordinary' and not has_real_name_
                and any(n in bodies and n not in generated for n in names_)):
            syms = [n for n in syms if n in names_]
        # Once all possible parents are settled, later assignments can
        # only add foreign roots. Recheck ancestry at selection as usual.
        if kind != 'ordinary' and all(p in pair or p not in info for p in eh_parents(rva)):
            syms = same_eh_root(rva, syms)
        for n in syms:
            if symbol_kinds[n] != kind:
                continue
            if n in elsewhere and rva not in elsewhere[n]:
                continue
            if lands_elsewhere(bodies[n], rva, info[rva][0], elsewhere, operand_at):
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
                ambiguous = (n in repeated_owned and meta_['role'] == 'owned'
                             and kind == 'ordinary' and not has_real_name_)
                score, anchors = reference_agreement(
                    obj, bodies[n], rva, info[rva][0], operand_at,
                    callee_rows=unique_callees if ambiguous else None)
                ranked.append(((-score, -anchors), position, rva, n))
    # Ties between byte-identical $L funclets of one function are broken by their place in the object, the order the
    # linker keeps in retail and the FuncInfo unwind map follows. VC7.1 lists $L symbols highest number first, so the
    # symbol-table order of `syms` pairs them backwards.
    @lru_cache(maxsize=None)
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
            row_parents_ = eh_parents(rva)
            if row_parents_:
                p_sym_ = n_[len('__ehhandler$'):]
                known_p_ = known_targets(p_sym_)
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
        assign(rva, n, "MATCH", 100.0); note_pair(rva, n)
    # 0, continued) Terminators: retail's operand where an exactly paired body registers one (an initializer's atexit
    #    argument, a function's local static). Byte-identical bodies have their relocations at the same offsets.
    for rva, (st, _pct, s) in list(pair.items()):
        if st == "MATCH":
            for target, t in generated_operands(bodies[s], rva, generated):
                pair_by_position(target, t)
    for rva, (size, oldname, _) in info.items():
        if rva not in pair and oldname in bodies and oldname not in used and oldname not in generated:
            sc = partial_score(rva, oldname)
            assign(rva, oldname, "PARTIAL", round(100 * sc, 1))
    # Every paired body has a unique definition. Adding its already reachable
    # root to the same section graph cannot expand the transitive closure.
    if all(symbol_root(s) in step2_live for s in used - step2_kept):
        live_sections, live_notes = step2_live, step2_notes
    else:
        live_sections, live_notes = retained_sections(model_, step2_kept | used)
    def is_live(n_):
        if live_notes:
            return True
        root_ = symbol_root(n_)
        return root_ is not None and root_ in live_sections
    @lru_cache(maxsize=None)
    def member_family(n_):
        # (member, class or template base): '?resize@?$hashtable@...' -> ('resize', 'hashtable'); '??0?$list@...' -> ('?0', 'list')
        m_ = re.match(r'\?(\?_[0-9A-Z]|\?[0-9A-Z]|[A-Za-z_]\w*@)(?:\?\$)?([A-Za-z_]\w*)', n_ or '')
        return (m_.group(1).rstrip('@'), m_.group(2)) if m_ else None
    @lru_cache(maxsize=None)
    def similarity_names(rva):
        meta_ = rows_index[rva]
        names_ = {info[rva][1]} | set(meta_.get('accepted_names', ()))
        real = any(n_ and not PLACEHOLDER_.search(n_) for n_ in names_)
        families = {member_family(n_) for n_ in names_} if real else None
        return names_, families

    def selectable_name_matches(rva, s):
        names_, families = similarity_names(rva)
        if s in names_:
            return True
        role_ = rows_index[rva]['role']
        if role_ in ('initializer', 'terminator'):
            return False
        if families is None:
            return rva in elsewhere.get(s, ()) or role_ != 'owned'
        fam_ = member_family(s)
        return fam_ is not None and fam_ in families

    # Caller targets, mapped selectable definitions and liveness are fixed
    # for this pass. Intersect them before scoring, including for EH symbols.
    open_rows = {}
    for rva in info:
        if rva not in pair:
            open_rows.setdefault(row_kind(rva), set()).add(rva)
    scores = []
    for s in bodies:
        if s in used or s in generated:
            continue
        kind = symbol_kinds[s]
        candidates = open_rows.get(kind)
        if not candidates:
            continue
        if s in elsewhere:
            candidates = candidates & elsewhere[s]
        selectable = not own_body(s)
        if selectable:
            if not candidates or not is_live(s):
                continue
            known = known_targets(s)
            if known:
                candidates = candidates & known
        for rva in candidates:
            if selectable and kind == 'ordinary' and not selectable_name_matches(rva, s):
                continue
            score = partial_score(rva, s, ranking=True)
            if score >= 0.30:
                scores.append((score, rva, s))
    # The full (ratio, RVA, symbol) order resolves all ties. Only the EH
    # parent constraint can change as candidates are consumed in this loop.
    for r, rva, s in sorted(scores, reverse=True):
        if rva not in pair and s not in used and s in same_eh_root(rva, [s]):
            assign(rva, s, "PARTIAL", round(100 * r, 1))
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
def included_headers(job,source):
    tu=source.relative_to(job).as_posix()
    deps=job/'obj'/(tu.replace('/','_')+'.obj.includes.json')
    if deps.exists():
        subject=source.resolve()
        paths=dict.fromkeys(Path(p) for p in json.loads(deps.read_text()) if not p.startswith('!UNRESOLVED! '))
        return [p for p in paths if p.is_file() and p.resolve()!=subject]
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
def external_header_roots():
    roots=[VC, RUNNER/'vendor/stlport', RUNNER/'vendor/stlport-4.6', PILOT/'build/stlport46',RUNNER/'reference/shims/bfmealloc_alloconly',RUNNER/'vendor/dxsdk-aug2005/Include']
    return tuple(root.resolve() for root in roots)

def header_label(job,path):
    return str(path.relative_to(job)) if path.is_relative_to(job) else str(path)
def compiler_receipt_problems(job,tu,obj):
    path=obj.with_suffix(obj.suffix+'.compile.json')
    if not path.exists():return ['no compiler input/object receipt; recompile this TU']
    receipt=json.loads(path.read_text());problems=[]
    if not isinstance(receipt,dict) or not receipt_agrees(obj,receipt.get('headers')):
        return ['compiler include capture differs from receipt']
    if hashlib.sha256((job/tu).read_bytes()).hexdigest()!=receipt['source_sha256']:problems.append('source changed since compilation')
    if hashlib.sha256(obj.read_bytes()).hexdigest()!=receipt['object_sha256']:problems.append('compiled object changed after its receipt')
    for name,digest in receipt['headers'].items():
        p=Path(name)
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=digest:problems.append('header changed since compilation: '+name)
    return problems


def owned_order_inversions(order, sections, selections):
    """Witness each descent between consecutive resolved owned rows, including across gaps."""
    def describe(row, position):
        number, offset = position
        section = sections[number - 1]
        comdat = bool(section['characteristics'] & 0x1000)
        return {'rva': row['rva'], 'symbol': row['symbol'], 'status': row['status'],
                'section': number, 'offset': offset, 'section_name': section['name'],
                'comdat': comdat, 'selection': selections.get(number) if comdat else None}

    return [{'previous': describe(previous, left), 'current': describe(current, right)}
            for (previous, left), (current, right) in zip(order, order[1:]) if left > right]


def _header_violation(text, asm_free, banned_pattern, shortcuts):
    return banned(asm_free, banned_pattern) or any(p.search(lexical_code(text)) for p in shortcuts)


_cached_header_violation = lru_cache(maxsize=512)(_header_violation)


def header_violation(text, asm_free):
    # Re-read each dependency and apply the file-specific assembly policy
    # first. Only reuse a boolean for identical source, mask and patterns.
    # Bound retained text to 24 MiB per process, even for very large inputs.
    nbytes = sys.getsizeof(text) + (0 if text is asm_free else sys.getsizeof(asm_free))
    check = _cached_header_violation if nbytes <= 48 * 1024 else _header_violation
    return check(text, asm_free, BANNED, tuple(p for p, _ in SHORTCUTS))


def judge_tu(job, tu, led):
    with build.pinned_object_layouts():
        return _judge_tu(job, tu, led)


def _judge_tu(job,tu,led):
    if Path(tu).is_absolute() or '..' in Path(tu).parts or not tu.startswith('src/'):
        raise ValueError('invalid TU path')
    source=job/tu
    # Canonical map lives at the revision being judged; land refuses identity edits.
    rr=object_rows(tu);owned=[int(r['rva'],16) for r in rr if r['role']=='owned']
    annotated=[int(x,16) for x in ANNOT.findall(source.read_text())]
    res=pilot_judge_tu(job,tu,led)
    hint=compiler_support.optimization_hint(source.read_text(),object_for(tu).get('flag_profile',''),BASE)
    if hint:res['optimization_hint']=hint
    capture=job/'obj'/(tu.replace('/','_')+'.obj.includes.json')
    if capture.exists():res['gates'].extend('compiler include capture failed: '+x for x in json.loads(capture.read_text()) if x.startswith('!UNRESOLVED! '))
    side=job/'expected'/(tu[4:]+'.json')
    wanted=[r for r in rr if r['role'] in EMITTED]
    if not side.exists() or json.loads(side.read_text()).get('rows')!=wanted:
        res['gates'].append('expected sidecar differs from map identity')
    if annotated!=owned:res['gates'].append('annotations differ from complete ordered map-owned rows')
    # Retain pilot .cpp gates and apply banned/shortcut scans to every shared header too.
    headers=included_headers(job,source)
    local_root=job.resolve();external_roots=None
    for h in headers:
        resolved=h.resolve()
        if not resolved.is_relative_to(local_root):
            if external_roots is None:external_roots=external_header_roots()
            if any(resolved.is_relative_to(root) for root in external_roots):continue
            res['gates'].append('external project header is not carried in the revision: '+str(h))
        text=h.read_text(errors='replace')
        asm_free,_asm_problems=asm_policy.strip_allowed(text,header_label(job,h))
        if header_violation(text, asm_free):
            res['gates'].append('header shortcut/banned construct: '+header_label(job,h))
    meta={int(r['rva'],16):r for r in rr}
    paired={int(r['rva'],16):r['symbol'] for r in res['rows'] if r.get('symbol') and r['status']=='MATCH'}
    obj=job/'obj'/(tu.replace('/','_')+'.obj')
    expected=[];owned_out=[]
    if obj.exists() and not res.get('error') and coff(obj).data != obj.read_bytes():
        res['error'] = 'invalid compiler object: object changed during pairing'
        res['rows'] = [{'rva': r['rva'], 'status': 'COMPILE_ERROR'} for r in res['rows']]
    checker=relocation_checker(job,obj,paired,object_for(tu)) if obj.exists() and not res.get('error') else None
    if checker is not None:
        checker.source_text=source.read_text(errors='replace')
        roots=[(checker.obj.index(symbol),rva,int(meta[rva]['parent'],16) if meta[rva].get('parent') else None)
               for rva,symbol in paired.items()]
        checks=checker.verify_batch(roots)
    for row in res['rows']:
        rva=int(row['rva'],16);m=meta[rva];row['role']=m['role'];row['credited']=False
        span=function_span(MAP,rva);row['code_size']=span['code_size'];row['comparison_size']=span['size'];row['jump_tables']=[r['rva'] for r in span['inline_tables']]
        if row['status']=='MATCH' and checker:
            index=checker.obj.index(row['symbol'])
            check=checks[rva]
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
            if m['role']=='owned' and check.get('hold'):row.update(status='REFERENCE_HOLD',why=check['why'])
        (owned_out if m['role']=='owned' else expected).append(row)
    for row in owned_out:
        row['credited']=row['status']=='MATCH'
        if row['credited']:row['proof']='proven' if row.get('relocation_check',{}).get('status')=='MATCH' else 'unproven'
    res['rows']=owned_out;res['expected']=expected;res['functions']=len(owned)
    res['raw_owned_matches']=sum(r['status']=='MATCH' for r in owned_out)
    if checker_hash()!=IMPORTED_CHECKER:res['gates'].append('CHECKER_CHANGED: re-run this judge')
    blockers=list(res['gates'])
    if obj.exists():blockers.extend(compiler_receipt_problems(job,tu,obj))
    blockers.extend(x['rva']+' owned references '+x['relocation_check']['status']+': '+x['relocation_check'].get('why','') for x in owned_out if x.get('relocation_check',{}).get('status','MATCH')!='MATCH')
    blockers.extend('%s owned %s'%(x['rva'],x['status']) for x in owned_out if x['status']!='MATCH')
    blockers.extend('%s emitted %s: %s'%(x['rva'],x['status'],x.get('why','')) for x in expected if x['status']!='MATCH')
    if res.get('error'):blockers.append('compile error: '+res['error'])
    if not owned_out:blockers.append('no owned functions to verify')
    order=[]
    res['owned_order_inversions'] = []
    if checker is not None:
        data,sections,symbols=build._object_layout(str(obj))
        positions_by_name = {}
        for symbol in symbols:
            if symbol['section'] > 0:
                positions_by_name.setdefault(symbol['name'], set()).add((symbol['section'],symbol['value']))
        for row in owned_out:
            if row.get('symbol'):
                positions=positions_by_name.get(row['symbol'], ())
                if len(positions)==1:order.append((row,next(iter(positions))))
                else:blockers.append(row['rva']+' has ambiguous/missing COFF position')
        if [v for _,v in order]!=sorted(v for _,v in order):
            blockers.append('compiled owned function order differs from retail RVA order')
            # Only attach section aux records from the exact object whose positions were checked.
            selections = checker.obj.comdat if checker.obj.data == data else {}
            res['owned_order_inversions'] = owned_order_inversions(order, sections, selections)
        paired_symbols={r['symbol'] for r in owned_out+expected if r.get('symbol')}
        extras=sorted(set(code_symbols(obj))-paired_symbols)
        accepted_extras,rejected_extras=classify_extras(checker,paired_symbols,extras)
        if checker.exhausted:
            reason='unit comparison graph exceeds resource bound'
            res['gates'].append(reason)
            blockers.append(reason)
        if rejected_extras:blockers.append(extra_blocker(rejected_extras))
    else:
        extras=[];accepted_extras=[];rejected_extras=[];blockers.append('no compiled object for order verification')
    manifest=job/'config/header_manifest.json'
    draft_by_path=draft_index(job,manifest) if headers and (_batch_doc(manifest) is not None or manifest.exists()) else {}
    draft_dependencies=[]
    for h in headers:
        d=draft_by_path.get(h.resolve())
        if d:
            draft_dependencies.append(d['path'])
            if d.get('placeholder_virtuals') or d.get('field_conflicts'):
                blockers.append('unresolved draft '+d['path']+': '+'; '.join(d.get('needs',[])))
        elif re.search(r'virtual\s+void\s+vfunc_0x|// - unresolved field conflicts',h.read_text(errors='replace')):
            blockers.append('placeholder virtual in '+header_label(job,h))
    res['function_match']=sum(r['credited'] for r in owned_out)
    res['function_match_proven']=sum(r.get('proof')=='proven' for r in owned_out)
    res['function_match_unproven']=sum(r.get('proof')=='unproven' for r in owned_out)
    res['wrong_reference']=sum(r['status']=='WRONG_REFERENCE' for r in owned_out)
    res['reference_hold']=sum(r['status']=='REFERENCE_HOLD' for r in owned_out)
    res['owned_order']=[{'rva':hex(int(row['rva'],16)),'section':b[0],'offset':b[1]} for row,b in order]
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
    if res['object_verified']:record_replay(job,tu,rr,res)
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

def record_replay(job,tu,rows,result):
    import fcntl,hashlib
    first=min(int(r['rva'],16) for r in rows if r['role']=='owned')
    last=max(int(r['rva'],16) for r in rows if r['role']=='owned')
    last_end=max(int(r['rva'],16)+function_span(MAP,int(r['rva'],16))['size'] for r in rows if r['role']=='owned')
    obj=job/'obj'/(tu.replace('/','_')+'.obj')
    content=hashlib.sha256(obj.read_bytes()).hexdigest()
    doc=_batch_doc(job/'config/symbols.json')
    symbols_sha=doc[1].hex() if doc is not None else (hashlib.sha256((job/'config/symbols.json').read_bytes()).hexdigest() if (job/'config/symbols.json').exists() else 'none')
    record={'object_id':object_for(tu)['object_id'],'tu':tu,'first_rva':'0x%08X'%first,'last_rva':'0x%08X'%last,'end_rva':'0x%08X'%last_end,'evidence_class':('R' if extent_evidence(tu)['boundary_eligible'] else 'V'),'snapshot':MAP['snapshot'],'source_sha256':hashlib.sha256((job/tu).read_bytes()).hexdigest(),'object_sha256':content,'headers_sha256':hashlib.sha256(json.dumps({header_label(job,h):hashlib.sha256(h.read_bytes()).hexdigest() for h in included_headers(job,job/tu)},sort_keys=True).encode()).hexdigest(),'compiler_sha256':hashlib.sha256(Path(CL).read_bytes()).hexdigest(),'expected_sha256':hashlib.sha256((job/'expected'/(tu[4:]+'.json')).read_bytes()).hexdigest(),'symbols_sha256':symbols_sha,'checker_sha256':IMPORTED_FULL,'retail_sha256':retail_pe().sha256}
    record.update(complete_file='unproven',complete_file_reason='assigned-row rebuild proof; complete original TU extent is not established',boundary_eligible=str(int(extent_evidence(tu)['boundary_eligible'])),boundary_reason=extent_evidence(tu)['reason'],previous_evidence_class='')
    path=PILOT/'replay_evidence.csv'
    with path.open('a+',newline='') as f:
        fcntl.flock(f,fcntl.LOCK_EX);f.seek(0)
        existing=list(csv.DictReader(f));f.seek(0,2)
        for old in existing:
            if any(o.get('tu')==old.get('tu') for o in MAP['objects']):
                extent=extent_evidence(old['tu']);old['boundary_eligible']=str(int(extent['boundary_eligible']));old['boundary_reason']=extent['reason']
                if not extent['boundary_eligible'] and old.get('evidence_class')=='R':
                    old['previous_evidence_class']='R';old['evidence_class']='V'
        writer=csv.DictWriter(f,fieldnames=list(record))
        f.seek(0);old_header=next(csv.reader(f),[])
        if old_header!=list(record):
            f.seek(0);f.truncate();writer.writeheader()
            for old in existing:writer.writerow({k:old.get(k,'not-recorded-prepass4') for k in record})
        f.seek(0,2)
        if not any(all(r.get(k)==v for k,v in record.items()) for r in existing):writer.writerow(record)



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


def judge_workers(task_count):
    try:count=int(os.environ.get('JUDGE_WORKERS','12'))
    except ValueError:raise ValueError('JUDGE_WORKERS must be a positive integer')
    if count<1:raise ValueError('JUDGE_WORKERS must be a positive integer')
    return min(count,max(1,task_count))

def _cached_source_bytes(view, tu):
    if view is None:
        return b''
    cache = getattr(view, '_bytes', None)
    tree = getattr(view, 'tree', None)
    if isinstance(cache, dict) and isinstance(tree, dict):
        meta = tree.get(tu)
        data = cache.get(meta[1], b'') if meta and len(meta) >= 2 else b''
    else:
        read = getattr(view, 'read', None)
        data = read(tu) if callable(read) else b''
        if not isinstance(data, (bytes, bytearray)):
            return b''
    return data[3:] if data.startswith(b'\xef\xbb\xbf') else data

def _has_directive(raw, marker):
    return marker in raw and any(line.rstrip(b' \t') == marker for line in raw.splitlines())

def _tu_work_weight(tu, view=None, map_idx=None):
    raw = _cached_source_bytes(view, tu)
    row_count = 0
    if map_idx is not None:
        matches = map_idx['objects'].get(tu, ())
        if len(matches) == 1:
            row_count = len(map_idx['by_object'].get(matches[0]['object_id'], ()))
    dx = _has_directive(raw, b'// dxsdk')
    psdk = not dx and (_has_directive(raw, b'// psdk') or _has_directive(raw, b'// platformsdk'))
    stl = tu.lower().endswith('.cpp') and not _has_directive(raw, b'// msvcstl')
    return (
        (2400 if dx else 1000 if psdk else 0)
        + (400 if stl else 0)
        + raw.count(b'#include') * 80
        + (len(raw) >> 5)
        + row_count * 8
    )

def schedule_misses(misses, view=None, map_doc=None):
    """Order (original_index, tu) pairs largest-first from already-loaded inputs."""
    map_idx = None
    if isinstance(map_doc, dict) and 'objects' in map_doc and 'rows' in map_doc and 'map_index' in globals():
        map_idx = map_index(map_doc)
    items = list(enumerate(misses))
    weights = [_tu_work_weight(tu, view, map_idx) for _, tu in items]
    items.sort(key=lambda item: (-weights[item[0]], item[0]))
    return items

def dispatch_misses(misses, workers, *, view=None, map_doc=None, worker=None, pool_factory=None):
    """Run missed TUs dynamically largest-first within WORKERS and preserve original order."""
    if worker is None:
        worker = judge_file
    if workers <= 1 or len(misses) <= 1:
        return [worker(tu) for tu in misses]
    ordered = iter(schedule_misses(misses, view, map_doc))
    if pool_factory is None:
        import multiprocessing
        def pool_factory(max_workers):
            return concurrent.futures.ProcessPoolExecutor(
                max_workers=max_workers, mp_context=multiprocessing.get_context('fork')
            )
    completed = {}
    failures = {}
    in_flight = {}
    with pool_factory(workers) as pool:
        for _ in range(min(workers, len(misses))):
            orig_idx, tu = next(ordered)
            in_flight[pool.submit(worker, tu)] = orig_idx
        while in_flight:
            done, _ = concurrent.futures.wait(in_flight, return_when=concurrent.futures.FIRST_COMPLETED)
            for future in done:
                orig_idx = in_flight.pop(future)
                if future.exception() is not None:
                    failures[orig_idx] = future
                else:
                    completed[orig_idx] = future.result()
            if not failures:
                while len(in_flight) < workers:
                    nxt = next(ordered, None)
                    if nxt is None:
                        break
                    orig_idx, tu = nxt
                    in_flight[pool.submit(worker, tu)] = orig_idx
    if failures:
        failures[min(failures)].result()
    return [completed[i] for i in range(len(misses))]

def cache_enabled(no_cache=False):
    return not no_cache and os.environ.get('JUDGE_CACHE','1').lower() not in ('0','off','false','no')

def cache_context(source,settings=None,walk=namespace):
    # The default walks from scratch. Each LookupPass shares walks across settings groups.
    flags,env,roots=compile_settings(source) if settings is None else settings
    base=compiler_base(source)
    tools=[Path(CL),VC/'Vc7/bin/c1.dll',VC/'Vc7/bin/c1xx.dll',VC/'Vc7/bin/c2.dll',VC/'Common7/IDE/mspdb71.dll',Path(WINE)]
    return {'checker':IMPORTED_CHECKER,'retail':tool_digest(HOME/'bfme2-runner/repo/baselines/bfme2/workshop-vanilla-1.06/files/game.dat'),
            'compiler':{str(p):tool_digest(p) for p in tools if p.is_file()},'base_flags':base,
            'source_flags':flags,
            'compile_paths':'relative-source-and-project-include-v1','compiler_contract':compilation_contract(flags,env,base),
            'environment':{k:env.get(k,'') for k in _ENV_KEYS},
            'external_roots':[str(p) for p in roots],'external_namespace':walk(roots)}

_WORK_JOB=None
_WORK_LED=None
_WORK_VIEW=None
_WORK_REQUESTS={}
_WORK_USE_CACHE=False
_WORK_IDENTITY={}
_WORK_WINE_PREFIXES=()
_WORK_BATCH_CONFIG=None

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
    if _WORK_USE_CACHE:
        if checker_hash()!=IMPORTED_CHECKER:raise RuntimeError('CHECKER_CHANGED: re-run judge')
        cache=ResultCache(PILOT/'result_cache')
        try:key,why=cache.store(_WORK_VIEW,_WORK_REQUESTS[tu],_WORK_JOB,tu,result,batch_controls=_WORK_BATCH_CONFIG)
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

def prepare_job(sha,job,needs_ledger,*,batch_view=None):
    with setup_permit(needs_ledger) as permit:
        export(sha,job)
        loaded=ledger(job,batch_view=batch_view) if needs_ledger else None
    return loaded,permit.wait_s

def run_stats(results,misses,prepare_wait,lookup_s):
    return {'cache_hits':sum(bool(r.get('cache_hit')) for r in results),'cache_misses':len(misses),'prepare_permit_wait_s':prepare_wait,'host_slots':host_slots(),'host_permit_wait_s':round(sum(r.get('host_permit_wait_s',0) for r in results if not r.get('cache_hit')),4),'cache_lookup_s':round(lookup_s,4),'workers':judge_workers(len(misses)) if misses else 0}

def log_run(summary,results):
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open('a') as log:log.write(json.dumps({'t':time.time(),**summary,'per_tu':[{'tu':r['tu'],'functions':r['functions'],'compile_s':r['compile_s'],'cache_hit':r['cache_hit']} for r in results]})+'\n')


def main(argv):
    global _WORK_JOB,_WORK_LED,_WORK_VIEW,_WORK_REQUESTS,_WORK_USE_CACHE,_WORK_IDENTITY,_WORK_WINE_PREFIXES,_WORK_BATCH_CONFIG
    _WORK_WINE_PREFIXES=()
    _WORK_BATCH_CONFIG=None
    asm_policy.clear_frozen()
    diff=None;as_json=False;args=[];keep_job=False;no_cache=False;cache_only=False;all_files=False;raw_wine_prefixes=[]
    i=0
    while i<len(argv):
        if argv[i]=='--diff':diff=argv[i+1];i+=2;continue
        if argv[i]=='--wine-prefix':
            if i+1>=len(argv):print('judge.py: --wine-prefix requires a directory',file=sys.stderr);return 2
            raw_wine_prefixes.append(argv[i+1]);i+=2;continue
        if argv[i].startswith('--wine-prefix='):
            raw_wine_prefixes.append(argv[i].split('=',1)[1]);i+=1;continue
        if argv[i]=='--keep-job':keep_job=True;i+=1;continue
        if argv[i]=='--json':as_json=True;i+=1;continue
        if argv[i]=='--cache-only':cache_only=True;i+=1;continue
        if argv[i]=='--no-cache':no_cache=True;i+=1;continue
        if argv[i]=='--all':all_files=True;i+=1;continue
        args.append(argv[i]);i+=1
    if not args:print(__doc__);return 2
    # An empty file list is a caller's bug (a branch already landed, a filter that matched nothing), never a request
    # for the whole tree: that takes --all, and --all with files is ambiguous.
    if (len(args)==1)!=all_files:print('judge.py: '+('no files given; pass --all to check every file' if len(args)==1 else '--all takes no file list'),file=sys.stderr);return 2
    if raw_wine_prefixes:
        if os.environ.get('PILOT_REMOTE')=='1':
            print('judge.py: --wine-prefix is supported only for local runs',file=sys.stderr);return 2
        try:wine_prefixes=validate_wine_prefixes(raw_wine_prefixes)
        except ValueError as error:print('judge.py: '+str(error),file=sys.stderr);return 2
    else:wine_prefixes=()
    if checker_hash()!=IMPORTED_CHECKER:raise RuntimeError('CHECKER_CHANGED: re-run judge')
    verify_demangler()
    rev,tus=args[0],args[1:];start=time.perf_counter();view=GitInputs(BARE,rev)
    view.canonical()
    if not tus:tus=sorted(p for p in view.tree if p.startswith('src/') and Path(p).suffix.lower() in ('.cpp','.c'))
    use_cache=cache_enabled(no_cache) and diff is None
    cache=ResultCache(PILOT/'result_cache');found={};requests={};misses=[];reasons={}
    lookup_start=time.perf_counter();contexts={};context_sources={}
    view.prefetch(tus)
    checks=LookupPass()
    with _SettingsPhase():
        for tu in tus:
            source=effective_source(tu,view.read(tu).decode('utf-8-sig',errors='replace')) if use_cache else None
            try:
                if use_cache:
                    prefix=select_wine_prefix(tu,wine_prefixes)
                    settings=compile_settings(source,wine_prefix=prefix)
                    flags,environment,roots=settings
                    group=(tuple(compiler_base(source)),tuple(flags),tuple(environment.get(k,'') for k in _ENV_KEYS),tuple(map(str,roots)))
                    if group not in contexts:
                        contexts[group]=cache_context(source,settings,walk=checks.namespace)
                        context_sources[group]=(source,prefix)
                    request=view.request(tu,contexts[group])
                else:request=None
            except (OSError,ValueError):request=None
            requests[tu]=request
            hit,why=cache.lookup(view,request,checks=checks) if use_cache else (None,'result cache bypassed')
            if hit is not None and 'identity' in hit:found[tu]=hit
            else:misses.append(tu);reasons[tu]=why
    # Recheck each distinct compiler/include environment after the batch so a new shadowing file
    # cannot slip in between the first and last TU lookup. Actual external dependency bytes are checked too.
    # Discard both the namespace walks and the external content digests before rechecking hits.
    checks=LookupPass()
    if wine_prefixes and contexts:
        try:
            if validate_wine_prefixes(raw_wine_prefixes)!=wine_prefixes:
                raise RuntimeError('CHECKER_CHANGED: wine prefix environment changed; retry judge')
        except ValueError as error:
            raise RuntimeError('CHECKER_CHANGED: wine prefix environment changed; retry judge') from error
    with _SettingsPhase():
        for group,context in contexts.items():
            source,prefix=context_sources[group]
            settings=compile_settings(source,wine_prefix=prefix) if prefix is not None else None
            if cache_context(source,settings,walk=checks.namespace)!=context:
                raise RuntimeError('CHECKER_CHANGED: compiler/include environment changed; retry judge')
    # Only this loop can see the tentative hits. Keep one only if the same
    # entry is still preferred and every byte and dependency revalidates.
    for tu in list(found):
        key=found[tu].get('cache_key')
        if key and cache._confirm_latest(view,requests[tu],key,checks):
            continue
        hit,why=cache.lookup(view,requests[tu],checks=checks)
        if hit is None:found.pop(tu);misses.append(tu);reasons[tu]=why
        else:found[tu]=hit
    del checks
    lookup_s=time.perf_counter()-lookup_start
    if cache_only:
        if checker_hash()!=IMPORTED_CHECKER:raise RuntimeError('CHECKER_CHANGED: re-run judge')
        resolve_batch_extras(found)
        print(json.dumps({'summary':{'rev':rev,'sha':view.sha,'tus':len(tus),'cache_hits':len(found),'wall_s':round(time.perf_counter()-start,4)},'results':[found[t] for t in tus if t in found],'cache_misses':misses}));return 0
    remote_rc=remote_judge(argv,misses,cache_only,keep_job or bool(wine_prefixes),diff)
    if remote_rc is not None:return remote_rc
    job=None;led=None;prepare_wait=0;batch_cfg=None
    try:
        if misses or keep_job or diff:
            job=PILOT/'jobs'/uuid.uuid4().hex[:10];job.mkdir(parents=True)
            workers=judge_workers(len(misses)) if misses or diff else 0
            if all_files and sys.platform.startswith('linux') and misses and workers>1:
                led,prepare_wait=prepare_job(view.sha,job,True,batch_view=view)
                batch_cfg=_WORK_BATCH_CONFIG
            else:
                led,prepare_wait=prepare_job(view.sha,job,bool(misses or diff))
            if misses or diff:
                symbols_sha=batch_cfg['files']['config/symbols.json'][2] if batch_cfg is not None else digest_file(job/'config/symbols.json')
                _WORK_IDENTITY={'map_snapshot':MAP['snapshot'],'symbols_sha256':symbols_sha,'checker_sha256':IMPORTED_FULL,'verdict_sha256':IMPORTED_CHECKER}
                _WORK_JOB=job;_WORK_LED=led;_WORK_VIEW=view;_WORK_REQUESTS=requests;_WORK_USE_CACHE=use_cache;_WORK_WINE_PREFIXES=wine_prefixes
                if workers>1:
                    # Outside the frozen batch, prime the byte comparison cache
                    # as a best effort. Stores still verify each staged file.
                    if batch_cfg is None and _WORK_USE_CACHE and len(misses)>workers:
                        try:prime_store(view,job)
                        except (OSError,ValueError):pass
                    try:
                        for result in dispatch_misses(misses,workers,view=view,map_doc=MAP):found[result['tu']]=result
                    finally:
                        _WORK_BATCH_CONFIG=None
                        asm_policy.clear_frozen()
                    # This detects persistent changes before returning results.
                    # Stored entries already bind the documents consumed by the workers.
                    if batch_cfg is not None:
                        try:_verify_batch(batch_cfg,job)
                        except (OSError,ValueError) as error:
                            raise RuntimeError('CHECKER_CHANGED: staged config changed during batch: '+str(error)) from error
                else:
                    for tu in misses:
                        result=judge_file(tu);found[result['tu']]=result
            if keep_job:
                for tu in tus:
                    if found[tu].get('cache_hit'):cache.materialize(found[tu],job,tu)
        resolve_batch_extras(found)
        results=[found[tu] for tu in tus]
        if checker_hash()!=IMPORTED_CHECKER:raise RuntimeError('CHECKER_CHANGED: re-run judge')
        if diff:show_diff(job,results,diff,led);return 0
        identity=results[0]['identity'] if results else _WORK_IDENTITY
        total={'MATCH':0,'MISNAMED':0,'PARTIAL':0,'MISSING':0,'COMPILE_ERROR':0,'UNKNOWN_RVA':0,'REFERENCE_HOLD':0}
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
        if as_json:print(json.dumps({'summary':summary,'results':results}));return 0
        for result in results:
            print('== %s: Function MATCH %d/%d (references proven %d, unproven %d; %d wrong references, %d held for reference review) Object VERIFIED %s%s'%(result['tu'],result['function_match'],result['functions'],result.get('function_match_proven',0),result.get('function_match_unproven',0),result.get('wrong_reference',0),result.get('reference_hold',0),result['object_verified'],' [cache]' if result.get('cache_hit') else ''))
            for why in result['verification_blockers']:print('   NOT VERIFIED: '+why)
            for extra in result['accepted_extras']:print('   '+extra['classification']+': '+extra['symbol'])
        print('SUMMARY '+json.dumps(summary));return 0
    finally:
        _WORK_BATCH_CONFIG=None
        asm_policy.clear_frozen()
        _WORK_WINE_PREFIXES=()
        if job is not None and not keep_job:shutil.rmtree(job,ignore_errors=True)


if __name__ == "__main__":
    try:sys.exit(main(sys.argv[1:]))
    except RuntimeError as error:
        if 'CHECKER_CHANGED' in str(error):print(str(error),file=sys.stderr);sys.exit(75)
        raise
