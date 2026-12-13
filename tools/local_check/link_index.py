"""SQLite navigation over a complete, receipt-backed checkout's link census.

The nightly census owns resolution. TU requests (undefined, weak, forced) are
not call sites. A reference is an object relocation, including data references
and same-TU uses. A caller RVA identifies a ledger function by name and owner,
never a retail instruction, byte match, or verification result.

Pass a flat obj directory or the root of the selected nightly shards. The
caller owns the connection and transaction, including rollback on failure.
"""
from bisect import bisect_right
from collections import Counter, defaultdict
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import struct
import sys
import tempfile

if __package__:
    from .navigator_lookup import (LIBRARIES, _DETAILS, _format_lookup,
                                   _has_provider_selection, _provider_strength, lookup_link as lookup)
else:
    from navigator_lookup import (LIBRARIES, _DETAILS, _format_lookup,
                                  _has_provider_selection, _provider_strength, lookup_link as lookup)


ROOT = Path(__file__).resolve().parents[2]
LEDGER = "config/map.json"
SHA256 = re.compile(r"[0-9a-f]{64}")
_PROJECT_PREFIX = re.compile(r"(?:^|/)(src|include)(?=/)")
_EXTERNAL_ROOT = re.compile(
    r"/(?:vc7|atlmfc|platformsdk|psdk|sdk|dx|dxsdk[^/]*|stlport[^/]*|microsoft directx sdk[^/]*)/\Z"
    r"|/(?:vendor|microsoft sdks|windows kits)/")
_DRIVE_PREFIX = re.compile(r"[a-zA-Z]:/")
_COFF_HDR = struct.Struct("<HHIII")
_COFF_SYM = struct.Struct("<8sIhHBB")
_COFF_SEC = struct.Struct("<IIIIHHI")
_COFF_REL = struct.Struct("<IIH")
_COFF_U32 = struct.Struct("<I")
_MISSING = object()


def _capture_agrees(capture, headers):
    """Each distinct showIncludes path must be exactly a compiler receipt header."""
    return (isinstance(capture, list) and isinstance(headers, dict)
            and all(isinstance(path, str) and path and "\0" not in path
                    and not path.startswith("!UNRESOLVED! ") for path in capture)
            and set(capture) == headers.keys())


def _readers():
    # Only the build needs the maintained readers. Keep their script-style
    # import paths out of the calling CLI and never import code from the input.
    paths = sys.path[:]
    try:
        sys.path[:0] = [str(ROOT), str(ROOT / "ci/managed-nt2")]
        from ci.nightly import link_census
        from pool_protocol import check_object
        from tools.gates.git_objects import Git, ObjectError
        try:
            from tools.judge.compiler_inputs import capture_agrees
        except ModuleNotFoundError as error:
            if error.name != "tools.judge.compiler_inputs":
                raise
            capture_agrees = _capture_agrees
        # The nightly script imports these under short, process-global names.
        planner = ROOT / "ci/nightly/planner"
        for module in (link_census.coffsym, link_census.resolve):
            if Path(module.__file__).resolve().parent != planner:
                raise ValueError(f"unexpected nightly planner module: {module.__file__}")
        return Git, ObjectError, link_census, check_object, capture_agrees
    finally:
        sys.path[:] = paths


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        seen = set()
        for key, _ in pairs:
            if key in seen:
                raise ValueError(f"duplicate JSON field {key!r}")
            seen.add(key)
    return result


def _record(data, label):
    value = json.loads(data, object_pairs_hook=_unique)
    if not isinstance(value, dict):
        raise ValueError(f"{label}: expected a JSON object")
    return value


def _object_files(root, tus, sha, census):
    expected = {tu.replace("/", "_") + ".obj": tu for tu in tus}
    if not tus or len({n.casefold() for n in expected}) != len(tus):
        raise ValueError("empty or ambiguous Git translation unit set")
    found, receipts, captures, logs, shards = {}, set(), set(), [], []
    for file in root.rglob("*"):
        if file.is_symlink():
            raise ValueError(f"unexpected symlink in object inputs: {file}")
        name = file.name
        if name.lower().endswith(".obj"):
            if name in found or name not in expected:
                raise ValueError(f"duplicate or unrecorded object: {file}")
            found[name] = file
        elif name.lower().endswith(".obj.compile.json"):
            receipts.add(file)
        elif name.lower().endswith(".obj.includes.json"):
            captures.add(file)
        elif name == "judge.jsonl":
            logs.append(file)
        elif name == "shard.json":
            shards.append(file)
    absent = expected.keys() - found.keys()
    if absent:
        raise ValueError(f"missing {len(absent)} objects, first {min(absent)}")
    paired = {p.with_suffix(".obj.compile.json") for p in found.values()}
    if receipts != paired:
        raise ValueError(f"missing or orphan compile receipt: {min(paired ^ receipts)}")
    if captures - {p.with_suffix(".obj.includes.json") for p in found.values()}:
        raise ValueError("orphan include capture")
    if logs:
        # Also enforce the maintained nightly inventory (including its SHA check).
        census.object_set(root)
        if census.source_of(root) != expected:
            raise ValueError("nightly judge coverage differs from Git sources")
    if shards:
        if {p.parent for p in logs} != {p.parent for p in shards}:
            raise ValueError("incomplete nightly shard metadata")
        indices = []
        for file in shards:
            info = _record(file.read_bytes(), file)
            local = census.source_of(file.parent)
            counts = dict(shards=len(shards), files=len(local), compiled=len(local), compile_errors=0)
            if (info.get("sha") != sha or type(info.get("shard")) is not int or not local
                    or any(type(info.get(k)) is not int or info[k] != n for k, n in counts.items())
                    or any(found.get(n) != file.parent / "obj" / n for n in local)):
                raise ValueError(f"foreign or incomplete nightly shard: {file}")
            indices.append(info["shard"])
        if sorted(indices) != list(range(len(shards))):
            raise ValueError("mixed or incomplete nightly shard set")
    return {tu: found[name] for name, tu in expected.items()}, len(shards)


class _HeaderPaths:
    """Index case-insensitive worker paths once per Git namespace."""

    def __init__(self, entries):
        self.folded = {}
        self._resolved = {}
        for path in entries:
            key = path.casefold()
            self.folded[key] = None if key in self.folded else path

    def project(self, path):
        cached = self._resolved.get(path, False)
        if cached is not False:
            return cached
        folded = path.casefold()
        first = _PROJECT_PREFIX.search(folded)
        # SDK and vendor trees have their own Include/ and src/ directories.
        # A vendor component inside a project path cannot exempt that path.
        if not first or _EXTERNAL_ROOT.search(folded, 0, first.start(1)):
            self._resolved[path] = None
            return None
        matches = []
        for prefix in _PROJECT_PREFIX.finditer(folded):
            candidate = folded[prefix.start(1):]
            if candidate in self.folded:
                matches.append(self.folded[candidate])
        if not matches:
            raise ValueError(f"untracked project header: {path}")
        if len(matches) != 1 or matches[0] is None:
            raise ValueError(f"ambiguous project header: {path}")
        match = matches[0]
        self._resolved[path] = match
        return match


def _validate_headers(headers, entries, digest, external, dependencies=None, *,
                      verified_headers=None, prefetch=None):
    if not isinstance(headers, dict):
        raise ValueError("expected receipt header hashes")
    paths = entries if isinstance(entries, _HeaderPaths) else _HeaderPaths(entries)
    if verified_headers is not None and dependencies is None:
        vh_get = verified_headers.get
        unchecked = [(label, want) for label, want in headers.items() if vh_get(label, _MISSING) != want]
        if not unchecked:
            return
    else:
        unchecked = headers.items()
    if prefetch is not None:
        prefetch_paths = []
        for label, want in unchecked:
            if (isinstance(label, str) and isinstance(want, str) and len(want) == 64 and label
                    and "\0" not in label and not label.startswith("!UNRESOLVED! ")):
                path = label.replace("\\", "/")
                if ".." not in path or ".." not in path.split("/"):
                    try:
                        match = paths.project(path)
                    except ValueError:
                        continue
                    if match is not None:
                        prefetch_paths.append(match)
        if prefetch_paths:
            prefetch(prefetch_paths)
    for label, want in unchecked:
        path = label.replace("\\", "/")
        if (not path or "\0" in path or path.startswith("!UNRESOLVED! ")
                or (".." in path and ".." in path.split("/")) or not isinstance(want, str)
                or not SHA256.fullmatch(want)):
            raise ValueError(f"invalid header receipt: {label}")
        # The compiler's job path is private to its worker. Never dereference
        # receipt paths on this host. Compare project paths to the Git blobs.
        match = paths.project(path)
        if match is not None:
            if digest(match) != want:
                raise ValueError(f"stale project header: {match}")
        elif not path.startswith("/") and not _DRIVE_PREFIX.match(path):
            raise ValueError(f"unrecognized relative dependency: {label}")
        elif external.setdefault(path, want) != want:
            raise ValueError(f"conflicting external header hashes: {label}")
        if dependencies is not None:
            dependencies[match or path] = want
        elif verified_headers is not None:
            verified_headers[label] = want


def _check_object(data, check_object):
    digest = check_object(data)
    # The bounds checker uses the extended count, but the nightly reader
    # walks the 16-bit count. The marker is included in the extended count.
    for section in range(_COFF_HDR.unpack_from(data)[1]):
        _, _, rel, _, count, _, flags = _COFF_SEC.unpack_from(data, 36 + section * 40)
        if flags & 0x01000000 and _COFF_U32.unpack_from(data, rel)[0] <= count:
            raise ValueError("invalid COFF relocation overflow count")
    return digest


def _symbols(census, checked, data, tu):
    # The planner only accepts paths. Reuse one private file per batch and
    # never let it reopen an input that can change after receipt validation.
    checked.write_bytes(data)
    try:
        return census.coffsym.obj_symbols(checked)
    except (struct.error, IndexError) as error:
        raise ValueError(f"{tu}: invalid COFF object: {error}") from error


def _verified_input(tu, obj, sha, entries, digest, external, capture_agrees, check_object, retain=None,
                    *, verified=(), verified_headers=None, prefetch=None):
    data = obj.with_suffix(".obj.compile.json").read_bytes()
    receipt = _record(data, obj)
    source_sha = digest(tu)
    if (receipt.get("source_sha256") != source_sha or receipt.get("tu", tu) != tu
            or any(receipt.get(k, sha) != sha for k in ("revision", "commit", "sha"))):
        raise ValueError(f"stale source or wrong translation unit: {tu}")
    for key in ("object_sha256", "compiler_contract"):
        if not isinstance(receipt.get(key), str) or not SHA256.fullmatch(receipt[key]):
            raise ValueError(f"{tu}: invalid {key}")
    dependencies = {} if retain is not None else None
    _validate_headers(receipt.get("headers"), entries, digest, external, dependencies,
                      verified_headers=verified_headers, prefetch=prefetch)
    capture = obj.with_suffix(".obj.includes.json")
    if "include_capture" in receipt:
        if receipt["include_capture"] != "msvc-showIncludes-v1":
            raise ValueError(f"{tu}: unsupported include capture protocol")
        try:
            mode = os.lstat(capture).st_mode
        except OSError:
            raise ValueError(f"{tu}: missing compiler include capture") from None
        if not stat.S_ISREG(mode):
            raise ValueError(f"{tu}: missing compiler include capture")
        cap_bytes = capture.read_bytes()
    else:
        try:
            cap_bytes = capture.read_bytes()
        except FileNotFoundError:
            cap_bytes = None
    if cap_bytes is not None and not capture_agrees(json.loads(cap_bytes), receipt["headers"]):
        raise ValueError(f"{tu}: include capture differs from receipt")
    content = obj.read_bytes()
    # Only a previously bounds-checked COFF digest can avoid another structure
    # walk. Always hash this read, even if the path and receipt are unchanged.
    want = receipt["object_sha256"]
    actual = hashlib.sha256(content).hexdigest() if want in verified else _check_object(content, check_object)
    if actual != want:
        raise ValueError(f"{tu}: object SHA-256 differs from receipt")
    if retain is not None:
        retain.receipt(tu, dependencies, any(k in receipt for k in ("revision", "commit", "sha")))
    row = (tu, source_sha, receipt["object_sha256"], receipt["compiler_contract"], hashlib.sha256(data).hexdigest())
    return row, content


def _inputs(git, revision, root, census, capture_agrees, check_object, retain=None):
    sha = git.run("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode().strip()
    tree = git.tree_oid(sha)
    entries = dict(git.tree(tree, "src", "include", LEDGER, LIBRARIES))

    def blob(path):
        if path not in entries or not entries[path].regular:
            raise ValueError(f"missing or nonregular Git input: {path}")
        _, data = git.read_blob(entries[path].oid, 128 * 1024**2)
        if data is None:
            raise ValueError(f"oversized Git input: {path}")
        return data

    hashes = {}

    def digest(path):
        entry = entries.get(path)
        if entry is None or not entry.regular:
            raise ValueError(f"missing or nonregular Git input: {path}")
        value = hashes.get(entry.oid)
        if value is None:
            value = hashlib.sha256(blob(path)).hexdigest()
            hashes[entry.oid] = value
        return value

    tus = sorted(p for p in entries if p.startswith("src/") and p.lower().endswith((".c", ".cpp")))
    files, shards = _object_files(root, tus, sha, census)
    tu_oids = list(dict.fromkeys(entries[tu].oid for tu in tus if entries[tu].regular))
    blobs = (git.blobs(tu_oids, 128 * 1024**2) if hasattr(git, "blobs")
             else (git.read_blob(oid, 128 * 1024**2) for oid in tu_oids))
    for oid, (_, data) in zip(tu_oids, blobs):
        if data is not None:
            hashes[oid] = hashlib.sha256(data).hexdigest()
    manifest = hashlib.sha256()
    external, sources, items = {}, [], {}
    paths = _HeaderPaths(entries)
    with tempfile.TemporaryDirectory(prefix="link-index-") as tmp:
        checked = Path(tmp) / "checked.obj"
        for tu, path in files.items():
            row, data = _verified_input(tu, path, sha, paths, digest, external, capture_agrees, check_object, retain)
            items[path.name] = _symbols(census, checked, data, tu)
            manifest.update(tu.encode() + b"\0" + bytes.fromhex(row[-1]))
            sources.append(row)
    library_names = {s.strip() for s in blob(LIBRARIES).decode().splitlines() if s.strip() and not s.startswith("#")}
    if not library_names:
        raise ValueError("empty nightly library name set")
    meta = dict(revision=sha, tree=tree, sources=len(tus), shards=shards,
                revision_evidence="shard SHA and receipt contents" if shards else "receipt contents",
                receipts_sha256=manifest.hexdigest(), library_blob=entries[LIBRARIES].oid,
                external_headers_unverified=len(external))
    return files, sources, items, library_names, json.loads(blob(LEDGER)), meta


def _resolve(census, items, libraries):
    # Match link_census.census's basename order and library provider, using
    # the same parsed objects for resolution and per-TU navigation.
    order = sorted(items)
    items["<libraries>"] = dict(lib=True, defs=dict.fromkeys(libraries))
    result = census.resolve.resolve(order + ["<libraries>"], items)
    emitted = result["strong"].keys() | result["comdat"].keys()
    missing = {n: set(paths) for n, paths in result["unresolved"].items() if n not in census.LINKER_KNOWN}
    return emitted, missing, set(result["duplicates"])


def _owner_names(ledger):
    """Use the row's object binding, never its provenance object_id or a global name guess."""
    units = Counter(o.get("tu") for o in ledger["objects"])
    owners = {o["object_id"]: o for o in ledger["objects"]}
    if len(owners) != len(ledger["objects"]):
        raise ValueError("ambiguous ledger object IDs")
    names = defaultdict(dict)
    for row in ledger["rows"]:
        owner = owners.get(row.get("object"), {})
        tu = owner.get("tu")
        if not tu or units[tu] != 1 or owner.get("contradictions"):
            continue
        rva = None
        if row.get("role") in ("owned", "comdat") and not row.get("membership_hypothesis"):
            rva = f"0x{int(row['rva'], 16):08X}"
        for name in {row["name"], *(row.get("accepted_names") or [])}:
            if name:
                names[tu][name] = None if name in names[tu] else rva
    return names


def _references(data, names):
    """Supplement the census with external relocation sites, including local definitions.

    check_object has validated the x86 COFF bounds. The planner's refs map keeps
    only section numbers for undefined and weak symbols. Do not turn all the
    functions in one such section into callers.
    """
    _, count, _, table, size = _COFF_HDR.unpack_from(data)
    strings = table + size * 18
    targets = [None] * size
    starts = defaultdict(dict)
    functions = Counter()
    sym_unpack = _COFF_SYM.unpack_from
    sec_unpack = _COFF_SEC.unpack_from
    rel_iter = _COFF_REL.iter_unpack
    u32_unpack = _COFF_U32.unpack_from
    zero4 = b"\0\0\0\0"
    i = 0
    while i < size:
        raw, value, section, typ, storage, aux = sym_unpack(data, table + i * 18)
        if storage == 2 or storage == 105 or (section > 0 and (typ & 0x20)):
            if raw[:4] == zero4:
                start = strings + u32_unpack(raw, 4)[0]
                name = data[start:data.index(b"\0", start)].decode("latin-1")
            else:
                name = raw.rstrip(b"\0").decode("latin-1")
            if storage == 2 or storage == 105:
                targets[i] = name
            if section > 0 and (typ & 0x20 or storage == 2):
                # An untyped external is a boundary, never evidence of a caller.
                if typ & 0x20:
                    functions[name] += 1
                unique = (typ & 0x20 and storage in (2, 3) and value not in starts[section]
                          and not name.startswith(("$", ".")))
                starts[section][value] = name if unique else None
        i += aux + 1

    rvas = Counter(names.get(name) for name in functions)
    view = memoryview(data)
    for section in range(1, count + 1):
        at = 20 + (section - 1) * 40
        length, _, rel, _, nrel, _, flags = sec_unpack(data, at + 16)
        overflow = bool(flags & 0x01000000)
        if overflow:
            nrel = u32_unpack(data, rel)[0]
        start = 1 if overflow else 0
        if nrel <= start:
            continue
        sec_starts = starts.get(section) if flags & 0x20 else None
        if sec_starts:
            bounds = sorted(sec_starts)
            ends = bounds[1:] + [length]
            callers = [
                (c, names.get(c) if c and functions[c] == 1 and rvas[names.get(c)] == 1 else None)
                for c in (sec_starts[b] for b in bounds)
            ]
        else:
            bounds = None
        for seq, (off, idx, kind) in enumerate(rel_iter(view[rel + 10 * start:rel + 10 * nrel]), start):
            if not kind:
                continue
            target = targets[idx]
            if not target:
                continue
            caller = rva = None
            if bounds and kind in (6, 7, 20):
                j = bisect_right(bounds, off)
                if j and off + 4 <= ends[j - 1]:
                    caller, rva = callers[j - 1]
            yield target, section, seq, off, kind, caller, rva


def _provider_selection(item, d):
    if d[0] and d[4] > 0:
        sec = item["secs"].get(d[4])
        if sec is not None:
            return sec[1]
    return None


_TABLES = {
    "sources": """(id INTEGER PRIMARY KEY, tu TEXT UNIQUE, source_sha256 TEXT,
                   object_sha256 TEXT, compiler_contract TEXT, receipt_sha256 TEXT)""",
    "symbols": """(symbol TEXT PRIMARY KEY, kind TEXT, emitted INTEGER, missing INTEGER,
                   duplicate INTEGER, library INTEGER, linker_known INTEGER, needed INTEGER,
                   caller_count INTEGER, provider_count INTEGER, reference_count INTEGER,
                   mapped_reference_count INTEGER, alias_count INTEGER) WITHOUT ROWID""",
    "callers": """(symbol TEXT, source INTEGER, undefined INTEGER, weak_target TEXT,
                   forced INTEGER, unresolved INTEGER, PRIMARY KEY(symbol, source)) WITHOUT ROWID""",
    "providers": """(symbol TEXT, source INTEGER, kind TEXT, comdat INTEGER, section INTEGER,
                     PRIMARY KEY(symbol, source)) WITHOUT ROWID""",
    "provider_selection": """(symbol TEXT, source INTEGER, selection INTEGER,
                              PRIMARY KEY(symbol, source)) WITHOUT ROWID""",
    "references": """(symbol TEXT, source INTEGER, section INTEGER, ordinal INTEGER,
                      section_offset INTEGER, kind INTEGER, caller_symbol TEXT, caller_rva TEXT,
                      has_rva INTEGER, PRIMARY KEY(symbol, has_rva DESC, source, section, ordinal)) WITHOUT ROWID""",
    "aliases": """(symbol TEXT, source INTEGER, target TEXT,
                   PRIMARY KEY(symbol, source, target)) WITHOUT ROWID""",
}


def build(db: sqlite3.Connection, repo: Path, revision: str, objects: Path, *, retain=None) -> dict:
    """Replace the link tables. Require all Git TUs, even for flat, unsharded inputs.

    Receipt identity is by content. Only a shard set also attests its producing
    commit. Compiler contracts are per TU, and are recorded, not re-audited.
    The optional link_delta collector retains inputs lost by the projections.
    """
    if (db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='metadata'").fetchone()
            and db.execute("SELECT 1 FROM metadata LIMIT 1").fetchone()):
        raise ValueError("cannot replace one part of a completed navigator index; rebuild the whole index")
    Git, ObjectError, census, check_object, capture_agrees = _readers()
    try:
        with Git(repo) as git:
            files, sources, items, libraries, ledger, meta = _inputs(
                git, revision, Path(objects), census, capture_agrees, check_object, retain)
    except ObjectError as error:
        raise ValueError(str(error)) from error
    emitted, missing, duplicates = _resolve(census, items, libraries)
    program = census.program_functions(ledger, emitted)
    owners = _owner_names(ledger)
    if retain is not None:
        retain.ledger(ledger, owners)
    del ledger

    # No executescript, implicit commit, connection pragmas, or global row factory.
    for table, schema in _TABLES.items():
        db.execute(f"CREATE TABLE IF NOT EXISTS link_{table} {schema}")
        db.execute(f"DELETE FROM link_{table}")
    step = 1 if retain is None else retain.source_step
    ids = range(step, (len(sources) + 1) * step, step)
    db.executemany("INSERT INTO link_sources VALUES (?,?,?,?,?,?)",
                   ((i, *row) for i, row in zip(ids, sources)))
    callers, providers, references, mapped, aliases = (Counter() for _ in range(5))
    needed = set(missing)
    symbols = set(libraries)
    for i, (tu, _, obj_sha, _, receipt_sha) in zip(ids, sources):
        path = files[tu]
        item = items.pop(path.name)
        # Recheck the external pair before using these bytes for relocations.
        data = path.read_bytes()
        receipt = path.with_suffix(".obj.compile.json").read_bytes()
        if hashlib.sha256(data).hexdigest() != obj_sha or hashlib.sha256(receipt).hexdigest() != receipt_sha:
            raise ValueError(f"object or receipt changed while indexing: {tu}")
        defs, undefs = item["defs"], set(item["undefs"])
        weak, forced = item["weak"], set(item["include"])
        requested = undefs | weak.keys() | forced
        needed.update(requested - defs.keys() - census.LINKER_KNOWN)
        callers.update(requested)
        providers.update(defs.keys())
        db.executemany("INSERT INTO link_callers VALUES (?,?,?,?,?,?)",
                       ((name, i, name in undefs, weak.get(name), name in forced,
                         path.name in missing.get(name, ())) for name in requested))
        db.executemany("INSERT INTO link_providers VALUES (?,?,?,?,?)",
                       ((name, i, d[1], d[0] and d[4] > 0, d[4]) for name, d in defs.items()))
        db.executemany("INSERT INTO link_provider_selection VALUES (?,?,?)",
                       ((name, i, sel) for name, d in defs.items()
                        if (sel := _provider_selection(item, d)) is not None))
        for name, target in set(item["alt"]):
            db.execute("INSERT INTO link_aliases VALUES (?,?,?)", (name, i, target))
            aliases[name] += 1
            symbols.add(target)
        symbols.update(filter(None, weak.values()))
        rows = []
        for name, section, seq, offset, kind, caller, rva in _references(data, owners.get(tu, {})):
            references[name] += 1
            if rva is not None:
                mapped[name] += 1
            rows.append((name, i, section, seq, offset, kind, caller, rva, rva is not None))
        db.executemany("INSERT INTO link_references VALUES (?,?,?,?,?,?,?,?,?)", rows)
        if retain is not None:
            retain.symbols(i, item, rows)

    if emitted != providers.keys():
        raise ValueError("object details disagree with the nightly census")
    symbols.update(emitted, callers, references, aliases, missing)
    db.executemany("INSERT INTO link_symbols VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (
        (name, census.kind(name), name in emitted, name in missing, name in duplicates,
         name in libraries, name in census.LINKER_KNOWN, name in needed,
         callers[name], providers[name], references[name], mapped[name], aliases[name])
        for name in sorted(symbols)))
    db.execute("""CREATE INDEX IF NOT EXISTS link_caller_rvas ON link_references(caller_rva, symbol)
                  WHERE caller_rva IS NOT NULL""")
    provided = len(needed) - len(missing)
    kinds = Counter(census.kind(name) for name in missing)
    return dict(meta, objects=len(sources), needed=len(needed), missing=len(missing), provided=provided,
                pair=[provided, len(needed)], missing_by_kind=dict(sorted(kinds.items())),
                duplicates=len(duplicates), duplicate_names=sorted(duplicates), program_functions=program,
                symbols=len(symbols), emitted=len(emitted), libraries=len(libraries),
                references=sum(references.values()), mapped_references=sum(mapped.values()))


def preload(db: sqlite3.Connection, symbols, limit: int = 30):
    """Bulk-preload link views for symbols with exact lookup() parity."""
    if type(limit) is not int or limit < 0:
        raise ValueError("expected a nonnegative integer limit")
    wanted = symbols if isinstance(symbols, (set, frozenset, dict)) else set(symbols)
    with closing(db.cursor()) as cursor:
        cursor.row_factory = None
        cursor.execute("SELECT * FROM link_symbols")
        sym_cols = tuple(c[0] for c in cursor.description)
        sym_idx = sym_cols.index("symbol")
        col_pos = {name: i for i, name in enumerate(sym_cols)}
        sym_rows = {}
        if wanted:
            for row in cursor:
                sym = row[sym_idx]
                if sym in wanted:
                    sym_rows[sym] = row

        details = {table: {} for table in _DETAILS}
        sources = None
        for table, (count, fields, order) in _DETAILS.items():
            count_idx = col_pos.get(count)
            if count_idx is None or not limit:
                continue
            need = {sym for sym, row in sym_rows.items() if row[count_idx]}
            if not need:
                continue
            if sources is None:
                sources = {sid: tu for sid, tu in cursor.execute("SELECT id, tu FROM link_sources")
                           if sid is not None}
            with_selection = table == "providers" and _has_provider_selection(cursor)
            if with_selection:
                cursor.execute("""SELECT symbol, source, kind, comdat, section, selection
                                  FROM link_providers LEFT JOIN link_provider_selection USING(symbol, source)
                                  ORDER BY symbol, source""")
            else:
                cursor.execute(f"SELECT symbol, source, {fields} FROM link_{table} ORDER BY symbol, {order}")
            store = details[table]
            store_get = store.get
            keys = ("tu", *(c[0] for c in cursor.description[2:]))
            for row in cursor:
                sym = row[0]
                if sym not in need:
                    continue
                src_id = row[1]
                if src_id not in sources:
                    continue
                group = store_get(sym)
                if group is None or len(group) < limit:
                    entry = dict(zip(keys, (sources[src_id], *row[2:])))
                    if with_selection:
                        entry["strength"] = _provider_strength(entry["kind"], entry["comdat"], entry["selection"])
                    if group is None:
                        store[sym] = [entry]
                    else:
                        group.append(entry)

    def get(symbol: str) -> dict:
        if not isinstance(symbol, str):
            raise ValueError("expected a symbol string")
        if symbol not in wanted:
            raise KeyError(symbol)
        return _format_lookup(symbol, sym_cols, sym_rows.get(symbol), limit,
                              lambda table, _fields, _order: list(details[table].get(symbol, ())))

    return get
