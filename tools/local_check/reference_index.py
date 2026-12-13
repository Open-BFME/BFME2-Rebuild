"""Static navigation for a single revision. The caller supplies its map and symbols.

Indexed addresses are integer RVAs. Source evidence retains its original spelling.
Calls are instruction sites, slots are zero-based within each listed table.
Neither a decoded call nor a pointer establishes reachability, a unique C++
identity or a judge verdict.
"""
from collections import defaultdict
import ctypes
import hashlib
from importlib.metadata import PackageNotFoundError, version
import json
from operator import itemgetter
from pathlib import Path
import re
import sqlite3
import struct
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.gates.git_objects import Git
from tools.local_check.navigator_lookup import (
    _CALL_RELATIONS, _PEER_COLUMNS, _VTABLE_SELECT, _format_slot, lookup_references as lookup,
)


# baseline/README.md, version 1.06. A map snapshot is a different digest.
RETAIL_SHA256 = "f008b587570bad693981dc7218588c81d192a1e064b0f7f861539c51156a7640"
# tools/judge/relocation_proof.py CODE_ROLES, without importing the judge.
CODE_ROLES = {"owned", "comdat", "icf_fold", "unwind", "funclet", "ehhandler",
              "initializer", "terminator", "thunk", "import_thunk"}

_IDENT_RE = re.compile(r"[A-Za-z_]\w*", re.ASCII)
_QUAL_RE = re.compile(r"[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*", re.ASCII)
_VFTABLE_RE = re.compile(r"::`vftable'.*$")
_TEMPLATE_RE = re.compile(r"<[^<>]*>")
_ABUT_RE = re.compile(r"\?:deleting-dtor at slot (\d+) \(an unreferenced table may abut\)")
_ENDS_RE = re.compile(r"X:ends at next vtable (0x[0-9a-fA-F]+)")
_UNPACK_U32 = struct.Struct("<I").iter_unpack
_UNPACK_ADDR_SIZE = struct.Struct("<QH").unpack_from
_UNPACK_REL32 = struct.Struct("<i").unpack_from


def _retail_blob(repo, revision):
    with Git(repo) as git:
        tree = git.tree_oid(revision)
        oid = git.ledger_oid(tree, "baseline/game.dat")
        _, data = git.read_blob(oid, 64 * 1024 * 1024)
        if data is None:
            raise ValueError("oversized baseline/game.dat")
        return tree, oid, data


class _Image:
    """Read the exact hashed bytes. Exclude section padding and virtual zero-fill."""

    def __init__(self, data):
        self.data = data
        pe, = struct.unpack_from("<I", data, 60)
        signature, machine, count, opt_size = struct.unpack_from("<4sHH12xH", data, pe)
        opt = pe + 24
        magic, self.base = struct.unpack_from("<H26xI", data, opt)
        if (data[:2], signature, machine, magic, self.base) != (
                b"MZ", b"PE\0\0", 0x14c, 0x10b, 0x400000):
            raise ValueError("expected retail i386 PE32")
        self.sections = []
        self._code_sections = []
        self._data_sections = []
        for i in range(count):
            off = opt + opt_size + 40 * i
            size, start, raw_size, raw, flags = struct.unpack_from("<8xIIII12xI", data, off)
            end = start + min(size or raw_size, raw_size)
            if raw_size and raw + raw_size > len(data):
                raise ValueError("truncated retail section")
            executable = bool(flags & 0x20000000)
            self.sections.append((start, end, raw, executable))
            (self._code_sections if executable else self._data_sections).append((start, end, raw))

    def read(self, rva, size, *, code):
        rva_end = rva + size
        for start, end, raw in (self._code_sections if code else self._data_sections):
            if start <= rva < rva_end <= end:
                offset = raw + rva - start
                return self.data[offset:offset + size]
        return None


def _decoders():
    """Optional x86 backends. Stop at the first undecodable instruction."""
    try:
        from iced_x86 import Decoder, Mnemonic, OpKind
    except (ImportError, OSError):
        pass
    else:
        def iced(data, va):
            calls = []
            consumed = indirect = unsupported = 0
            for ins in Decoder(32, data, ip=va):
                if ins.is_invalid:
                    break
                consumed += ins.len
                if ins.mnemonic == Mnemonic.CALL:
                    if ins.op0_kind == OpKind.NEAR_BRANCH32:
                        calls.append((ins.ip, ins.near_branch_target))
                    elif ins.op0_kind in (OpKind.REGISTER, OpKind.MEMORY):
                        indirect += 1
                    else:
                        unsupported += 1
            return consumed, calls, indirect, unsupported
        yield "iced_x86", iced

    try:
        import capstone as cs_mod
        from capstone import Cs, CsError, CS_ARCH_X86, CS_ERR_OK, CS_MODE_32
        from capstone.x86_const import X86_INS_CALL, X86_INS_LCALL, X86_OP_IMM
    except (ImportError, OSError):
        return
    try:
        dis_detail = Cs(CS_ARCH_X86, CS_MODE_32)
        dis_detail.detail = True
    except CsError:
        return

    def capstone_detail(data, va):
        calls = []
        consumed = indirect = unsupported = 0
        for ins in dis_detail.disasm(data, va):
            consumed += ins.size
            if ins.id == X86_INS_LCALL:
                unsupported += 1
            elif ins.id == X86_INS_CALL:
                operand, = ins.operands
                if operand.type != X86_OP_IMM:
                    indirect += 1
                elif ins.imm_size == 4:
                    calls.append((ins.address, operand.imm & 0xffffffff))
                else:
                    unsupported += 1
        return consumed, calls, indirect, unsupported

    cs_lib = getattr(cs_mod, "_cs", None)
    insn_cls = getattr(cs_mod, "_cs_insn", None)
    fast_layout = (
        sys.byteorder == "little"
        and cs_lib is not None
        and insn_cls is not None
        and all(hasattr(cs_lib, fn) for fn in ("cs_disasm", "cs_free", "cs_errno"))
        and all(hasattr(insn_cls, f) for f in ("id", "address", "size"))
        and insn_cls.id.offset == 0 and insn_cls.id.size == 4
        and insn_cls.address.offset == 8 and insn_cls.address.size == 8
        and insn_cls.size.offset == 16 and insn_cls.size.size == 2
        and ctypes.sizeof(insn_cls) % 4 == 0
    )
    if not fast_layout:
        yield "capstone", capstone_detail
        return
    try:
        dis_fast = Cs(CS_ARCH_X86, CS_MODE_32)
        dis_fast.detail = False
    except CsError:
        yield "capstone", capstone_detail
        return

    cs_disasm = cs_lib.cs_disasm
    cs_free = cs_lib.cs_free
    cs_errno = cs_lib.cs_errno
    if not hasattr(dis_fast, "csh"):
        yield "capstone", capstone_detail
        return
    csh = dis_fast.csh
    insn_pointer = ctypes.POINTER(insn_cls)
    stride = ctypes.sizeof(insn_cls)
    uint_stride = stride // 4
    c_char = ctypes.c_char
    cast = ctypes.cast
    c_void_p = ctypes.c_void_p
    unpack_addr_size = _UNPACK_ADDR_SIZE
    unpack_rel32 = _UNPACK_REL32

    def capstone_fast(data, va, _keep=dis_fast):
        if not data:
            return 0, [], 0, 0
        if not isinstance(data, bytes):
            data = bytes(data)
        calls = []
        indirect = unsupported = 0
        all_insn = insn_pointer()
        res = cs_disasm(csh, data, len(data), va, 0, ctypes.byref(all_insn))
        if res <= 0:
            status = cs_errno(csh)
            if status != CS_ERR_OK:
                raise CsError(status)
            return 0, calls, 0, 0
        try:
            buf = (c_char * (res * stride)).from_address(cast(all_insn, c_void_p).value)
            mv = memoryview(buf)
            last_addr, last_size = unpack_addr_size(mv, (res - 1) * stride + 8)
            consumed = (last_addr + last_size) - va
            if 0xe8 in data or 0xff in data or 0x9a in data:
                ids = mv.cast("B").cast("I")[::uint_stride]
                for idx, ins_id in enumerate(ids):
                    if ins_id == X86_INS_CALL:
                        ins_addr, ins_size = unpack_addr_size(mv, idx * stride + 8)
                        pos = ins_addr - va
                        b0 = data[pos]
                        if ins_size == 5 and b0 == 0xe8:
                            rel, = unpack_rel32(data, pos + 1)
                            calls.append((ins_addr, (ins_addr + 5 + rel) & 0xffffffff))
                        elif b0 == 0xff:
                            indirect += 1
                        else:
                            _, sub_calls, sub_ind, sub_unsup = capstone_detail(
                                data[pos:pos + ins_size], ins_addr)
                            calls.extend(sub_calls)
                            indirect += sub_ind
                            unsupported += sub_unsup
                    elif ins_id == X86_INS_LCALL:
                        unsupported += 1
        finally:
            cs_free(all_insn, res)
        return consumed, calls, indirect, unsupported
    yield "capstone", capstone_fast


def _code_rows(image, ledger, stats):
    # Include data and jump tables in overlap detection, never in the decoder.
    spans = [(int(row["rva"], 16), row) for row in ledger["rows"]]
    spans.sort(key=itemgetter(0))
    overlaps = set()
    previous = end = 0
    for start, row in spans:
        if start < end:
            overlaps.add(previous)
            overlaps.add(start)
        row_end = start + row["size"]
        if row_end > end:
            previous, end = start, row_end

    code = {}
    code_roles = CODE_ROLES
    read = image.read
    overlapping = unreadable = 0
    for rva, row in spans:
        if row["role"] not in code_roles:
            continue
        if rva in overlaps:
            overlapping += 1
            continue
        data = read(rva, row["size"], code=True)
        if data is None:
            unreadable += 1
            continue
        code[rva] = (row, data)
    stats["overlapping_rows"] += overlapping
    stats["unreadable_rows"] += unreadable
    return code


def _index_calls(db, image, ledger, code, decode, stats):
    units = {obj["object_id"]: obj["tu"] for obj in ledger.get("objects", [])}
    base = image.base
    code_rows, call_rows = [], []

    def flush():
        if code_rows:
            db.executemany("INSERT INTO ref_code VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", code_rows)
            code_rows.clear()
        if call_rows:
            db.executemany("INSERT INTO ref_call VALUES (?,?,?)", call_rows)
            call_rows.clear()

    indirect_tot = unsupported_tot = partial_tot = discarded_tot = 0
    decoded_tot = unmapped_tot = direct_tot = 0
    for rva, (row, data) in code.items():
        state = "unavailable"
        consumed = indirect = unsupported = unmapped = 0
        data_len = len(data)
        if decode:
            consumed, calls, indirect, unsupported = decode(data, base + rva)
            indirect_tot += indirect
            unsupported_tot += unsupported
            if consumed != data_len:
                # A bad boundary can invalidate even an apparent earlier call.
                state = "partial"
                partial_tot += 1
                discarded_tot += len(calls)
            else:
                state = "decoded"
                decoded_tot += 1
                if calls:
                    sites = [(site - base, rva, dest - base) for site, dest in calls
                             if dest - base in code]
                    unmapped = len(calls) - len(sites)
                    unmapped_tot += unmapped
                    direct_tot += len(sites)
                    if sites:
                        call_rows.extend(sites)
        code_rows.append((rva, row.get("name"), row["role"], units.get(row.get("object")),
                          row.get("name_evidence"), row.get("confidence"), len(row.get("accepted_names", [])),
                          state, consumed, data_len, indirect, unsupported, unmapped))
        if len(code_rows) >= 8192:
            flush()
    flush()
    stats["indirect_calls"] += indirect_tot
    stats["unsupported_calls"] += unsupported_tot
    stats["partial_rows"] += partial_tot
    stats["discarded_calls"] += discarded_tot
    stats["decoded_rows"] += decoded_tot
    stats["unmapped_calls"] += unmapped_tot
    stats["direct_calls"] += direct_tot


def _vtable_keys(symbol):
    """Index raw vtable symbols and unambiguous qualified class suffixes."""
    keys = set()
    raw = symbol.strip()
    if not raw:
        return keys
    keys.add(raw.casefold())
    qualified = ""
    if raw.startswith("??_7") and "@@" in raw:
        body = raw[4:].partition("@@")[0]
        if body.startswith("?$"):
            leaf = body[2:].partition("@")[0]
            if _IDENT_RE.fullmatch(leaf):
                qualified = leaf
        elif "?" not in body and "$" not in body:
            parts = body.split("@")
            if parts and all(_IDENT_RE.fullmatch(p) for p in parts):
                qualified = "::".join(reversed(parts))
    else:
        cleaned = _VFTABLE_RE.sub("", raw)
        while "<" in cleaned:
            stripped = _TEMPLATE_RE.sub("", cleaned)
            if stripped == cleaned:
                break
            cleaned = stripped
        cleaned = cleaned.strip()
        if cleaned.startswith("::"):
            cleaned = cleaned[2:]
        if _QUAL_RE.fullmatch(cleaned):
            qualified = cleaned
    if qualified:
        parts = qualified.casefold().split("::")
        keys.update("::".join(parts[i:]) for i in range(len(parts)))
    return keys


def _bindings(symbols, stats):
    """Keep competing names and extents, including secondary tables for one name."""
    tables = defaultdict(list)
    for name, entries in symbols.get("vtables", {}).items():
        for entry in entries:
            try:
                start = int(entry["rva"], 16)
                count = int(entry["slots"])
                if start < 0 or count <= 0:
                    raise ValueError
            except (KeyError, ValueError, TypeError):
                stats["invalid_bindings"] += 1
                continue
            binding = dict(entry, symbol=name, slots=count, candidates=len(entries))
            listed = (binding.pop("slot_rvas", "") or "").split("|")
            tables[start].append((binding, listed))
    return tables


def _index_slots(db, image, symbols, code, stats):
    tables = _bindings(symbols, stats)
    starts = sorted(tables)
    vtable_rows, slot_rows, key_rows = [], [], []
    base = image.base
    dumps = json.dumps

    for i, start in enumerate(starts):
        candidates = tables[start]
        next_start = starts[i + 1] if i + 1 < len(starts) else None
        bindings = []
        listed = []
        for binding, targets in candidates:
            slots_n = binding["slots"]
            if image.read(start, 4 * slots_n, code=False) is None:
                stats["invalid_bindings"] += 1
                continue
            evidence = binding.get("evidence") or ""
            # The judge also treats these two kinds of extent as open.
            abut = _ABUT_RE.search(evidence)
            ends = _ENDS_RE.findall(evidence)
            if abut:
                binding["uncertain_from"] = int(abut.group(1)) + 1
            elif ends and any(int(end, 16) not in tables for end in ends):
                binding["uncertain_from"] = 0
            if next_start is not None and next_start < start + 4 * slots_n:
                binding["overlap_rva"] = next_start
                binding["uncertain_from"] = min(binding.get("uncertain_from", slots_n),
                                                (next_start - start) // 4)
            stats["open_extents"] += int("uncertain_from" in binding)
            bindings.append(binding)
            parsed = []
            for target_str in targets:
                try:
                    parsed.append(int(target_str, 16))
                except ValueError:
                    parsed.append(None)
            listed.append((slots_n, parsed, len(parsed)))
        if not bindings:
            continue
        ambiguous = len(candidates) > 1 or any(b["candidates"] > 1 for b in bindings)
        stats["vtables"] += 1
        stats["ambiguous_vtables"] += int(ambiguous)
        vtable_rows.append((start, ambiguous, dumps(bindings)))
        for binding in bindings:
            for word in sorted(_vtable_keys(binding["symbol"])):
                key_rows.append((word, start))
        # slot_rvas can be a prefix. Read the entire declared extent from the PE.
        count = max(b["slots"] for b in bindings)
        data = image.read(start, count * 4, code=False)
        rows_added = unlisted = mismatched = unmapped = 0
        if len(listed) == 1:
            _, parsed, plen = listed[0]
            for slot, (va,) in enumerate(_UNPACK_U32(data)):
                target = va - base
                value = parsed[slot] if slot < plen else None
                if value is None:
                    unlisted += 1
                    listed_json = "[null]"
                else:
                    if value != target:
                        mismatched += 1
                    listed_json = f"[{value}]"
                if target not in code:
                    unmapped += 1
                    continue
                slot_rows.append((target, start, slot, listed_json))
                rows_added += 1
        else:
            for slot, (va,) in enumerate(_UNPACK_U32(data)):
                target = va - base
                expected = []
                has_none = has_mismatch = False
                for slots_n, parsed, plen in listed:
                    if slot >= slots_n:
                        continue
                    value = parsed[slot] if slot < plen else None
                    if value is None:
                        has_none = True
                    elif value != target:
                        has_mismatch = True
                    expected.append(value)
                if has_none:
                    unlisted += 1
                if has_mismatch:
                    mismatched += 1
                if target not in code:
                    unmapped += 1
                    continue
                slot_rows.append((target, start, slot, dumps(expected)))
                rows_added += 1
        stats["unlisted_slots"] += unlisted
        stats["mismatched_slots"] += mismatched
        stats["unmapped_slots"] += unmapped
        stats["vtable_slots"] += rows_added

    if vtable_rows:
        db.executemany("INSERT INTO ref_vtable VALUES (?,?,?)", vtable_rows)
    if slot_rows:
        slot_rows.sort()
        db.executemany("INSERT INTO ref_slot VALUES (?,?,?,?)", slot_rows)
    if key_rows:
        db.executemany("INSERT OR IGNORE INTO ref_vtable_key VALUES (?,?)", sorted(set(key_rows)))


def build(db: sqlite3.Connection, repo: Path, revision: str, *, ledger: dict, symbols: dict) -> dict:
    """Replace this index in the caller's transaction. Fail closed on identity drift."""
    if (db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='metadata'").fetchone()
            and db.execute("SELECT 1 FROM metadata LIMIT 1").fetchone()):
        raise ValueError("cannot replace one part of a completed navigator index; rebuild the whole index")
    snapshot = ledger.get("snapshot")
    if not snapshot or snapshot != symbols.get("map_snapshot"):
        raise ValueError("map snapshot disagrees with config/symbols.json")
    if symbols.get("retail_sha256") != RETAIL_SHA256:
        raise ValueError("unexpected retail SHA-256 in config/symbols.json")
    tree, oid, data = _retail_blob(repo, revision)
    digest = hashlib.sha256(data).hexdigest()
    if digest != RETAIL_SHA256:
        raise ValueError("baseline/game.dat SHA-256 mismatch")
    image = _Image(data)
    decoder, decode = next(_decoders(), ("unavailable", None))
    try:
        decoder_version = version(decoder) if decode else None
    except PackageNotFoundError:
        decoder_version = None
    stats = dict(revision=revision, tree=tree, retail_blob=oid, retail_sha256=digest,
                 map_snapshot=snapshot, image_base=image.base, decoder=decoder, decoder_version=decoder_version,
                 call_coverage="partial (linear near32 calls to exact code entries)" if decode else
                               "unavailable (install iced-x86 or capstone)",
                 slot_coverage="partial (listed tables, retail pointers to exact code entries)",
                 overlapping_rows=0, unreadable_rows=0, decoded_rows=0, partial_rows=0,
                 direct_calls=0, discarded_calls=0, indirect_calls=0, unsupported_calls=0,
                 unmapped_calls=0, invalid_bindings=0, vtables=0, ambiguous_vtables=0, open_extents=0,
                 vtable_slots=0, unlisted_slots=0, mismatched_slots=0, unmapped_slots=0)
    code = _code_rows(image, ledger, stats)
    stats["code_rows"] = len(code)

    # executescript() can implicitly commit the navigator's outstanding writes.
    for name in ("ref_meta", "ref_code", "ref_call", "ref_vtable", "ref_slot", "ref_vtable_key"):
        db.execute(f"DROP TABLE IF EXISTS {name}")
    db.execute("CREATE TABLE ref_meta(metrics TEXT)")
    db.execute("""CREATE TABLE ref_code(rva INTEGER PRIMARY KEY, name TEXT, role TEXT, tu TEXT,
                  name_evidence TEXT, confidence TEXT, accepted_name_count INTEGER, decode TEXT,
                  decoded_bytes INTEGER, size INTEGER, indirect_calls INTEGER,
                  unsupported_calls INTEGER, unmapped_calls INTEGER)""")
    db.execute("CREATE TABLE ref_call(site_rva INTEGER PRIMARY KEY, caller_rva INTEGER, callee_rva INTEGER)")
    db.execute("CREATE TABLE ref_vtable(vtable_rva INTEGER PRIMARY KEY, ambiguous INTEGER, bindings TEXT)")
    db.execute("""CREATE TABLE ref_slot(target_rva INTEGER, vtable_rva INTEGER, slot INTEGER, listed TEXT,
                  PRIMARY KEY(target_rva, vtable_rva, slot)) WITHOUT ROWID""")
    db.execute("""CREATE TABLE ref_vtable_key(word TEXT, vtable_rva INTEGER,
                  PRIMARY KEY(word, vtable_rva)) WITHOUT ROWID""")
    _index_calls(db, image, ledger, code, decode, stats)
    _index_slots(db, image, symbols, code, stats)
    db.execute("CREATE INDEX ref_incoming ON ref_call(callee_rva, site_rva, caller_rva)")
    db.execute("CREATE INDEX ref_outgoing ON ref_call(caller_rva, site_rva, callee_rva)")
    db.execute("CREATE INDEX ref_call_edge ON ref_call(caller_rva, callee_rva)")
    db.execute("CREATE INDEX ref_slot_by_vtable ON ref_slot(vtable_rva, slot, target_rva)")
    db.execute("INSERT INTO ref_meta VALUES (?)", (json.dumps(stats),))
    return stats


def _append_capped(groups: dict, trunc: set, key: int, row: tuple, limit: int) -> None:
    group = groups.get(key)
    if group is None:
        if limit:
            groups[key] = [row]
        else:
            trunc.add(key)
    elif len(group) < limit:
        group.append(row)
    else:
        trunc.add(key)


def preload(db: sqlite3.Connection, rvas, limit: int = 30, *, coverage: dict | None = None):
    """Bulk-preload reference views for rvas with exact lookup() parity."""
    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a non-negative integer")
    wanted = rvas if isinstance(rvas, (set, frozenset, dict)) else set(rvas)
    cur = db.cursor()
    cur.row_factory = None
    try:
        if coverage is None:
            coverage = json.loads(cur.execute("SELECT metrics FROM ref_meta").fetchone()[0])
        cur.execute("SELECT * FROM ref_code")
        ref_cols = tuple(c[0] for c in cur.description)
        rva_idx = ref_cols.index("rva")
        decode_idx = ref_cols.index("decode")
        peer_indices = tuple(ref_cols.index(c) for c in _PEER_COLUMNS)
        ref_code = {row[rva_idx]: row for row in cur if row[rva_idx] is not None}

        cur.execute("SELECT * FROM ref_call ORDER BY site_rva")
        call_cols = tuple(c[0] for c in cur.description)
        call_peer_cols = (*call_cols, *_PEER_COLUMNS)
        rel_groups = {key: {} for key, _, _ in _CALL_RELATIONS}
        rel_trunc = {key: set() for key, _, _ in _CALL_RELATIONS}
        rel_specs = tuple(
            (call_cols.index(match), call_cols.index(peer), rel_groups[key], rel_trunc[key])
            for key, match, peer in _CALL_RELATIONS
        )
        for row in cur:
            for match_idx, peer_idx, groups, trunc in rel_specs:
                key_rva, peer_rva = row[match_idx], row[peer_idx]
                if key_rva in wanted and peer_rva in ref_code:
                    _append_capped(groups, trunc, key_rva, row, limit)

        loads = json.loads
        vtables = {
            vrva: (bool(amb), loads(bjson))
            for vrva, amb, bjson in cur.execute(f"SELECT {_VTABLE_SELECT} FROM ref_vtable")
            if vrva is not None
        }
        cur.execute("SELECT * FROM ref_slot ORDER BY target_rva, vtable_rva, slot")
        slot_cols = tuple(c[0] for c in cur.description)
        target_idx = slot_cols.index("target_rva")
        vtable_idx = slot_cols.index("vtable_rva")
        slots_by_rva, slots_trunc = {}, set()
        for row in cur:
            tr = row[target_idx]
            if tr in wanted and row[vtable_idx] in vtables:
                _append_capped(slots_by_rva, slots_trunc, tr, row, limit)
    finally:
        cur.close()

    callers_by_rva, callees_by_rva = rel_groups["callers"], rel_groups["callees"]
    callers_trunc, callees_trunc = rel_trunc["callers"], rel_trunc["callees"]
    caller_idx = call_cols.index("caller_rva")
    callee_idx = call_cols.index("callee_rva")
    c_get, e_get, s_get = callers_by_rva.get, callees_by_rva.get, slots_by_rva.get
    peer_cache = {}

    def peer_vals(prva):
        vals = peer_cache.get(prva)
        if vals is None:
            rc = ref_code[prva]
            vals = tuple(rc[i] for i in peer_indices)
            peer_cache[prva] = vals
        return vals

    def get(rva: int) -> dict:
        if rva not in wanted:
            raise KeyError(rva)
        rc = ref_code.get(rva)
        callers = c_get(rva)
        callees = e_get(rva)
        slots = s_get(rva)
        out_slots = []
        if slots:
            for srow in slots:
                amb, vb = vtables[srow[vtable_idx]]
                entry = dict(zip(slot_cols, srow))
                entry["ambiguous"] = amb
                entry["bindings"] = None
                out_slots.append(_format_slot(entry, rva, vb))
        return {
            "rva": rva,
            "row": dict(zip(ref_cols, rc)) if rc is not None else None,
            "coverage": coverage,
            "truncated": {
                "callers": rva in callers_trunc,
                "callees": rva in callees_trunc,
                "vtable_slots": rva in slots_trunc,
            },
            "row_status": rc[decode_idx] if rc is not None else "not_indexed",
            "callers": [dict(zip(call_peer_cols, c + peer_vals(c[caller_idx]))) for c in callers] if callers else [],
            "callees": [dict(zip(call_peer_cols, c + peer_vals(c[callee_idx]))) for c in callees] if callees else [],
            "vtable_slots": out_slots,
        }

    return get
