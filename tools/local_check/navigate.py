#!/usr/bin/env python3
r"""Find BFME II functions, source, references and object providers on one commit.

    nav=tools/local_check/navigate.py
    rev=$(git rev-parse HEAD)
    python3 "$nav" --db /tmp/functions.db --rev "$rev" build
    python3 "$nav" --db /tmp/functions.db --rev "$rev" find --limit 6 \
        context:0x003A0776 va:0x007A0776 'symbol:?readSTR@*' name:GameTextTable::readSTR \
        'tu:GameText*' includers:WWMath/Matrix4.h decl:Matrix4x4::Init \
        zh:SegLineRendererClass::Set_Texture callers:0x003A0776 \
        callees:GameTextTable::readSTR vtable:W3DTruckDraw@63 \
        'where:tu:GameText* named:yes'
    printf '{"revision":"%s","query":"%s","limit":6}\n' "$rev" context:0x003A0776 \
        "$rev" decl:GameTextTable::readSTR | python3 "$nav" --db /tmp/functions.db --rev "$rev" serve

    # After committing edits to 1-8 existing src/*.cpp files, reuse that DB in memory.
    python3 "$nav" --db /tmp/functions.db --refresh-from "$rev" --rev HEAD find context:0x003A0776

--refresh-from takes the full indexed commit. The private overlay lasts one
info, find or serve session. Existing regular UTF-8 TUs (up to 8, .c/.cpp) and
up to 16 edited or new headers (up to 1 MiB each), literal include edits,
and non-indexed files qualify. Ordered FUNCTION RVAs must stay the same;
added TUs, deletions, ledger/worklist/retail changes, computed
includes, --checker, status, pending and link are unavailable. Use build for
other changes or for fresh measurement, prepared and object data.

The read-only stream accepts one JSON object per line with revision and query.
Each process serves exactly one pinned snapshot. Keep serve open for repeated lookups.
Query modes
Use lowercase modes. A space after the separator is optional.
  0x<rva>                 exact function start RVA (never auto-subtracts 0x400000)
  context:<rva|sym|name>  function at/covering an RVA, exact symbol or simple name
  va:<0x...>              explicit retail VA >= 0x00400000 (subtracts 0x400000 -> context:)
  symbol:<decorated[*]>   exact case-sensitive ledger spelling or prefix
  name:<Class::Method[*]> simple C++ name (no args/templates/cv), deleting dtor, or stdcall/fastcall
  token:<word[*]>         source/signature token lookup (same index as bare words)
  file:<path[*]>          any tracked source or header path/suffix
  tu:<path[*]>            translation unit (.c/.cpp) path/suffix
  includers:<path[*]>     direct/computed includers and transitive impact of a file/header
  work:<tu>               one TU's actionable targets with callers/callees and same-TU edges
  decl:<name[*]>          lexical header declaration subset (not retail evidence)
  zh:<name[*]>            Zero Hour donor worklist hint only (not retail evidence)
  mentions:<word>         indexed identifier mentions in source and headers
  callers:<fn>            direct decoded callers of <fn>
  callees:<fn>            direct decoded callees of <fn>
  vtable:<name|rva>[@N]   listed vtable slots (and optional decimal slot N)
  where:<clauses>         intersect indexed filters (callers, callees, vtable, symbol, name,
                          token, tu, zh, status, role, owner, size, named) separated by spaces
  link:<exact_sym>        exact case-sensitive COFF linker spelling from --objects
                          (try link:_deflate for C or link:__imp__ExitProcess@4 for an import)
  status:<STATUS>         functions with one measurement status (requires build --state)
  pending:<tu>            non-MATCH owned functions in one TU (requires build --state)

Bare words match tokens (and bare decorated C++/stdcall/fastcall symbols route to symbol:).
A trailing * requests an indexed prefix (2+ ASCII chars), except literal operator* and operator->*
(use oper* for a prefix of all operators). Spaces in operator spellings (operator =, operator new [])
are normalized. Only a unique match gets full details, header candidates and direct includes.
Ambiguity survives limit 1. Rebuild pre-v5 indexes once to update name and declaration keys.
find writes concise hints to stderr on common off-syntax empty queries without changing stdout JSON.
"""
import argparse
from collections import OrderedDict, defaultdict
import json
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import sys
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from msvc_symbol import FASTCALL, MSVC_OPERATORS, STDCALL
from navigator_lookup import lookup_link, lookup_references, vtable_slot_bindings
from navigator_index import (DONOR_WORKLIST, MAX_RESULTS, ROOT, VERSION, create,
                             require, resolve, symbol_name, symbol_search_names)


def address(value):
    return f"0x{value:08X}"


def records(cursor):
    return [dict(item) for item in cursor]


DEFAULT_LIMIT = 12
MAX_DETAIL = 512 * 1024
PROBE_LIMIT = 64
WORK_SCAN_LIMIT, WORK_PEER_LIMIT = 1000, 4
WORK_CALLABLE_ROLES = ("comdat", "icf_fold", "thunk", "initializer", "terminator")
RETAIL_IMAGE_BASE = 0x00400000
FULL_OID = re.compile(r"[0-9a-f]{40}\Z")
RVA = re.compile(r"(?:0x[\da-f]{1,8}|[\da-f]{6,8})", re.I)
KNOWN_MODES = {"file", "tu", "pending", "includers", "decl", "zh", "context", "va",
               "mentions", "link", "status", "symbol", "name", "token",
               "callers", "callees", "vtable", "where", "work"}
DRIVER_FILTERS = {"callers", "callees", "vtable", "symbol", "name", "token", "tu", "zh", "status"}
ATTR_FILTERS = {"role", "owner", "size", "named"}
ALL_FILTERS = DRIVER_FILTERS | ATTR_FILTERS
OPERATOR_CONT = {name.removeprefix("operator").strip() for name in MSVC_OPERATORS.values()}
_ENCODE = json.JSONEncoder(separators=(",", ":"), allow_nan=False, check_circular=False).encode


def _strip_global(term):
    return term[2:] if term.startswith("::") else term


def _ends_with_operator(text):
    return text.endswith("operator") and (
        len(text) == 8 or not (text[-9].isalnum() or text[-9] == "_"))


_OPERATOR_STAR = re.compile(r"(?:^|:)operator(?:->)?\*\Z", re.I)
_PLACEHOLDER = re.compile(r"(?:^|::)~?(?:rva[0-9a-f]{6,8}|vfunc_0x[0-9a-f]+)", re.I)
_OP_NEWDEL_ARR = re.compile(r"\boperator\s+(new|delete)\s*\[\s*\]", re.I)
_OP_NEWDEL = re.compile(r"\boperator\s+(new|delete)\b", re.I)
_OP_PUNCT_SPACE = re.compile(r"\boperator\s+(?=[=!<>&|+\-*/%^~,(\[])", re.I)
_OP_AFTER_NEWDEL = re.compile(r"(?:^|[^\w])operator\s+(?:new|delete)\Z", re.I)


def _normalize_operator_query(raw):
    if "operator" not in raw.casefold():
        return raw
    text = _OP_NEWDEL_ARR.sub(lambda m: f"operator {m.group(1)}[]", raw)
    text = _OP_NEWDEL.sub(lambda m: f"operator {m.group(1)}", text)
    return _OP_PUNCT_SPACE.sub("operator", text)


def _name_prefix(term):
    """A final star in operator* or operator->* spells the operator itself."""
    return term.endswith("*") and not _OPERATOR_STAR.search(term)


def _decorated(term):
    if term.startswith("?") or ("$" in term and "::" not in term):
        return True
    match = STDCALL.fullmatch(term) or FASTCALL.fullmatch(term)
    return bool(match and int(match[2]) % 4 == 0)


def predicate(column, term):
    """Use a binary index range for prefixes. Only internal column names reach SQL."""
    require(term, "empty search term")
    if not term.endswith("*") or (column.rsplit(".", 1)[-1] in {"word", "token"} and not _name_prefix(term)):
        return f"{column}=?", (term,)
    stem = term[:-1]
    require(len(stem) >= 2 and stem.isascii(), "use at least two ASCII prefix characters")
    end = stem[:-1] + chr(ord(stem[-1]) + 1)
    return f"{column}>=? AND {column}<?", (stem, end)


def choices(key, rows, limit):
    return {key: rows[:limit], "ambiguous": len(rows) > 1, "truncated": len(rows) > limit}


def split_query(query):
    """A C++ scope qualifier is never a navigation mode separator."""
    mode, separator, term = query.partition(":")
    if separator and (not term.startswith(":") or (mode in KNOWN_MODES and term.startswith("::"))):
        return mode, term.strip() if mode in KNOWN_MODES else term
    return "", query


def _parse_int(spec):
    require(bool(spec), "expected integer")
    try:
        value = int(spec, 16) if spec.lower().startswith("0x") else int(spec, 10)
    except ValueError:
        raise ValueError(f"invalid integer: {spec!r}")
    require(value >= 0, f"expected non-negative integer: {spec!r}")
    return value


def _parse_size(spec):
    require(bool(spec), "empty size filter")
    if ".." not in spec:
        value = _parse_int(spec)
        return value, value
    lo_text, _, hi_text = spec.partition("..")
    require(".." not in hi_text and (lo_text or hi_text), f"invalid size range: {spec!r}")
    lo = _parse_int(lo_text) if lo_text else None
    hi = _parse_int(hi_text) if hi_text else None
    require(lo is None or hi is None or lo <= hi, f"invalid size range: {spec!r}")
    return lo, hi


def _parse_bool(spec):
    low = spec.casefold()
    if low in {"yes", "true", "1"}:
        return True
    if low in {"no", "false", "0"}:
        return False
    raise ValueError(f"expected yes/no or true/false: {spec!r}")


def _parse_clauses(text, *, explicit):
    # Keep compiler-generated spellings such as `scalar deleting dtor'
    # and `anonymous namespace' together inside a where clause.
    raw_tokens = re.findall(r"(?:`[^`']*'|[^\s`]|`)+", text)
    tokens = []
    for tok in raw_tokens:
        if tokens and tokens[-1].endswith(":") and tokens[-1][:-1] in ALL_FILTERS and split_query(tok)[0] not in ALL_FILTERS:
            tokens[-1] += tok
        elif tokens and tok.casefold() in OPERATOR_CONT and _ends_with_operator(tokens[-1].casefold()):
            tokens[-1] += " " + tok
        elif tokens and tok == "[]" and _OP_AFTER_NEWDEL.search(tokens[-1]):
            tokens[-1] = tokens[-1] + " " + tok
        else:
            tokens.append(tok)
    if explicit:
        require(bool(tokens), "empty where query")
    elif len(tokens) < 2:
        return None
    clauses = []
    for tok in tokens:
        mode, sep, term = tok.partition(":")
        valid = bool(sep and mode in ALL_FILTERS and term
                     and (not term.startswith(":") or term.startswith("::")))
        if not valid:
            if explicit:
                raise ValueError(f"invalid where clause: {tok!r}")
            return None
        clauses.append((mode, term))
    return clauses


def _match_symbol(term):
    if term.endswith("*"):
        stem = term[:-1]
        fn = lambda sym, _search: sym.startswith(stem)
        if stem and stem.isascii() and ord(stem[-1]) < 127:
            end = stem[:-1] + chr(ord(stem[-1]) + 1)
            fn.sql_guard = ("(a.name>=? AND a.name<?)", (stem, end))
        return fn
    fn = lambda sym, _search: sym == term
    fn.sql_guard = ("a.name=?", (term,))
    return fn


def _match_name(term):
    wanted = _strip_global(term).casefold()
    prefix = _name_prefix(wanted)
    stem = wanted[:-1] if prefix else wanted
    suffix = "::" + stem
    if prefix:
        def match(name):
            return name.startswith(stem) or suffix in name
    else:
        def match(name):
            return name == stem or name.endswith(suffix)

    def check(_sym, search):
        if "\n" in search:
            return any(match(name) for name in search.split("\n"))
        return bool(search) and match(search)

    if stem:
        check.sql_guard = ("instr(a.search,?)>0", (stem,))
    return check


def detail_flags(item):
    return {"ambiguous": False, "truncated": (
        item["aliases_truncated"] or item["donor_hints_truncated"]
        or any(item.get("references", {}).get("truncated", {}).values())
        or item.get("primary_symbol", {}).get("truncated", False))}


def renderer_identity():
    """Ignore pre-rendered records after the layout or any joined view changes."""
    sha = hashlib.sha256()
    for name in ("navigate.py", "navigator_index.py", "msvc_symbol.py", "navigator_lookup.py",
                 "reference_index.py", "link_index.py"):
        sha.update(hashlib.sha256((HERE / name).read_bytes()).digest())
    return sha.hexdigest()


_COMPRESS_WAVE_ROWS = 2048
_COMPRESS_WAVE_BYTES = 8 * 1024 * 1024


def _compress_workers():
    try:
        cpus = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        cpus = os.cpu_count() or 1
    return min(3, cpus)


def _compress_chunk(chunk):
    compress = zlib.compress
    return [(rva, compress(raw, 1)) for rva, raw in chunk]


def render_owned(db, meta):
    """Materialize only the default response, within the builder's transaction."""
    previous = db.row_factory
    count = 0
    try:
        db.row_factory = None
        owned_rows = db.execute(
            "SELECT rva,role,name,size,owner,tu,line,tier,confidence,evidence,"
            "status,percent,proven,verified FROM functions WHERE role='owned' ORDER BY rva"
        ).fetchall()
        if not owned_rows:
            return {"rows": 0, "limit": DEFAULT_LIMIT, "renderer": renderer_identity()}

        # Scan names in PK (name, rva) order to avoid secondary-index lookups while
        # keeping each RVA's aliases in ascending name order.
        primary_names = {row[0]: row[2] for row in owned_rows}
        pget = primary_names.get
        labels_by_rva = {}
        aliases_by_rva = {}
        aliases_trunc = set()
        aget = aliases_by_rva.get
        for rva, sym, lbl in db.execute(
            "SELECT rva, name, label FROM names ORDER BY name, rva"
        ):
            pname = pget(rva)
            if pname is None:
                continue
            if sym == pname:
                labels_by_rva[rva] = lbl
            else:
                group = aget(rva)
                if group is None:
                    aliases_by_rva[rva] = [(sym, lbl)]
                elif len(group) < DEFAULT_LIMIT:
                    group.append((sym, lbl))
                else:
                    aliases_trunc.add(rva)

        donors_by_rva = {}
        donors_trunc = set()
        dget = donors_by_rva.get
        for rva, path, line, name, kind in db.execute(
            "SELECT rva, path, line, name, kind FROM donors "
            "ORDER BY rva, path, line, name, kind"
        ):
            if rva not in primary_names:
                continue
            group = dget(rva)
            if group is None:
                donors_by_rva[rva] = [{"path": path, "line": line, "name": name, "kind": kind}]
            elif len(group) < DEFAULT_LIMIT:
                group.append({"path": path, "line": line, "name": name, "kind": kind})
            else:
                donors_trunc.add(rva)

        ref_lookup = link_lookup = None
        if "references" in meta:
            import reference_index
            ref_lookup = reference_index.preload(
                db, primary_names, limit=DEFAULT_LIMIT, coverage=meta.get("references"))
        if "link" in meta:
            import link_index
            wanted_names = {row[2] for row in owned_rows if row[2]}
            link_lookup = link_index.preload(db, wanted_names, limit=DEFAULT_LIMIT)

        revision = meta["revision"]
        encode = json.JSONEncoder(separators=(",", ":"), allow_nan=False).encode
        workers = _compress_workers() if len(owned_rows) >= 512 else 1
        executor = None
        if workers > 1:
            from concurrent.futures import ThreadPoolExecutor
            executor = ThreadPoolExecutor(max_workers=workers)

        pending = None

        def drain_wave():
            nonlocal pending
            if pending is None:
                return
            for fut in pending:
                db.executemany("INSERT INTO prepared VALUES (?,?)", fut.result())
            pending = None

        def submit_wave(batch):
            nonlocal pending
            if executor is None or len(batch) < workers:
                drain_wave()
                db.executemany("INSERT INTO prepared VALUES (?,?)", _compress_chunk(batch))
                return
            drain_wave()
            step = (len(batch) + workers - 1) // workers
            pending = [executor.submit(_compress_chunk, batch[i:i + step])
                       for i in range(0, len(batch), step)]

        try:
            raw_batch = []
            raw_bytes = 0
            lget = labels_by_rva.get
            for (rva, role, name, size, owner, tu, line, tier, confidence, evidence,
                 status, percent, proven, verified) in owned_rows:
                rva_hex = f"0x{rva:08X}"
                alias_pairs = aget(rva)
                item = {
                    "rva": rva_hex,
                    "role": role,
                    "name": name,
                    "size": size,
                    "owner": owner,
                    "tu": tu,
                    "line": line,
                    "tier": tier,
                    "confidence": confidence,
                    "evidence": evidence,
                    "status": status,
                    "percent": percent,
                    "proven": bool(proven) if proven is not None else None,
                    "verified": bool(verified) if verified is not None else None,
                    "aliases": [s for s, _ in alias_pairs] if alias_pairs else [],
                    "aliases_truncated": rva in aliases_trunc,
                }
                if alias_pairs:
                    alias_labels = {s: l for s, l in alias_pairs if l}
                    if alias_labels:
                        item["alias_labels"] = alias_labels
                item["label"] = lget(rva, "")
                item["donor_hints"] = dget(rva, [])
                item["donor_hints_truncated"] = rva in donors_trunc
                if tu:
                    item["focus_args"] = ["python3", "tools/local_check/focus.py", "--rev", revision,
                                          "--tu", tu, "--rva", rva_hex]
                if ref_lookup is not None:
                    item["references"] = ref_lookup(rva)
                if link_lookup is not None and name:
                    item["primary_symbol"] = link_lookup(name)
                raw = encode(item).encode()
                if len(raw) <= MAX_DETAIL:
                    raw_batch.append((rva, raw))
                    raw_bytes += len(raw)
                    count += 1
                    if len(raw_batch) >= _COMPRESS_WAVE_ROWS or raw_bytes >= _COMPRESS_WAVE_BYTES:
                        submit_wave(raw_batch)
                        raw_batch = []
                        raw_bytes = 0
            if raw_batch:
                submit_wave(raw_batch)
            drain_wave()
        finally:
            if executor is not None:
                executor.shutdown(wait=True)
    finally:
        db.row_factory = previous
    return {"rows": count, "limit": DEFAULT_LIMIT, "renderer": renderer_identity()}


class Search:
    """Read joined views through a connection owned by the caller."""

    def __init__(self, db, meta, prepared):
        self.db, self.meta, self.prepared = db, meta, prepared
        self.query = db.execute
        self.has_ranges = self.query("PRAGMA table_info(function_ranges)").fetchone() is not None
        self.has_decl_overlay = bool(meta.get("changed_headers"))
        self.has_vtable_index = (
            self.query("PRAGMA table_info(ref_vtable_key)").fetchone() is not None
            and self.query("SELECT 1 FROM sqlite_master WHERE type='index' "
                           "AND name='ref_slot_by_vtable'").fetchone() is not None)

    def _prepared(self, rva, limit):
        if not self.prepared or limit != DEFAULT_LIMIT:
            return None
        row = self.query("SELECT payload FROM prepared WHERE rva=?", (rva,)).fetchone()
        if row is None:
            return None
        reader = zlib.decompressobj()
        raw = reader.decompress(row[0], MAX_DETAIL + 1)
        require(reader.eof and not reader.unused_data and len(raw) <= MAX_DETAIL
                and b"\n" not in raw and b"\r" not in raw, "invalid prepared record")
        item = json.loads(raw)
        require(isinstance(item, dict) and item.get("rva") == address(rva),
                "misattributed prepared record")
        require(all(type(item.get(key)) is bool for key in ("aliases_truncated", "donor_hints_truncated")),
                "incomplete prepared record")
        return item, raw

    def _detail(self, rva, limit):
        cached = self._prepared(rva, limit)
        return cached[0] if cached else self._read_detail(rva, limit)

    def _page(self, item, field, sql, args, limit, *, objects=False):
        rows = self.query(sql, (*args, limit + 1)).fetchall()
        item[field] = [dict(r) if objects else r[0] for r in rows[:limit]]
        item[field + "_truncated"] = len(rows) > limit

    def _read_detail(self, rva, limit):
        row = self.query("SELECT * FROM functions WHERE rva=?", (rva,)).fetchone()
        require(row is not None,
                f"{address(rva)} is not a row start "
                f"(use context:{address(rva)} for interior RVAs; "
                "use va:0x... or subtract 0x400000 for retail VAs)")
        item = dict(row)
        item["rva"] = address(rva)
        for key in ("verified", "proven"):
            if item[key] is not None:
                item[key] = bool(item[key])
        alias_rows = self.query(
            "SELECT name, label FROM names WHERE rva=? AND name<>? ORDER BY name LIMIT ?",
            (rva, item["name"], limit + 1)).fetchall()
        item["aliases"] = [r[0] for r in alias_rows[:limit]]
        item["aliases_truncated"] = len(alias_rows) > limit
        alias_labels = {r[0]: r[1] for r in alias_rows[:limit] if r[1]}
        if alias_labels:
            item["alias_labels"] = alias_labels
        item["label"] = (self.query("SELECT label FROM names WHERE name=? AND rva=?",
                                    (item["name"], rva)).fetchone() or ("",))[0]
        self._page(item, "donor_hints", "SELECT path,line,name,kind FROM donors WHERE rva=? "
                   "ORDER BY path,line,name,kind LIMIT ?", (rva,), limit, objects=True)
        if item["tu"] and item["role"] == "owned":
            item["focus_args"] = ["python3", "tools/local_check/focus.py", "--rev", self.meta["revision"],
                                  "--tu", item["tu"], "--rva", item["rva"]]
        if "references" in self.meta:
            item["references"] = lookup_references(
                self.db, rva, limit=limit, coverage=self.meta["references"])
        if "link" in self.meta and item["name"]:
            item["primary_symbol"] = lookup_link(self.db, item["name"], limit=limit)
        return item

    def _paths(self, path, limit, tu_only):
        path = path.replace("\\", "/").removeprefix("./")
        require(path, "empty path")
        if not tu_only and "/" not in path and not path.endswith("*"):
            return [r[0] for r in self.query("SELECT path FROM sources WHERE filename=? ORDER BY path LIMIT ?",
                                            (path.casefold(), limit + 1))]
        if "/" in path and not path.endswith("*"):
            row = self.query("SELECT path FROM sources WHERE path=?", (path,)).fetchone()
            if row and (not tu_only or (path.startswith("src/") and path.lower().endswith((".cpp", ".c")))):
                return [path]
        where, args = predicate("suffix", path.casefold())
        unit = " AND is_tu=1" if tu_only else ""
        return [r[0] for r in self.query("SELECT DISTINCT path FROM source_paths WHERE " + where + unit +
                                        " ORDER BY suffix,path LIMIT ?", (*args, limit + 1))]

    def _includes(self, result, path, limit):
        self._page(result, "direct_includes", "SELECT target FROM includes WHERE path=? AND target<>'*' "
                   "ORDER BY target LIMIT ?", (path,), limit)
        result["computed_includes"] = bool(self.query(
            "SELECT 1 FROM includes WHERE path=? AND target='*'", (path,)).fetchone())
        result["direct_includes_ambiguous"] = bool(self.query(
            "SELECT 1 FROM ambiguous_includes WHERE path=? LIMIT 1", (path,)).fetchone())
        result["truncated"] |= result["direct_includes_truncated"]

    def _file(self, path, limit, mode):
        matches = self._paths(path, limit, mode == "tu")
        if len(matches) != 1:
            require(matches or mode not in {"file", "pending"} or "/" not in path or path.endswith("*"),
                    "unknown source or header")
            return {**choices("paths", matches, limit), "path_ambiguous": len(matches) > 1}
        path = matches[0]
        impact = self.query("SELECT count,units FROM impact WHERE target=?", (path,)).fetchone()
        require(impact is not None, "unknown source or header")
        result = {"path": path, "path_ambiguous": False,
                  "impact_count": impact[0], "impact_sample": json.loads(impact[1])[:limit],
                  "impact_sample_truncated": impact[0] > limit, "ambiguous": False}
        self._page(result, "direct_includers", "SELECT path FROM includes WHERE target=? ORDER BY path LIMIT ?",
                   (path,), limit)
        self._page(result, "computed_includers", "SELECT path FROM includes WHERE target='*' ORDER BY path LIMIT ?",
                   (), limit)
        result["include_target_ambiguous"] = bool(self.query(
            "SELECT 1 FROM ambiguous_includes WHERE target=? LIMIT 1", (path,)).fetchone())
        result["truncated"] = (result["direct_includers_truncated"] or result["computed_includers_truncated"]
                               or result["impact_sample_truncated"])
        if mode == "includers":
            return result
        self._includes(result, path, limit)
        if not path.lower().endswith((".cpp", ".c")):
            self._page(result, "declarations", "SELECT line,name,kind FROM declarations WHERE path=? "
                       "ORDER BY line,name,kind LIMIT ?", (path,), limit, objects=True)
            result["truncated"] |= result["declarations_truncated"]
        expr = ""
        if mode == "pending":
            require(self.meta["measured"], "pending requires measured rows")
            expr = " AND status<>'MATCH'"
        owned = self._list("SELECT rva FROM functions WHERE tu=? AND role='owned'" + expr +
                           " ORDER BY rva LIMIT ?", (path,), limit)
        result["owned_truncated"] = "matches" in owned and owned["truncated"]
        result["truncated"] |= owned.pop("truncated")
        result.update(owned)
        return result

    def _fetch_in(self, sql_fmt, keys, chunk=900, *, extra_args=(), tuples=False):
        keys = tuple(keys)
        step = max(1, chunk - len(extra_args))
        for i in range(0, len(keys), step):
            part = keys[i:i + step]
            cursor = self.query(
                sql_fmt.format(marks=",".join("?" for _ in part)),
                (*part, *extra_args),
            )
            if tuples:
                cursor.row_factory = None
            yield from cursor

    def _work(self, path, limit):
        matches = self._paths(path, limit, True)
        if len(matches) != 1:
            return {**choices("paths", matches, limit), "path_ambiguous": len(matches) > 1}
        path = matches[0]
        impact = self.query("SELECT count FROM impact WHERE target=?", (path,)).fetchone()
        require(impact is not None, "unknown source or header")
        measured = bool(self.meta.get("measured")) and not self.meta.get("navigation_only")
        has_refs, peer_limit = "references" in self.meta, min(limit, WORK_PEER_LIMIT)
        result = {"path": path, "path_ambiguous": False, "impact_count": impact[0], "ambiguous": False, "truncated": False}
        self._includes(result, path, limit)

        prev_factory = self.db.row_factory
        try:
            self.db.row_factory = None
            raw = self.query("SELECT rva,name,size,owner,line,tier,confidence,evidence,status,percent,proven,verified "
                             "FROM functions WHERE tu=? AND role='owned' ORDER BY rva LIMIT ?", (path, WORK_SCAN_LIMIT + 1)).fetchall()
            scan_trunc, owned = len(raw) > WORK_SCAN_LIMIT, raw[:WORK_SCAN_LIMIT]
            owned_rvas = [r[0] for r in owned]
            same_tu = {r[0]: (r[1], "owned", path, r[4], r[8]) for r in owned}
            donors, out_e, in_e, vts, vt_cnt = defaultdict(list), defaultdict(dict), defaultdict(dict), defaultdict(list), defaultdict(int)
            for rva, dp, dl, dn, dk in self._fetch_in(
                    "SELECT rva,path,line,name,kind FROM donors WHERE rva IN ({marks}) ORDER BY rva,path,line,name,kind", owned_rvas):
                if len(donors[rva]) <= peer_limit:
                    donors[rva].append({"path": dp, "line": dl, "name": dn, "kind": dk})
            if has_refs and owned_rvas:
                others = self.query(f"SELECT rva,name,role,line,status FROM functions WHERE tu=? AND role IN "
                                    f"({','.join('?' for _ in WORK_CALLABLE_ROLES)}) ORDER BY rva LIMIT ?",
                                    (path, *WORK_CALLABLE_ROLES, WORK_SCAN_LIMIT + 1)).fetchall()
                scan_trunc |= len(others) > WORK_SCAN_LIMIT
                same_tu.update({r[0]: (r[1], r[2], path, r[3], r[4]) for r in others[:WORK_SCAN_LIMIT]})
                for store, c1, c2 in ((out_e, "caller_rva", "callee_rva"), (in_e, "callee_rva", "caller_rva")):
                    for src, dst, sites, site in self._fetch_in(
                            f"SELECT {c1},{c2},count(*),min(site_rva) FROM ref_call WHERE {c1} IN ({{marks}}) GROUP BY {c1},{c2}", owned_rvas):
                        store[src][dst] = (sites, site)
                for trva, vrva, slot in self._fetch_in(
                        "SELECT target_rva,vtable_rva,slot FROM ref_slot WHERE target_rva IN ({marks}) ORDER BY target_rva,vtable_rva,slot", owned_rvas):
                    vt_cnt[trva] += 1
                    if len(vts[trva]) < peer_limit:
                        vts[trva].append({"vtable_rva": address(vrva), "slot": slot})
            order = (("unanchored", "pending_donor", "pending_placeholder", "pending_virtual", "pending_named", "matched_unproven", "unmeasured")
                     if measured else ("unanchored", "donor_hinted", "placeholder", "virtual_named", "named"))
            buckets, actionable, is_ph = {g: [] for g in order}, set(), lambda r: not r[1] or (r[7] or "").startswith("?:placeholder")
            for r in owned:
                rva, _, sz, _, ln, _, _, _, st, _, prov, _ = r
                if measured and st == "MATCH":
                    if prov:
                        continue
                    grp = "matched_unproven"
                elif measured and st is None:
                    grp = "unmeasured"
                else:
                    grp = order[0 if ln is None else 1 if rva in donors else 2 if is_ph(r) else 3 if vt_cnt[rva] else 4]
                actionable.add(rva)
                # One recursive call has one site even though it appears in both directions.
                recursive = in_e[rva].get(rva, (0, None))[0]
                edges = (*in_e[rva].items(), *out_e[rva].items())
                local_sites = sum(s for p, (s, _) in edges if p in same_tu) - recursive
                total_sites = sum(s for _, (s, _) in edges) - recursive
                buckets[grp].append(((-local_sites, -total_sites, -vt_cnt[rva], -sz, rva), r))
            summary = {"owned_functions": len(owned), "owned_bytes": sum(r[2] for r in owned),
                       "unanchored": sum(r[4] is None for r in owned), "donor_hinted": sum(r[0] in donors for r in owned),
                       "placeholder": sum(is_ph(r) for r in owned), "virtual_named": sum(not is_ph(r) and vt_cnt[r[0]] > 0 for r in owned),
                       "named": sum(not is_ph(r) and not vt_cnt[r[0]] for r in owned),
                       **({"unmeasured": sum(r[8] is None for r in owned),
                           "pending": sum(r[8] not in (None, "MATCH") for r in owned),
                           "pending_bytes": sum(r[2] for r in owned if r[8] not in (None, "MATCH")),
                           "matched": sum(r[8] == "MATCH" for r in owned), "proven": sum(r[8] == "MATCH" and bool(r[10]) for r in owned),
                           "verified": sum(r[8] == "MATCH" and bool(r[11]) for r in owned)} if measured else {})}
            sel_groups = [(g, items, [r for _, r in sorted(items, key=lambda x: x[0])[:limit]]) for g in order if (items := buckets[g])]
            sel_rvas = [r[0] for _, _, page in sel_groups for r in page]
            top_peers, label_rvas, ext_peers, same_edges, same_page = {}, set(sel_rvas), set(), {}, []
            if has_refs:
                for rva in sel_rvas:
                    for key, emap in (("callers", in_e[rva]), ("callees", out_e[rva])):
                        ranked = sorted(emap.items(), key=lambda kv: (-kv[1][0], -(kv[0] in same_tu), kv[0]))
                        top_peers[(rva, key)] = (ranked[:peer_limit], len(ranked))
                        label_rvas.update(p for p, _ in ranked[:peer_limit])
                        ext_peers.update(p for p, _ in ranked[:peer_limit] if p not in same_tu)
                same_edges = {**{(c, d): v for d, m in in_e.items() for c, v in m.items() if c in same_tu},
                              **{(c, d): v for c, m in out_e.items() for d, v in m.items() if d in same_tu}}
                same_page = sorted(same_edges.items(), key=lambda kv: (
                    -int(kv[0][0] in actionable or kv[0][1] in actionable), -kv[1][0], kv[0][0], kv[0][1]))[:limit]
                label_rvas.update(r for pair, _ in same_page for r in pair)
                summary["same_tu_call_edges"] = len(same_edges)
            peers = {**same_tu, **{r[0]: r[1:] for r in self._fetch_in(
                "SELECT rva,name,role,tu,line,status FROM functions WHERE rva IN ({marks})", ext_peers)}}
            labels, aliases, alias_trunc, sel_set = {}, defaultdict(list), set(), set(sel_rvas)
            for rva, sym, lbl in self._fetch_in("SELECT rva,name,label FROM names WHERE rva IN ({marks}) ORDER BY rva,name", label_rvas):
                if (pinfo := peers.get(rva)) and sym == pinfo[0]:
                    labels[rva] = lbl
                elif rva in sel_set:
                    aliases[rva].append((sym, lbl)) if len(aliases[rva]) < peer_limit else alias_trunc.add(rva)
        finally:
            self.db.row_factory = prev_factory

        ref_code = {r["rva"]: dict(r) for r in self._fetch_in("SELECT * FROM ref_code WHERE rva IN ({marks})", sel_rvas)} if has_refs and sel_rvas else {}
        any_trunc, groups_out, rev = scan_trunc or result["direct_includes_truncated"], [], self.meta["revision"]
        for grp, items, page in sel_groups:
            any_trunc |= (grp_trunc := len(items) > limit)
            targets = []
            for rva, nm, sz, own, ln, tier, conf, ev, st, pct, prov, ver in page:
                rva_hex = address(rva)
                t = {"rva": rva_hex, "name": nm, "label": labels.get(rva, ""), "size": sz, "line": ln, "owner": own, "tier": tier,
                     "confidence": conf, "evidence": ev, "status": st, "percent": pct, "proven": None if prov is None else bool(prov),
                     "verified": None if ver is None else bool(ver),
                     "focus_args": ["python3", "tools/local_check/focus.py", "--rev", rev, "--tu", path, "--rva", rva_hex]}
                if pairs := aliases.get(rva):
                    any_trunc |= (at := rva in alias_trunc)
                    t.update(aliases=[s for s, _ in pairs], aliases_truncated=at, **({"alias_labels": al} if (al := {s: l for s, l in pairs if l}) else {}))
                if dh := donors.get(rva):
                    any_trunc |= (dt := len(dh) > peer_limit)
                    t.update(donor_hints=dh[:peer_limit], donor_hints_truncated=dt, donor_hints_only=True)
                if has_refs:
                    rc, vt = ref_code.get(rva), vt_cnt[rva]
                    any_trunc |= vt > peer_limit
                    t.update(row_status=rc["decode"] if rc else "not_indexed", vtable_slots=vts.get(rva, []),
                             vtable_slots_total=vt, vtable_slots_truncated=vt > peer_limit,
                             **({k: rc[k] for k in ("indirect_calls", "unsupported_calls", "unmapped_calls") if k in rc} if rc else {}))
                    for key, emap in (("callers", in_e[rva]), ("callees", out_e[rva])):
                        chosen, total_p = top_peers[(rva, key)]
                        any_trunc |= total_p > peer_limit
                        t.update({key: [{"rva": address(p), "name": pi[0] if pi else "", "label": labels.get(p, ""), "role": pi[1] if pi else None,
                                         "tu": pi[2] if pi else None, "line": pi[3] if pi else None, "same_tu": p in same_tu, "sites": s,
                                         "site_rva": address(sr), **({"status": pi[4] if pi else None} if measured else {})}
                                        for p, (s, sr) in chosen for pi in (peers.get(p),)],
                                  key + "_total": total_p, key + "_truncated": total_p > peer_limit,
                                  "same_tu_" + key + "_count": sum(1 for p in emap if p in same_tu)})
                targets.append(t)
            groups_out.append({"group": grp, "count": len(items), "bytes": sum(r[2] for _, r in items), "truncated": grp_trunc, "targets": targets})
        result.update(provenance={"mode": "measured" if measured else "static_only", "measured": measured,
                                  "navigation_only": bool(self.meta.get("navigation_only")), "static_references": has_refs, "donor_hints_only": True},
                      limits={"per_group": limit, "per_target_peers": peer_limit, "same_tu_references": limit, "tu_scan": WORK_SCAN_LIMIT},
                      tu_scan_truncated=scan_trunc, summary=summary, groups=groups_out)
        if has_refs:
            any_trunc |= (same_trunc := len(same_edges) > limit)
            result.update(same_tu_references=[{"caller_rva": address(c), "caller_name": ci[0], "caller_label": labels.get(c, ""), "caller_role": ci[1],
                                               "caller_line": ci[3], "callee_rva": address(d), "callee_name": di[0], "callee_label": labels.get(d, ""),
                                               "callee_role": di[1], "callee_line": di[3], "sites": s, "site_rva": address(sr),
                                               **({"caller_status": ci[4], "callee_status": di[4]} if measured else {})}
                                              for (c, d), (s, sr) in same_page for ci, di in ((same_tu[c], same_tu[d]),)],
                          same_tu_references_total=len(same_edges), same_tu_references_truncated=same_trunc, coverage=self._ref_coverage())
        result["truncated"] = any_trunc
        return result

    def _summaries(self, keys, *, context_rva=None, alias_filter=None, limit=DEFAULT_LIMIT):
        if not keys:
            return []
        # Each name/label binding uses both columns of the names primary key.
        # Alias order and the per-address cap match the single-row detail view.
        unique_keys = keys if len(keys) <= 900 else list(dict.fromkeys(keys))
        fields = "f.rva,f.name,f.role,f.tu,f.line,f.size,f.status,f.proven,f.verified"
        if context_rva is not None:
            fields += ",f.owner,f.tier,f.confidence,f.evidence,f.percent"
        by_rva = {row[0]: row for row in self._fetch_in(
            f"SELECT {fields},n.label FROM functions f "
            "LEFT JOIN names n ON n.name=f.name AND n.rva=f.rva WHERE f.rva IN ({marks})",
            unique_keys, tuples=True)}
        matched_by_rva = {}
        if alias_filter is not None:
            # The SQL predicate only discards impossible matches. The original
            # per-RVA cap applies before filtering, even for a rare spelling.
            guard, args = getattr(alias_filter, "sql_guard", ("1", ()))
            current = None
            for rva, sym, search, label in self._fetch_in(
                    "SELECT a.rva,a.name,a.search,n.label FROM alias_search a "
                    "JOIN names n ON n.name=a.name AND n.rva=a.rva "
                    f"WHERE a.rva IN ({{marks}}) AND {guard} "
                    "AND a.name <= COALESCE((SELECT b.name FROM alias_search b "
                    f"WHERE b.rva=a.rva ORDER BY b.name LIMIT 1 OFFSET {MAX_RESULTS}), a.name) "
                    "ORDER BY a.rva,a.name", unique_keys, extra_args=args, tuples=True):
                if current != rva:
                    current, matched = rva, []
                if len(matched) < limit and alias_filter(sym, search):
                    matched.append({"name": sym, "label": label} if label else {"name": sym})
                    matched_by_rva[rva] = matched

        items = []
        for rva in keys:
            r = by_rva[rva]
            row = {
                "rva": f"0x{rva:08X}", "name": r[1], "role": r[2], "tu": r[3],
                "line": r[4], "size": r[5], "status": r[6],
                "proven": bool(r[7]) if r[7] is not None else None,
                "verified": bool(r[8]) if r[8] is not None else None,
            }
            if context_rva is not None:
                row["owner"], row["tier"], row["confidence"], row["evidence"], row["percent"] = r[9:14]
                row["offset"] = context_rva - rva
            row["label"] = r[-1] or ""
            matched = matched_by_rva.get(rva)
            if matched:
                row["matched_aliases"] = matched
            items.append(row)
        return items

    def _list(self, sql, args, limit, *, context_rva=None, alias_filter=None):
        cursor = self.query(sql, (*args, limit + 1))
        cursor.row_factory = None
        rows = cursor.fetchall()
        # Summary only. Expand a single unambiguous match in the same request.
        if len(rows) == 1:
            item = self._detail(rows[0][0], limit)
            result = {"function": item, **detail_flags(item)}
            if context_rva is not None:
                result["offset"] = context_rva - rows[0][0]
            return result
        result = choices("matches", [], limit)
        if not rows:
            return result
        keys = [r[0] for r in rows[:limit]]
        result["matches"] = self._summaries(keys, context_rva=context_rva,
                                            alias_filter=alias_filter, limit=limit)
        result.update(ambiguous=True, truncated=len(rows) > limit)
        return result

    def _sites(self, domain, term, limit):
        """Resolve only indexed keys. Multiple suffixes of one site can match a prefix."""
        folded = _normalize_operator_query(_strip_global(term)).casefold()
        if domain == "decl" and self.has_decl_overlay:
            where, args = predicate("word", folded)
            subjects, seen = [], set()
            cursor = self.query(
                f"SELECT word, subject FROM main.search_keys "
                f"WHERE domain='decl' AND {where} AND subject NOT IN (SELECT id FROM old_decl_ids) "
                f"UNION ALL "
                f"SELECT word, subject FROM new_decl_keys WHERE {where} "
                f"ORDER BY word, subject", (*args, *args))
            for _, subject in cursor:
                if subject not in seen:
                    seen.add(subject)
                    subjects.append(subject)
                    if len(subjects) > limit:
                        break
            rows = []
            if subjects:
                marks = ",".join("?" for _ in subjects)
                by_id = {}
                for row in self.query(
                    f"SELECT rowid,path,line,name,kind FROM main.declarations WHERE rowid IN ({marks})",
                    subjects):
                    by_id[row[0]] = {"path": row[1], "line": row[2], "name": row[3], "kind": row[4]}
                if len(by_id) < len(subjects):
                    missing = [s for s in subjects if s not in by_id]
                    m_marks = ",".join("?" for _ in missing)
                    for row in self.query(
                        f"SELECT id,path,line,name,kind FROM new_declarations WHERE id IN ({m_marks})",
                        missing):
                        by_id[row[0]] = {"path": row[1], "line": row[2], "name": row[3], "kind": row[4]}
                rows = [by_id[s] for s in subjects]
            return {**choices("declarations", rows, limit), "coverage": "lexical_header_subset"}
        where, args = predicate("k.word", folded)
        donor = domain == "zh"
        table = "donors" if donor else "declarations"
        extra = ",s.rva" if donor else ""
        rows = records(self.query(
            f"SELECT DISTINCT k.subject,s.path,s.line,s.name,s.kind{extra} FROM search_keys k "
            f"JOIN {table} s ON s.rowid=k.subject WHERE k.domain=? AND {where} "
            "ORDER BY k.word,k.subject LIMIT ?", (domain, *args, limit + 1)))
        for row in rows:
            del row["subject"]
            if donor:
                row["worklist_rva"] = address(row.pop("rva"))
        if donor:
            return {**choices("donor_hints", rows, limit), "hint_only": True, "source": DONOR_WORKLIST}
        return {**choices("declarations", rows, limit), "coverage": "lexical_header_subset"}

    def _functions(self, term, limit, precise=False):
        if RVA.fullmatch(term):
            item = self._detail(int(term, 16), limit)
            return {"function": item, **detail_flags(item)}
        mode, value = split_query(term)
        if mode == "symbol" or (not mode and _decorated(term)):
            raw = value if mode == "symbol" else term
            where, args = predicate("name", raw)
            sql = (f"SELECT DISTINCT rva FROM names WHERE {where} ORDER BY name,rva LIMIT ?"
                   if raw.endswith("*") else "SELECT rva FROM names WHERE name=? ORDER BY rva LIMIT ?")
            return self._list(sql, args, limit, alias_filter=_match_symbol(raw))
        if precise or mode == "name":
            raw = _normalize_operator_query(_strip_global(value if mode == "name" else term))
            folded = raw.casefold()
            where, args = predicate("word", folded)
            sql = ("SELECT DISTINCT subject FROM search_keys WHERE domain='name' AND " + where +
                   " ORDER BY word,subject LIMIT ?" if _name_prefix(folded)
                   else "SELECT subject FROM search_keys WHERE domain='name' AND word=? ORDER BY subject LIMIT ?")
            return self._list(sql, args, limit, alias_filter=_match_name(raw))
        raw = _normalize_operator_query(_strip_global(value if mode == "token" else term))
        folded = raw.casefold()
        where, args = predicate("token", folded)
        sql = (f"SELECT DISTINCT rva FROM tokens WHERE {where} ORDER BY token,rva LIMIT ?"
               if _name_prefix(folded) else "SELECT rva FROM tokens WHERE token=? ORDER BY rva LIMIT ?")
        return self._list(sql, args, limit)

    def _rva_context(self, rva, limit):
        # An index without range support cannot rule out an older
        # overlapping row, even at an exact start. Never guess an owner.
        require(self.has_ranges, "rerun build to enable numeric context in this index")
        result = self._list(
            "SELECT rva FROM function_ranges WHERE lo=("
            "SELECT lo FROM function_ranges WHERE lo<=? ORDER BY lo DESC LIMIT 1"
            ") AND hi>? ORDER BY rva DESC LIMIT ?", (rva, rva), limit, context_rva=rva)
        result["requested_rva"] = address(rva)
        return result

    def _canonical_decl_name(self, rva, wanted=None, *, skip=None):
        """Resolve only a unique declaration. Search-only keys have no header spelling."""
        candidates = set()
        matches = _match_name(wanted) if wanted else None
        for sym, lbl in self.query("SELECT name, label FROM names WHERE rva=? ORDER BY name", (rva,)):
            if sym == skip or (matches and not any(matches(sym, q.casefold()) for q in symbol_search_names(sym, lbl))):
                continue
            qualified = symbol_name(sym, lbl)
            if qualified and (skip is None or not _PLACEHOLDER.search(qualified)):
                candidates.add(qualified)
        return next(iter(candidates)) if len(candidates) == 1 else ""

    def _context(self, term, limit):
        mode, value = split_query(term)
        if mode != "symbol" and not (not mode and _decorated(term)):
            norm = _normalize_operator_query(value if mode == "name" else term)
            term = f"name:{norm}" if mode == "name" else norm
            mode, value = split_query(term)
        require(not _name_prefix(term), "context requires an RVA, exact symbol or name")
        numeric = RVA.fullmatch(term)
        result = (self._rva_context(int(term, 16), limit) if numeric
                  else self._functions(term, limit, precise=True))
        if "function" not in result:
            return result
        item = result["function"]
        rva = int(item["rva"], 16)
        if numeric:
            key = symbol_name(item["name"], item["label"])
            if not key or _PLACEHOLDER.search(key) or (item.get("evidence") or "").startswith("?:placeholder"):
                key = self._canonical_decl_name(rva, skip=item["name"]) or key
        elif mode == "symbol" or (not mode and _decorated(term)):
            # The requested alias can have a different class or member name.
            symbol = value if mode == "symbol" else term
            label = self.query("SELECT label FROM names WHERE name=? AND rva=?",
                               (symbol, rva)).fetchone()[0]
            key = symbol_name(symbol, label)
        else:
            key = self._canonical_decl_name(rva, value if mode == "name" else term)
        result["declaration_name"] = key or None
        if key:
            result["header_candidates"] = self._sites("decl", key, limit)
            result["truncated"] |= result["header_candidates"]["truncated"]
        if item["tu"]:
            self._includes(result, item["tu"], limit)
        return result

    def _va_context(self, term, limit):
        require(bool(RVA.fullmatch(term)),
                f"va: requires a retail virtual address >= {address(RETAIL_IMAGE_BASE)} "
                "(image base 0x400000)")
        va = int(term, 16)
        ref_base = (self.meta.get("references") or {}).get("image_base")
        require(ref_base is None or ref_base == RETAIL_IMAGE_BASE,
                f"va: requires retail image base {address(RETAIL_IMAGE_BASE)}")
        require(va >= RETAIL_IMAGE_BASE,
                f"{address(va)} is below retail image base {address(RETAIL_IMAGE_BASE)}; "
                f"use context:{address(va)} for an RVA")
        result = self._context(address(va - RETAIL_IMAGE_BASE), limit)
        result["requested_va"] = address(va)
        result["image_base"] = address(RETAIL_IMAGE_BASE)
        return result

    def _ref_coverage(self):
        refs = self.meta["references"]
        return {k: refs[k] for k in (
            "call_coverage", "slot_coverage", "decoder", "code_rows", "decoded_rows",
            "partial_rows", "overlapping_rows", "indirect_calls", "unsupported_calls",
            "unmapped_calls", "vtables", "ambiguous_vtables", "open_extents",
        ) if k in refs}

    def _anchor_info(self, rva, *, requested_rva=None):
        fn = self.query("SELECT rva,name,role,tu,size FROM functions WHERE rva=?", (rva,)).fetchone()
        label = (self.query("SELECT label FROM names WHERE name=? AND rva=?",
                            (fn["name"], rva)).fetchone() or ("",))[0] if fn and fn["name"] else ""
        ref = self.query("SELECT * FROM ref_code WHERE rva=?", (rva,)).fetchone()
        ref_dict = dict(ref) if ref is not None else None
        info = {
            "rva": address(rva),
            "name": fn["name"] if fn else "",
            "label": label,
            "role": fn["role"] if fn else None,
            "tu": fn["tu"] if fn else None,
            "size": fn["size"] if fn else None,
            "row_status": ref_dict["decode"] if ref_dict else "not_indexed",
        }
        if requested_rva is not None:
            info["requested_rva"] = address(requested_rva)
            info["offset"] = requested_rva - rva
        if ref_dict:
            for key in ("indirect_calls", "unsupported_calls", "unmapped_calls"):
                if key in ref_dict:
                    info[key] = ref_dict[key]
        return info

    def _resolve_anchor(self, anchor, limit):
        anchor = anchor.strip()
        mode, value = split_query(anchor)
        if not RVA.fullmatch(anchor) and mode != "symbol" and not (not mode and _decorated(anchor)):
            norm = _normalize_operator_query(value if mode == "name" else anchor)
            anchor = f"name:{norm}" if mode == "name" else norm
            mode, value = split_query(anchor)
        require(anchor and not _name_prefix(anchor),
                "relation anchor requires an RVA, exact symbol or exact name")
        if RVA.fullmatch(anchor):
            addr = int(anchor, 16)
            if self.has_ranges:
                rows = self.query(
                    "SELECT rva FROM function_ranges WHERE lo=("
                    "SELECT lo FROM function_ranges WHERE lo<=? ORDER BY lo DESC LIMIT 1"
                    ") AND hi>? ORDER BY rva DESC LIMIT ?", (addr, addr, limit + 1)).fetchall()
            else:
                rows = self.query("SELECT rva FROM functions WHERE rva=?", (addr,)).fetchall()
            if not rows:
                return "missing", {"requested_rva": address(addr)}
            if len(rows) == 1:
                return "ok", (rows[0][0], addr)
            keys = [r[0] for r in rows[:limit]]
            return "ambiguous", {
                "requested_rva": address(addr),
                "anchor_matches": self._summaries(keys, context_rva=addr, limit=limit),
                "truncated": len(rows) > limit,
            }
        if mode == "symbol" or (not mode and _decorated(anchor)):
            raw = value if mode == "symbol" else anchor
            rows = self.query("SELECT rva FROM names WHERE name=? ORDER BY rva LIMIT ?",
                              (raw, limit + 1)).fetchall()
            af = _match_symbol(raw)
        else:
            raw = _strip_global(value if mode == "name" else anchor)
            rows = self.query("SELECT subject FROM search_keys WHERE domain='name' AND word=? "
                              "ORDER BY subject LIMIT ?", (raw.casefold(), limit + 1)).fetchall()
            af = _match_name(raw)
        if not rows:
            return "missing", {}
        if len(rows) == 1:
            return "ok", (rows[0][0], None)
        keys = [r[0] for r in rows[:limit]]
        return "ambiguous", {
            "anchor_matches": self._summaries(keys, alias_filter=af, limit=limit),
            "truncated": len(rows) > limit,
        }

    def _call_relation(self, relation, anchor_term, limit):
        require("references" in self.meta, "no static reference index in this index")
        coverage = self._ref_coverage()
        status, payload = self._resolve_anchor(anchor_term, limit)
        if status == "missing":
            return {"relation": relation, "anchor_query": anchor_term, "anchor": None,
                    "anchor_ambiguous": False, "ambiguous": False, "truncated": False,
                    "matches": [], "coverage": coverage, **payload}
        if status == "ambiguous":
            return {"relation": relation, "anchor_query": anchor_term, "anchor": None,
                    "anchor_ambiguous": True, "ambiguous": True, "matches": [],
                    "coverage": coverage, **payload}
        anchor_rva, requested_rva = payload
        anchor = self._anchor_info(anchor_rva, requested_rva=requested_rva)
        if relation == "callers":
            sql = "SELECT caller_rva, site_rva FROM ref_call WHERE callee_rva=? ORDER BY site_rva"
        else:
            sql = "SELECT callee_rva, site_rva FROM ref_call WHERE caller_rva=? ORDER BY site_rva"
        peers = OrderedDict()
        first_peer_sites = []
        first_peer_truncated = False
        truncated = False
        for peer, site in self.query(sql, (anchor_rva,)):
            if peer not in peers:
                if len(peers) >= limit:
                    truncated = True
                    break
                peers[peer] = site
                if len(peers) == 1:
                    first_peer_sites.append(address(site))
            elif len(peers) == 1:
                if len(first_peer_sites) < limit:
                    first_peer_sites.append(address(site))
                else:
                    first_peer_truncated = True
        if not peers:
            return {"relation": relation, "anchor": anchor, "anchor_ambiguous": False,
                    "ambiguous": False, "truncated": False, "matches": [], "coverage": coverage}
        if len(peers) == 1 and not truncated:
            only = next(iter(peers))
            item = self._detail(only, limit)
            flags = detail_flags(item)
            flags["truncated"] |= first_peer_truncated
            return {"relation": relation, "anchor": anchor, "anchor_ambiguous": False,
                    "function": item, "call_sites": first_peer_sites,
                    "call_sites_truncated": first_peer_truncated, "coverage": coverage, **flags}
        keys = list(peers)
        matches = self._summaries(keys, limit=limit)
        for row, rva in zip(matches, keys):
            row["site_rva"] = address(peers[rva])
        return {"relation": relation, "anchor": anchor, "anchor_ambiguous": False,
                "matches": matches, "ambiguous": True, "truncated": truncated, "coverage": coverage}

    def _resolve_vtable(self, spec, limit):
        require("references" in self.meta, "no static reference index in this index")
        require(self.has_vtable_index, "rerun build to enable vtable queries in this index")
        spec = spec.strip()
        if spec.casefold().startswith("??_7"):
            # The final @ is part of the COFF name. An optional @slot follows it.
            target, at, slot_text = spec.rpartition("@")
            if not target.endswith("@"):
                target, at, slot_text = spec, "", ""
        else:
            target, at, slot_text = spec.partition("@")
        slot = None
        if at:
            require(slot_text.isdigit(), "vtable slot must be a non-negative decimal index")
            slot = int(slot_text)
        require(target, "empty vtable target")
        if RVA.fullmatch(target):
            vtable_rva = int(target, 16)
            row = self.query("SELECT vtable_rva FROM ref_vtable WHERE vtable_rva=?", (vtable_rva,)).fetchone()
            vtable_rvas = [row[0]] if row else []
        else:
            where, args = predicate("word", _strip_global(target).casefold())
            vtable_rvas = [r[0] for r in self.query(
                f"SELECT DISTINCT vtable_rva FROM ref_vtable_key WHERE {where} "
                "ORDER BY vtable_rva LIMIT ?", (*args, limit + 1))]
        if not vtable_rvas:
            return "missing", {"slot": slot}
        if len(vtable_rvas) > 1:
            vtables = []
            for vrva in vtable_rvas[:limit]:
                row = self.query("SELECT ambiguous, bindings FROM ref_vtable WHERE vtable_rva=?",
                                 (vrva,)).fetchone()
                vtables.append({"vtable_rva": address(vrva), "ambiguous": bool(row[0]),
                                "bindings": json.loads(row[1])})
            return "ambiguous", {"slot": slot, "vtables": vtables, "truncated": len(vtable_rvas) > limit}
        vrva = vtable_rvas[0]
        amb, raw_bindings = self.query("SELECT ambiguous, bindings FROM ref_vtable WHERE vtable_rva=?",
                                       (vrva,)).fetchone()
        return "ok", (vrva, slot, bool(amb), json.loads(raw_bindings))

    def _vtable_query(self, spec, limit):
        status, payload = self._resolve_vtable(spec, limit)
        coverage = self._ref_coverage()
        if status == "missing":
            return {"relation": "vtable", "slot": payload["slot"], "vtables": [],
                    "vtable_ambiguous": False, "ambiguous": False, "truncated": False,
                    "matches": [], "coverage": coverage}
        if status == "ambiguous":
            return {"relation": "vtable", "slot": payload["slot"], "vtables": payload["vtables"],
                    "vtable_ambiguous": True, "ambiguous": True, "truncated": payload["truncated"],
                    "matches": [], "coverage": coverage}
        vrva, slot, vtable_ambiguous, bindings = payload
        if slot is not None:
            rows = self.query(
                "SELECT target_rva, slot, listed FROM ref_slot WHERE vtable_rva=? AND slot=? "
                "ORDER BY target_rva LIMIT ?", (vrva, slot, limit + 1)).fetchall()
        else:
            rows = self.query(
                "SELECT target_rva, slot, listed FROM ref_slot WHERE vtable_rva=? "
                "ORDER BY slot, target_rva LIMIT ?", (vrva, limit + 1)).fetchall()
        truncated = len(rows) > limit
        page = rows[:limit]
        vtable_meta = {"vtable_rva": address(vrva), "ambiguous": vtable_ambiguous, "bindings": bindings}
        if slot is not None and len(page) == 1 and not truncated:
            target_rva, slot_idx, listed_json = page[0]
            active, open_extent, slot_amb = vtable_slot_bindings(
                slot_idx, target_rva, bindings, json.loads(listed_json), vtable_ambiguous)
            item = self._detail(target_rva, limit)
            flags = detail_flags(item)
            return {
                "relation": "vtable",
                "vtable": {**vtable_meta, "bindings": active, "slot": slot_idx,
                           "slot_rva": address(vrva + 4 * slot_idx),
                           "open_extent": open_extent, "slot_ambiguous": slot_amb},
                "function": item,
                "vtable_ambiguous": slot_amb,
                "ambiguous": slot_amb,
                "truncated": flags["truncated"],
                "coverage": coverage,
            }
        target_keys = list(OrderedDict.fromkeys(r[0] for r in page))
        by_rva = {int(m["rva"], 16): m for m in self._summaries(target_keys, limit=limit)}
        slots = []
        any_amb = vtable_ambiguous
        for target_rva, slot_idx, listed_json in page:
            active, open_extent, slot_amb = vtable_slot_bindings(
                slot_idx, target_rva, bindings, json.loads(listed_json), vtable_ambiguous)
            any_amb |= slot_amb
            slots.append({
                "slot": slot_idx, "slot_rva": address(vrva + 4 * slot_idx),
                "open_extent": open_extent, "slot_ambiguous": slot_amb,
                "bindings": active, "target": by_rva[target_rva],
            })
        return {
            "relation": "vtable", "slot": slot, "vtable": vtable_meta, "slots": slots,
            "vtable_ambiguous": any_amb, "ambiguous": any_amb or len(slots) > 1,
            "truncated": truncated, "coverage": coverage,
        }

    def _where(self, clauses, limit):
        drivers, attrs, resolved_meta = [], [], []
        used_refs = False
        used_zh = False
        vtable_amb = False
        alias_filters = []

        def finish(payload):
            if used_zh:
                payload["hint_only"] = True
            if used_refs:
                payload["coverage"] = self._ref_coverage()
            return payload

        for mode, term in clauses:
            if mode == "status":
                if self.meta.get("navigation_only"):
                    raise ValueError("status is unavailable in a navigation-only overlay")
                require(self.meta["measured"], "status requires measured rows")
                value = term.upper()
                drivers.append(("status", value))
                resolved_meta.append({"clause": f"status:{value}"})
            elif mode in {"callers", "callees"}:
                require("references" in self.meta, "no static reference index in this index")
                used_refs = True
                st, payload = self._resolve_anchor(term, limit)
                if st == "ambiguous":
                    return finish({"clauses": resolved_meta, "clause_ambiguous": True,
                                   "ambiguous_clause": f"{mode}:{term}", "ambiguous": True,
                                   "matches": [], **payload})
                if st == "missing":
                    resolved_meta.append({"clause": f"{mode}:{term}", "anchor": None, **payload})
                    return finish({"clauses": resolved_meta, "ambiguous": False,
                                   "truncated": False, "matches": []})
                rva, req_rva = payload
                info = self._anchor_info(rva, requested_rva=req_rva)
                drivers.append((mode, rva))
                resolved_meta.append({"clause": f"{mode}:{term}", "anchor": info})
            elif mode == "vtable":
                used_refs = True
                st, payload = self._resolve_vtable(term, limit)
                if st == "ambiguous":
                    return finish({"clauses": resolved_meta, "clause_ambiguous": True,
                                   "ambiguous_clause": f"vtable:{term}", "ambiguous": True,
                                   "matches": [], **payload})
                if st == "missing":
                    resolved_meta.append({"clause": f"vtable:{term}", "vtable": None, **payload})
                    return finish({"clauses": resolved_meta, "ambiguous": False,
                                   "truncated": False, "matches": []})
                vrva, slot, amb, bindings = payload
                slot_open = (slot is not None and any(
                    slot < b["slots"] and slot >= b.get("uncertain_from", b["slots"])
                    for b in bindings))
                has_open = any("uncertain_from" in b for b in bindings)
                vtable_amb |= amb or slot_open
                drivers.append(("vtable", (vrva, slot)))
                meta = {"clause": f"vtable:{term}", "vtable_rva": address(vrva),
                        "vtable_ambiguous": amb or slot_open, "bindings": bindings}
                if slot is not None:
                    meta["slot"] = slot
                    meta["slot_rva"] = address(vrva + 4 * slot)
                    meta["open_extent"] = slot_open
                elif has_open:
                    meta["has_open_extent"] = True
                resolved_meta.append(meta)
            elif mode == "tu":
                matches = self._paths(term, MAX_RESULTS, True)
                if not matches:
                    resolved_meta.append({"clause": f"tu:{term}", "paths": []})
                    return finish({"clauses": resolved_meta, "ambiguous": False,
                                   "truncated": False, "matches": []})
                if len(matches) > MAX_RESULTS:
                    raise ValueError("tu filter matches too many units; narrow the path")
                if len(matches) > 1 and not term.endswith("*"):
                    return finish({"clauses": resolved_meta, "clause_ambiguous": True,
                                   "ambiguous_clause": f"tu:{term}", "path_ambiguous": True,
                                   "paths": matches[:limit], "ambiguous": True,
                                   "truncated": len(matches) > limit, "matches": []})
                drivers.append(("tu", tuple(matches)))
                resolved_meta.append({"clause": f"tu:{term}", "paths": matches[:limit],
                                      "paths_truncated": len(matches) > limit})
            elif mode == "symbol":
                predicate("name", term)
                drivers.append(("symbol", term))
                alias_filters.append(_match_symbol(term))
                resolved_meta.append({"clause": f"symbol:{term}"})
            elif mode == "name":
                raw = _normalize_operator_query(_strip_global(term))
                predicate("word", raw.casefold())
                drivers.append(("name", raw))
                alias_filters.append(_match_name(raw))
                resolved_meta.append({"clause": f"name:{raw}"})
            elif mode == "token":
                raw = _normalize_operator_query(_strip_global(term))
                predicate("token", raw.casefold())
                drivers.append(("token", raw))
                resolved_meta.append({"clause": f"token:{raw}"})
            elif mode == "zh":
                raw = _normalize_operator_query(_strip_global(term))
                predicate("word", raw.casefold())
                used_zh = True
                drivers.append(("zh", raw))
                resolved_meta.append({"clause": f"zh:{raw}", "hint_only": True, "source": DONOR_WORKLIST})
            elif mode == "role":
                require(bool(term), "empty role filter")
                attrs.append(("role", term))
                resolved_meta.append({"clause": f"role:{term}"})
            elif mode == "owner":
                require(bool(term), "empty owner filter")
                attrs.append(("owner", term))
                resolved_meta.append({"clause": f"owner:{term}"})
            elif mode == "size":
                lo, hi = _parse_size(term)
                attrs.append(("size", (lo, hi)))
                resolved_meta.append({"clause": f"size:{term}"})
            elif mode == "named":
                flag = _parse_bool(term)
                attrs.append(("named", flag))
                resolved_meta.append({"clause": f"named:{'yes' if flag else 'no'}"})
        require(bool(drivers),
                "where query requires at least one indexed clause "
                "(callers, callees, vtable, symbol, name, token, tu, zh, status)")

        def probe_cost(item):
            kind, val = item
            if kind == "vtable":
                vrva, slot = val
                if slot is not None:
                    return 0
                return len(self.query("SELECT 1 FROM ref_slot WHERE vtable_rva=? LIMIT ?",
                                      (vrva, PROBE_LIMIT)).fetchall())
            if kind == "callers":
                return len(self.query("SELECT 1 FROM ref_call WHERE callee_rva=? LIMIT ?",
                                      (val, PROBE_LIMIT)).fetchall())
            if kind == "callees":
                return len(self.query("SELECT 1 FROM ref_call WHERE caller_rva=? LIMIT ?",
                                      (val, PROBE_LIMIT)).fetchall())
            if kind == "symbol":
                w, a = predicate("name", val)
                return len(self.query(f"SELECT 1 FROM names WHERE {w} LIMIT ?", (*a, PROBE_LIMIT)).fetchall())
            if kind == "name":
                w, a = predicate("word", val.casefold())
                return len(self.query("SELECT 1 FROM search_keys WHERE domain='name' AND " + w + " LIMIT ?",
                                      (*a, PROBE_LIMIT)).fetchall())
            if kind == "token":
                w, a = predicate("token", val.casefold())
                return len(self.query(f"SELECT 1 FROM tokens WHERE {w} LIMIT ?", (*a, PROBE_LIMIT)).fetchall())
            if kind == "tu":
                marks = ",".join("?" for _ in val)
                return len(self.query(f"SELECT 1 FROM functions WHERE tu IN ({marks}) LIMIT ?",
                                      (*val, PROBE_LIMIT)).fetchall())
            if kind == "status":
                return len(self.query("SELECT 1 FROM functions WHERE status=? LIMIT ?",
                                      (val, PROBE_LIMIT)).fetchall())
            w, a = predicate("word", val.casefold())
            return len(self.query("SELECT 1 FROM search_keys WHERE domain='zh' AND " + w + " LIMIT ?",
                                  (*a, PROBE_LIMIT)).fetchall())

        best_idx = 0
        if len(drivers) > 1:
            best_idx = min(range(len(drivers)), key=lambda i: probe_cost(drivers[i]))
        driver = drivers[best_idx]
        rest = drivers[:best_idx] + drivers[best_idx + 1:]

        dkind, dval = driver
        args = []
        where_parts = []
        fn_conds, fn_args = [], []
        driver_is_fn = False
        if dkind == "callers":
            from_sql, rva_col = "ref_call d", "d.caller_rva"
            where_parts.append("d.callee_rva=?")
            args.append(dval)
        elif dkind == "callees":
            from_sql, rva_col = "ref_call d", "d.callee_rva"
            where_parts.append("d.caller_rva=?")
            args.append(dval)
        elif dkind == "vtable":
            vrva, slot = dval
            from_sql, rva_col = "ref_slot d", "d.target_rva"
            if slot is not None:
                where_parts.append("d.vtable_rva=? AND d.slot=?")
                args.extend((vrva, slot))
            else:
                where_parts.append("d.vtable_rva=?")
                args.append(vrva)
        elif dkind == "symbol":
            w, a = predicate("d.name", dval)
            from_sql, rva_col = "names d", "d.rva"
            where_parts.append(w)
            args.extend(a)
        elif dkind == "name":
            w, a = predicate("d.word", dval.casefold())
            from_sql, rva_col = "search_keys d", "d.subject"
            where_parts.append("d.domain='name' AND " + w)
            args.extend(a)
        elif dkind == "token":
            w, a = predicate("d.token", dval.casefold())
            from_sql, rva_col = "tokens d", "d.rva"
            where_parts.append(w)
            args.extend(a)
        elif dkind == "tu":
            driver_is_fn = True
            from_sql, rva_col = "functions f", "f.rva"
            if len(dval) == 1:
                where_parts.append("f.tu=?")
            else:
                where_parts.append(f"f.tu IN ({','.join('?' for _ in dval)})")
            args.extend(dval)
        elif dkind == "status":
            driver_is_fn = True
            from_sql, rva_col = "functions f", "f.rva"
            where_parts.append("f.status=?")
            args.append(dval)
        else:  # zh
            w, a = predicate("k.word", dval.casefold())
            from_sql, rva_col = "search_keys k JOIN donors d ON d.rowid=k.subject", "d.rva"
            where_parts.append("k.domain='zh' AND " + w)
            args.extend(a)

        for kind, val in rest:
            if kind == "callers":
                where_parts.append(f"EXISTS (SELECT 1 FROM ref_call c WHERE c.caller_rva={rva_col} AND c.callee_rva=?)")
                args.append(val)
            elif kind == "callees":
                where_parts.append(f"EXISTS (SELECT 1 FROM ref_call c WHERE c.caller_rva=? AND c.callee_rva={rva_col})")
                args.append(val)
            elif kind == "vtable":
                vrva, slot = val
                if slot is not None:
                    where_parts.append(
                        f"EXISTS (SELECT 1 FROM ref_slot s WHERE s.target_rva={rva_col} AND s.vtable_rva=? AND s.slot=?)")
                    args.extend((vrva, slot))
                else:
                    where_parts.append(
                        f"EXISTS (SELECT 1 FROM ref_slot s WHERE s.target_rva={rva_col} AND s.vtable_rva=?)")
                    args.append(vrva)
            elif kind == "symbol":
                if val.endswith("*"):
                    w, a = predicate("n.name", val)
                    where_parts.append(f"EXISTS (SELECT 1 FROM names n WHERE n.rva={rva_col} AND {w})")
                    args.extend(a)
                else:
                    where_parts.append(f"EXISTS (SELECT 1 FROM names n WHERE n.name=? AND n.rva={rva_col})")
                    args.append(val)
            elif kind == "name":
                low = val.casefold()
                if _name_prefix(low):
                    w, a = predicate("word", low)
                    where_parts.append(
                        f"{rva_col} IN (SELECT subject FROM search_keys WHERE domain='name' AND {w})")
                    args.extend(a)
                else:
                    where_parts.append(
                        f"EXISTS (SELECT 1 FROM search_keys k WHERE k.domain='name' AND k.word=? AND k.subject={rva_col})")
                    args.append(low)
            elif kind == "token":
                low = val.casefold()
                if _name_prefix(low):
                    w, a = predicate("token", low)
                    where_parts.append(f"{rva_col} IN (SELECT rva FROM tokens WHERE {w})")
                    args.extend(a)
                else:
                    where_parts.append(f"EXISTS (SELECT 1 FROM tokens t WHERE t.token=? AND t.rva={rva_col})")
                    args.append(low)
            elif kind == "zh":
                w, a = predicate("k.word", val.casefold())
                where_parts.append(
                    f"{rva_col} IN (SELECT dn.rva FROM search_keys k JOIN donors dn ON dn.rowid=k.subject "
                    f"WHERE k.domain='zh' AND {w})")
                args.extend(a)
            elif kind == "tu":
                if len(val) == 1:
                    fn_conds.append("f.tu=?")
                else:
                    fn_conds.append(f"f.tu IN ({','.join('?' for _ in val)})")
                fn_args.extend(val)
            elif kind == "status":
                fn_conds.append("f.status=?")
                fn_args.append(val)

        for kind, val in attrs:
            if kind == "role":
                fn_conds.append("f.role=?")
                fn_args.append(val)
            elif kind == "owner":
                fn_conds.append("f.owner=?")
                fn_args.append(val)
            elif kind == "size":
                lo, hi = val
                if lo is not None:
                    fn_conds.append("f.size>=?")
                    fn_args.append(lo)
                if hi is not None:
                    fn_conds.append("f.size<=?")
                    fn_args.append(hi)
            elif kind == "named":
                fn_conds.append("f.name<>''" if val else "f.name=''")

        if driver_is_fn:
            where_parts.extend(fn_conds)
            args.extend(fn_args)
            sql = f"SELECT {rva_col} FROM {from_sql} WHERE {' AND '.join(where_parts)} ORDER BY {rva_col} LIMIT ?"
        else:
            if fn_conds or dkind == "zh":
                extra = (" AND " + " AND ".join(fn_conds)) if fn_conds else ""
                where_parts.append(f"EXISTS (SELECT 1 FROM functions f WHERE f.rva={rva_col}{extra})")
                args.extend(fn_args)
            sql = f"SELECT DISTINCT {rva_col} FROM {from_sql} WHERE {' AND '.join(where_parts)} ORDER BY {rva_col} LIMIT ?"

        if not alias_filters:
            af = None
        elif len(alias_filters) == 1:
            af = alias_filters[0]
        else:
            filters = tuple(alias_filters)
            af = lambda sym, search: any(fn(sym, search) for fn in filters)
            guards = [getattr(fn, "sql_guard", None) for fn in filters]
            if all(guards):
                af.sql_guard = (
                    "(" + " OR ".join(g[0] for g in guards) + ")",
                    tuple(arg for g in guards for arg in g[1]),
                )
        result = self._list(sql, tuple(args), limit, alias_filter=af)
        result["clauses"] = resolved_meta
        if used_zh:
            result["hint_only"] = True
        if vtable_amb:
            result["vtable_ambiguous"] = True
        if used_refs:
            result["coverage"] = self._ref_coverage()
        return result

    def find(self, query, limit=DEFAULT_LIMIT):
        require(type(limit) is int and 1 <= limit <= MAX_RESULTS, f"limit must be 1..{MAX_RESULTS}")
        require(isinstance(query, str) and 0 < len(query.strip()) <= 2048, "invalid query")
        q = query.strip()
        mode, term = split_query(q)
        if mode == "where":
            return self._where(_parse_clauses(term, explicit=True), limit)
        if any(ch.isspace() for ch in q):
            clauses = _parse_clauses(q, explicit=False)
            if clauses is not None:
                return self._where(clauses, limit)
        if mode in {"pending", "status", "link"} and self.meta.get("navigation_only"):
            raise ValueError(f"{mode} is unavailable in a navigation-only overlay")
        if mode in {"file", "tu", "pending", "includers"}:
            return self._file(term, limit, mode)
        if mode == "work":
            return self._work(term, limit)
        if mode in {"decl", "zh"}:
            return self._sites(mode, term, limit)
        if mode == "context":
            return self._context(term, limit)
        if mode == "va":
            return self._va_context(term, limit)
        if mode in {"callers", "callees"}:
            return self._call_relation(mode, term, limit)
        if mode == "vtable":
            return self._vtable_query(term, limit)
        if mode == "mentions":
            rows = records(self.query("SELECT path,line FROM mentions WHERE word=? ORDER BY path,line LIMIT ?",
                                      (term.casefold(), limit + 1)))
            return choices("text_candidates", rows, limit)
        if mode == "link":
            require("link" in self.meta, "no object inventory in this index")
            return {"link": lookup_link(self.db, term, limit=limit)}
        if mode == "status":
            require(self.meta["measured"], "status requires measured rows")
            return self._list("SELECT rva FROM functions WHERE status=? ORDER BY size DESC,rva LIMIT ?",
                              (term.upper(),), limit)
        return self._functions(q, limit)

    def _request(self, request):
        require(isinstance(request, dict) and request.get("revision") == self.meta["revision"],
                "expected the full indexed commit")
        if "checker" in request:
            require(self.meta["checker"] == request["checker"], "wrong measurement checker")
        query, limit = request.get("query"), request.get("limit", DEFAULT_LIMIT)
        require(type(limit) is int and 1 <= limit <= MAX_RESULTS and isinstance(query, str),
                f"expected query and optional integer limit 1..{MAX_RESULTS}")
        return query, limit

    def _envelope(self, query):
        result = {"query": query, "revision": self.meta["revision"],
                  "checker": self.meta["checker"], "hosted_verified": False}
        if self.meta.get("navigation_only"):
            result.update(navigation_only=True, refreshed_from=self.meta["refreshed_from"])
        return result

    def answer(self, request):
        query, limit = self._request(request)
        return {**self._envelope(query), **self.find(query, limit)}

    def response(self, request):
        """Validate the binding before reusing the compact JSON for a point query."""
        query, limit = self._request(request)
        meta = self._envelope(query)
        if RVA.fullmatch(query):
            cached = self._prepared(int(query, 16), limit)
            if cached:
                return pack(meta | detail_flags(cached[0]))[:-1] + b',"function":' + cached[1] + b'}'
        return pack({**meta, **self.find(query, limit)})


class Navigator(Search):
    def __init__(self, path, revision, checker=None, *, refresh_from=None, repo=ROOT):
        db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA trusted_schema=OFF")
            if refresh_from is None:
                db.execute("PRAGMA query_only=ON")
            else:
                require(checker is None, "--refresh-from cannot supply measurements for --checker")
                db.execute("PRAGMA temp_store=MEMORY")
            db.execute("PRAGMA cache_size=-65536")
            # Let SQLite map this local read-only index when the build supports it.
            db.execute("PRAGMA mmap_size=268435456")
            db.execute("BEGIN")
            require(db.execute("PRAGMA application_id").fetchone()[0] == 0x42464D45, "wrong database")
            if refresh_from is None:
                self.meta = json.loads(db.execute("SELECT record FROM metadata").fetchone()[0])
            else:
                from navigate_refresh import refresh
                self.meta = refresh(db, repo, refresh_from, revision)
                db.execute("PRAGMA query_only=ON")
            require(self.meta.get("schema") == VERSION and self.meta.get("revision") == revision,
                    "index was built for another revision or schema")
            require(db.execute("PRAGMA table_info(alias_search)").fetchone() is not None,
                    "missing alias search index, rebuild this database")
            require(checker is None or self.meta.get("checker") == checker, "wrong measurement checker")
        except Exception:
            db.close()
            raise
        rendered = self.meta.get("prepared", {})
        super().__init__(db, self.meta, rendered.get("limit") == DEFAULT_LIMIT and
                     rendered.get("renderer") == renderer_identity())

    def close(self):
        self.db.close()


def pack(data):
    return _ENCODE(data).encode()


def print_json(data):
    print(_ENCODE(data), flush=True)


# Suggestions never influence the query or the JSON stream.
_SUGGEST = {
    "caller": "callers:", "callee": "callees:", "sym": "symbol:", "rva": "context:",
    "fn": "name:", "src": "tu:", "header": "file:", "includer": "includers:",
    "provider": "link:", "vt": "vtable:",
}
_SOURCE_PATH = re.compile(r"(.+\.(cpp|c|h|hpp|hh|inl|inc|tbl))(?::\d+)?", re.I)


def _link_hint(symbol):
    if symbol.startswith("symbol:"):
        return f"Try link:{symbol[7:]} without the nested mode."
    if "*" in symbol:
        return "Use symbol: for wildcards, then pass the exact spelling to link:."
    if RVA.fullmatch(symbol):
        return f"Read primary_symbol from context:{symbol} before using link:."
    if "::" in symbol or symbol.startswith("name:"):
        return f"Look up name:{symbol.removeprefix('name:')} to get the decorated spelling."
    if not symbol.startswith(("?", "_", "@")):
        return f"Use the exact COFF spelling. For a C function try link:_{symbol}."
    if symbol.startswith(("_", "@")) and not symbol.startswith("__imp_") and "@" in symbol:
        return f"For a DLL import try link:__imp_{symbol}."


def cli_hint(query, result, *, db=None):
    """Give find users a next step only when there is no usable result."""
    if "link" in result:
        link = result["link"]
        return None if link["found"] else _link_hint(link["symbol"])
    if any(result.get(k) for k in ("function", "path", "matches", "paths", "declarations",
                                    "donor_hints", "text_candidates", "slots", "vtables",
                                    "ambiguous", "anchor_ambiguous")):
        return None
    anchor = result.get("anchor")
    if anchor:
        if result.get("relation") == "callers" and db is not None:
            rva = anchor["rva"]
            if db.execute("SELECT 1 FROM ref_slot WHERE target_rva=? LIMIT 1", (int(rva, 16),)).fetchone():
                return f"No direct calls decoded. A vtable slot targets {rva}. Inspect context:{rva}."
        return None

    q = query.strip()
    mode, term = split_query(q)
    path = _SOURCE_PATH.fullmatch(term if mode in {"context", "tu", "work"} else q)
    if path and mode not in {"file", "includers"}:
        name, ext = path.groups()
        if ext.lower() not in {"c", "cpp"}:
            return f"Look up file:{name} or includers:{name}."
        if mode not in {"tu", "work"}:
            return f"Look up tu:{name} or work:{name}."
    if mode and mode not in KNOWN_MODES:
        key = mode.lower()
        if key in KNOWN_MODES:
            return f"Query modes are lowercase. Try {key}:{term.strip()}."
        if key in _SUGGEST:
            return f"Try {_SUGGEST[key]}{term.strip()}."
        if key in {"public", "private", "protected", "[thunk]"}:
            return "Extract name:Class::Method from the demangled signature."
        return "Check the mode with find --help."
    first, *rest = q.split(maxsplit=1)
    if not mode and rest and first.lower() in KNOWN_MODES:
        return f"Try {first.lower()}:{rest[0]}."
    if re.search(r"\sfile:(?!:)", q):
        return "Use tu: to filter by translation unit in a where query."
    if not mode and "`" in q and "deleting" in q.casefold():
        return f"Try name:{q} for a deleting destructor."
    if mode not in {"", "name", "decl", "context", "callers", "callees"}:
        return None
    if re.search(r"(?<!operator)\(", term):
        return "Use name:Class::Method and omit the return type and parameters."
    if re.search(r"(?<!operator)<[^<>]+>", term):
        return "Omit template arguments or use symbol: with the exact spelling."
    if re.search(r"\s+(?:const|volatile)$", term):
        return "Omit trailing cv-qualifiers or use symbol: with the exact spelling."
    if re.search(r"\boperator\s+(?!(?:new|delete)\b)\w", term):
        return "Use symbol:??B* to find conversion operators."
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--rev", default="HEAD")
    parser.add_argument("--checker", help="expected snapshot checker SHA-256")
    parser.add_argument("--refresh-from", metavar="COMMIT", help="navigation-only overlay on this full DB commit")
    modes = parser.add_subparsers(dest="mode", required=True)
    build = modes.add_parser("build")
    build.add_argument("--state", type=Path, help="compact measurement file at the exact revision")
    build.add_argument("--objects", type=Path, help="optional directory of compiler objects and receipts")
    build.add_argument("--no-references", action="store_true")
    build.add_argument("--compact", action="store_true", help="skip pre-rendering the default owned-row views")
    find = modes.add_parser("find", epilog=(__doc__ or "").partition("Query modes")[2].lstrip(),
                            formatter_class=argparse.RawDescriptionHelpFormatter)
    find.add_argument("queries", nargs="+")
    find.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    modes.add_parser("serve")
    modes.add_parser("info")
    args = parser.parse_args()
    repo = args.repo.resolve()
    if args.mode == "build":
        require(args.refresh_from is None, "--refresh-from is only for info, find and serve")
        rev = resolve(repo, args.rev)
        print_json(create(repo, args.db, rev, checker=args.checker, state=args.state,
                          objects=args.objects, references=not args.no_references, prepare=not args.compact))
        return
    # Skip spawning git rev-parse when already given a 40-char commit ID:
    # direct mode pins against metadata.revision, refresh validates ^{commit}.
    rev = args.rev if FULL_OID.fullmatch(args.rev) else resolve(repo, args.rev)
    session = Navigator(args.db, rev, args.checker, refresh_from=args.refresh_from, repo=repo)
    try:
        if args.mode == "info":
            print_json(session.meta)
        elif args.mode == "find":
            for q in args.queries:
                answer = session.answer(dict(query=q, revision=rev, limit=args.limit))
                print_json(answer)
                hint = cli_hint(q, answer, db=session.db)
                if hint:
                    print(f"navigate hint: {hint}", file=sys.stderr, flush=True)
        else:
            for line in sys.stdin.buffer:
                try:
                    require(len(line) <= 16384, "request too large")
                    raw = session.response(json.loads(line))
                    sys.stdout.buffer.write(raw + b"\n")
                    sys.stdout.buffer.flush()
                except (ValueError, RecursionError, zlib.error) as exc:
                    print_json({"error": str(exc), "revision": rev})
    finally:
        session.close()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, sqlite3.Error, zlib.error) as error:
        sys.exit(f"navigate: {error}")
    except Exception as error:
        git_mod = sys.modules.get("tools.gates.git_objects")
        if git_mod is not None and isinstance(error, git_mod.ObjectError):
            sys.exit(f"navigate: {error}")
        raise
