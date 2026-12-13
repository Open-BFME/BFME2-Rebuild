"""Read-only navigator queries shared by the interactive client and index builders.

Keep this module independent of decoder setup, Git access and compiler tooling.
"""

from contextlib import closing
import json
import sqlite3


def vtable_slot_bindings(slot, target_rva, bindings, listed, vtable_ambiguous):
    active = [dict(b) for b in bindings if slot < b["slots"]]
    open_extent = False
    slot_ambiguous = bool(vtable_ambiguous)
    for binding, expected in zip(active, listed, strict=True):
        binding["listed_target_rva"] = expected
        binding["slot_agrees"] = None if expected is None else expected == target_rva
        binding["open_extent"] = slot >= binding.get("uncertain_from", binding["slots"])
        if binding["open_extent"]:
            open_extent = True
        if binding["open_extent"] or binding["slot_agrees"] is False:
            slot_ambiguous = True
    return active, open_extent, slot_ambiguous


_PEER_COLUMNS = ("rva", "name", "role", "tu", "name_evidence", "confidence", "accepted_name_count")
_PEER_SELECT = ", ".join(f"r.{c}" for c in _PEER_COLUMNS)
_CALL_RELATIONS = (("callers", "callee_rva", "caller_rva"),
                   ("callees", "caller_rva", "callee_rva"))
_VTABLE_SELECT = "vtable_rva, ambiguous, bindings"


def _format_slot(entry: dict, rva: int, parsed_bindings=None) -> dict:
    slot = entry["slot"]
    entry["slot_rva"] = entry["vtable_rva"] + 4 * slot
    if parsed_bindings is None:
        parsed_bindings = json.loads(entry["bindings"])
    entry["bindings"], _, entry["ambiguous"] = vtable_slot_bindings(
        slot, rva, parsed_bindings, json.loads(entry.pop("listed")), entry["ambiguous"])
    return entry


def lookup_references(db: sqlite3.Connection, rva: int, limit: int = 30, *, coverage: dict | None = None) -> dict:
    """Return at most limit entries per relation, ordered by call site or table and slot."""
    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a non-negative integer")
    cur = db.cursor()
    cur.row_factory = None
    try:
        if coverage is None:
            coverage = json.loads(cur.execute("SELECT metrics FROM ref_meta").fetchone()[0])
        row = cur.execute("SELECT * FROM ref_code WHERE rva=?", (rva,)).fetchone()
        if row is not None:
            row = dict(zip((c[0] for c in cur.description), row))
        result = dict(rva=rva, row=row, coverage=coverage, truncated={},
                      row_status=row["decode"] if row else "not_indexed")

        def fetch(key, sql):
            rows = cur.execute(sql, (rva, limit + 1)).fetchall()
            result["truncated"][key] = len(rows) > limit
            keys = tuple(c[0] for c in cur.description)
            result[key] = [dict(zip(keys, item)) for item in rows[:limit]]

        for key, match, peer in _CALL_RELATIONS:
            fetch(key, f"""SELECT c.*, {_PEER_SELECT}
                           FROM ref_call c JOIN ref_code r ON r.rva=c.{peer}
                           WHERE c.{match}=? ORDER BY c.site_rva LIMIT ?""")
        fetch("vtable_slots", """SELECT s.*, v.ambiguous, v.bindings FROM ref_slot s
                                 JOIN ref_vtable v USING(vtable_rva) WHERE s.target_rva=?
                                 ORDER BY s.vtable_rva, s.slot LIMIT ?""")
    finally:
        cur.close()
    # Several slots can refer to a single table. Share only the decoded input
    # within this request. The caller owns all the dictionaries in its result.
    tables = {}
    for entry in result["vtable_slots"]:
        raw = entry["bindings"]
        if raw not in tables:
            tables[raw] = json.loads(raw)
        _format_slot(entry, rva, tables[raw])
    return result


LIBRARIES = "ci/nightly/link-names/library-names.txt"
_DETAILS = {
    "callers": ("caller_count", "undefined, weak_target, forced, unresolved", "source"),
    "providers": ("provider_count", "kind, comdat, section", "source"),
    "references": ("reference_count", "section, section_offset, kind, caller_symbol, caller_rva",
                   "has_rva DESC, source, section, ordinal"),
    "aliases": ("alias_count", "target", "source, target"),
}
_BOOL_FIELDS = ("emitted", "missing", "duplicate", "library", "linker_known", "needed")


def _has_provider_selection(cursor: sqlite3.Cursor) -> bool:
    return cursor.execute("PRAGMA table_info(link_provider_selection)").fetchone() is not None


def _provider_strength(kind: str, comdat, selection) -> str:
    # Match ci/nightly/planner/resolve.py: NODUPLICATES (sel=1) is strong;
    # other COMDATs and common symbols are mergeable.
    if kind == "common" or (comdat and selection != 1):
        return "mergeable"
    return "strong"


def _format_lookup(symbol: str, sym_cols: tuple[str, ...], row, limit: int, fetch_detail) -> dict:
    result = dict(zip(sym_cols, row)) if row is not None else {}
    result.update(symbol=symbol, found=row is not None, truncated=False)
    for field in _BOOL_FIELDS:
        result[field] = bool(result.get(field))
    result["provided"] = result["needed"] and not result["missing"]
    result["library_providers"] = [LIBRARIES] if result["library"] else []
    for table, (count, fields, order) in _DETAILS.items():
        total = result.setdefault(count, 0)
        result[table] = []
        if total > limit:
            result["truncated"] = True
        if total and limit:
            result[table] = fetch_detail(table, fields, order)
    result.setdefault("mapped_reference_count", 0)
    return result


def lookup_link(db: sqlite3.Connection, symbol: str, limit: int = 30) -> dict:
    """Exact case-sensitive lookup. Each detail list has a limit. Counts include all rows."""
    if not isinstance(symbol, str) or type(limit) is not int or limit < 0:
        raise ValueError("expected a symbol string and nonnegative integer limit")
    with closing(db.cursor()) as cursor:
        cursor.row_factory = None
        cursor.execute("SELECT * FROM link_symbols WHERE symbol = ?", (symbol,))
        sym_cols = tuple(c[0] for c in cursor.description)
        row = cursor.fetchone()

        def fetch(table, fields, order):
            if table == "providers" and _has_provider_selection(cursor):
                cursor.execute("""SELECT s.tu, p.kind, p.comdat, p.section, ps.selection
                                  FROM link_providers p JOIN link_sources s ON s.id = p.source
                                  LEFT JOIN link_provider_selection ps
                                    ON ps.symbol = p.symbol AND ps.source = p.source
                                  WHERE p.symbol = ? ORDER BY p.source LIMIT ?""", (symbol, limit))
                return [dict(tu=tu, kind=kind, comdat=comdat, section=section,
                             selection=selection, strength=_provider_strength(kind, comdat, selection))
                        for tu, kind, comdat, section, selection in cursor]
            cursor.execute(f"""SELECT tu, {fields} FROM link_{table} JOIN link_sources ON id = source
                               WHERE symbol = ? ORDER BY {order} LIMIT ?""", (symbol, limit))
            keys = tuple(c[0] for c in cursor.description)
            return [dict(zip(keys, values)) for values in cursor]

        return _format_lookup(symbol, sym_cols, row, limit, fetch)
