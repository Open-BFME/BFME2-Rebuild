"""Exact single-pass select-any provider resolution over complete compact side tables.

Standard library and common.py only: the merge-queue report job checks out ci/managed-check alone (no
ci/managed-nt2, no tools/judge), and it resolves the complete group here. The pass is
tools/judge/emission_policy.py resolve_batch_extras over bounded facts: the provider pool is frozen from the TUs
verified before the pass plus the saved witnesses of unmeasured TUs, a candidate resolves only on exactly one
matching provider that LINK places earlier, and a TU verified by this pass never provides in it.
"""
import copy
import json
from pathlib import Path
import re

from common import HEX40, HEX64, digest, encoded

WITNESS_FILE = "select-any-witnesses.json"
WITNESS_SCHEMA = 1
MAX_WITNESS_BYTES = 16 * 1024**2
MAX_WITNESSES = 200_000
MAX_FACTS = 4096
MAX_ROWS = 8192
MAX_UNITS = 4096
RECEIPT_SCHEMA = 1
MAX_RECEIPT = 4 * 1024**2
VALID_STATUSES = frozenset({"MATCH", "PARTIAL", "MISSING", "MISNAMED", "WRONG_REFERENCE", "COMPILE_ERROR",
                            "UNKNOWN_RVA"})
LOSS_STATUSES = frozenset({"MISSING", "MISNAMED", "WRONG_REFERENCE", "COMPILE_ERROR"})
BLOCKER_KINDS = frozenset({"emitted-row", "unexpected-code", "owned-order", "placeholder-virtual", "native-object"})
# Refusals a complete select-any resolution can change: every structural blocker kind and VERIFIED retention.
RESOLVED_RULES = BLOCKER_KINDS | {"verified"}
FACT_KEYS = frozenset({"verified", "providers", "candidates", "rejected_extras", "independent_blockers",
                       "has_non_extra_blockers"})
PAIRED_FIELDS = ("objects_identical", "unexplained_drift_units_ordinary", "unexplained_drift_units_strict",
                 "partial_conditional_rows", "partial_regressed", "emitted_complete_rows")
CONDITIONAL_KEYS = frozenset({"role", "rva", "body_changed", "symbol_sha256", "base_status", "head_status",
                              "base_tenths", "head_tenths", "in_edited_scope", "explained_ordinary",
                              "explained_strict"})
RVA8 = re.compile(r"0x[0-9A-F]{8}\Z")
STATUS = re.compile(r"[A-Z][A-Z_]{0,31}\Z")
RUN = re.compile(r"[1-9][0-9]{0,19}\Z")


def _text(value, limit):
    return (isinstance(value, str) and 0 < len(value) <= limit and value.isascii() and value.isprintable()
            and not any(char.isspace() for char in value))


def _int(value, low, high):
    return type(value) is int and low <= value <= high


def _tu(value):
    return _text(value, 512) and value.startswith("src/") and ".." not in value.split("/")


def _sorted_unique(items):
    keys = [tuple(item) for item in items]
    return keys == sorted(set(keys))


def _identity(owner, rva, symbol, link_index):
    return _text(owner, 256) and _int(rva, 1, 2**32 - 1) and _text(symbol, 16384) and _int(link_index, 0, 10**9)


# ------------------------------------------------------------------------------------------------ saved witnesses
def check_witness_rows(rows):
    """[tu, owner, rva, symbol, link_index] rows, sorted and unique, each a saved provider of an unmeasured TU."""
    if (not isinstance(rows, list) or len(rows) > MAX_WITNESSES
            or not all(isinstance(row, (list, tuple)) and len(row) == 5 and _tu(row[0]) and _identity(*row[1:])
                       for row in rows)
            or not _sorted_unique(rows)):
        raise ValueError("The select-any witnesses are malformed.")
    return [tuple(row) for row in rows]


def witness_document(base, rows):
    if not isinstance(base, str) or not HEX40.fullmatch(base):
        raise ValueError("Select-any witnesses name an exact protected base.")
    return {"schema": WITNESS_SCHEMA, "base": base, "rows": [list(row) for row in check_witness_rows(rows)]}


def write_witnesses(directory, base, rows):
    """Write the witness artifact once and return the binding the protected plan carries before its hash."""
    payload = encoded(witness_document(base, rows))
    if len(payload) > MAX_WITNESS_BYTES:
        raise ValueError("The select-any witnesses exceed their artifact allowance.")
    target = Path(directory) / WITNESS_FILE
    target.write_bytes(payload)
    return {"path": WITNESS_FILE, "sha256": digest(payload), "bytes": len(payload), "count": len(rows)}


def check_witness_binding(binding):
    if (not isinstance(binding, dict) or set(binding) != {"path", "sha256", "bytes", "count"}
            or binding["path"] != WITNESS_FILE or not isinstance(binding["sha256"], str)
            or not HEX64.fullmatch(binding["sha256"]) or not _int(binding["bytes"], 1, MAX_WITNESS_BYTES)
            or not _int(binding["count"], 0, MAX_WITNESSES)):
        raise ValueError("The protected plan has a malformed select-any witness binding.")
    return binding


def load_witnesses(directory, binding, *, base):
    """Saved witnesses bound by digest, size and count. An empty set is explicit; a missing file is an error."""
    check_witness_binding(binding)
    path = Path(directory) / WITNESS_FILE
    if path.is_symlink() or not path.is_file():
        raise ValueError("The bound select-any witness artifact is missing.")
    with path.open("rb") as stream:
        raw = stream.read(MAX_WITNESS_BYTES + 1)
    if len(raw) != binding["bytes"] or digest(raw) != binding["sha256"]:
        raise ValueError("The select-any witness artifact differs from its protected binding.")
    document = json.loads(raw)
    if (not isinstance(document, dict) or set(document) != {"schema", "base", "rows"}
            or document["schema"] != WITNESS_SCHEMA or document["base"] != base
            or encoded(document) != raw):
        raise ValueError("The select-any witness artifact belongs to another protected base.")
    rows = check_witness_rows(document["rows"])
    if len(rows) != binding["count"]:
        raise ValueError("The select-any witness count differs from its protected binding.")
    return rows


# ---------------------------------------------------------------------------------------- per-TU transported facts
def check_select_any_facts(facts):
    """Bounded pre-resolution facts: resolve_batch_extras inputs of one measured TU on one side."""
    if not isinstance(facts, dict) or set(facts) != FACT_KEYS:
        raise ValueError("A native receipt has malformed select-any facts.")
    providers, candidates = facts["providers"], facts["candidates"]
    independent = facts["independent_blockers"]
    if (type(facts["verified"]) is not bool or type(facts["has_non_extra_blockers"]) is not bool
            or not _int(facts["rejected_extras"], 0, MAX_ROWS)
            or not isinstance(independent, dict) or set(independent) != {"count", "sha256"}
            or not _int(independent["count"], 0, 10**6) or not isinstance(independent["sha256"], str)
            or not HEX64.fullmatch(independent["sha256"])
            or not isinstance(providers, list) or len(providers) > MAX_FACTS
            or not all(isinstance(p, list) and len(p) == 4 and _identity(*p) for p in providers)
            or not _sorted_unique(providers)
            or not isinstance(candidates, list) or len(candidates) > min(MAX_FACTS, facts["rejected_extras"])
            or not all(isinstance(c, list) and len(c) == 5 and _identity(*c[:4]) and isinstance(c[4], str)
                       and HEX64.fullmatch(c[4]) for c in candidates)
            or not _sorted_unique(candidates)
            or len({c[4] for c in candidates}) != len(candidates)
            or facts["has_non_extra_blockers"] != (independent["count"] > 0)
            or facts["verified"] != (not facts["has_non_extra_blockers"] and facts["rejected_extras"] == 0)):
        raise ValueError("A native receipt has inconsistent select-any facts.")
    return facts


def check_blockers(blockers):
    if (not isinstance(blockers, list) or len(blockers) > MAX_ROWS
            or not all(isinstance(fact, list) and len(fact) == 2 and fact[0] in BLOCKER_KINDS
                       and isinstance(fact[1], str) and HEX64.fullmatch(fact[1]) for fact in blockers)
            or not _sorted_unique(blockers)):
        raise ValueError("A native receipt has invalid verification facts.")
    return blockers


def check_partial_facts(rows):
    """[rva, reason, before_tenths, after_status, after_tenths] for every PARTIAL loss or drop of one TU."""
    def valid(row):
        if not (isinstance(row, list) and len(row) == 5 and isinstance(row[0], str) and RVA8.fullmatch(row[0])
                and _int(row[2], 0, 1000)):
            return False
        reason, status, after = row[1], row[3], row[4]
        if reason == "loss":
            return status in LOSS_STATUSES and after is None
        return reason == "drop" and status == "PARTIAL" and _int(after, 0, 1000) and row[2] - after > 1
    if not isinstance(rows, list) or len(rows) > MAX_ROWS or not all(map(valid, rows)) or not _sorted_unique(rows):
        raise ValueError("A native receipt has malformed PARTIAL regression facts.")
    return rows


def _check_units(units):
    if units is not None and (not isinstance(units, list) or len(units) > MAX_UNITS
                              or not all(_text(unit, 512) for unit in units) or units != sorted(set(units))):
        raise ValueError("A native receipt has malformed object drift units.")


def _check_conditional(rows):
    def tenths(value):
        return value is None or _int(value, 0, 1000)
    if rows is not None and (not isinstance(rows, list) or len(rows) > MAX_ROWS or not all(
            isinstance(row, dict) and set(row) == CONDITIONAL_KEYS and _text(row["role"], 32)
            and _int(row["rva"], 1, 2**32 - 1)
            and all(type(row[key]) is bool for key in ("body_changed", "in_edited_scope", "explained_ordinary",
                                                        "explained_strict"))
            and (row["symbol_sha256"] is None or (isinstance(row["symbol_sha256"], str)
                                                  and HEX64.fullmatch(row["symbol_sha256"])))
            and row["base_status"] in VALID_STATUSES and row["head_status"] in VALID_STATUSES
            and tenths(row["base_tenths"]) and tenths(row["head_tenths"]) for row in rows)):
        raise ValueError("A native receipt has malformed PARTIAL conditional rows.")


def check_paired_fields(record):
    """Mandatory per-TU paired facts of the head side. Never dropped for size."""
    if not isinstance(record, dict) or any(name not in record for name in PAIRED_FIELDS):
        raise ValueError("A native head receipt omitted its mandatory paired facts.")
    identical = record["objects_identical"]
    if identical is not None and type(identical) is not bool:
        raise ValueError("A native head receipt has a malformed object identity.")
    if record.get("error") and identical is not None:
        raise ValueError("A compile error has no object identity.")
    ordinary, strict = record["unexplained_drift_units_ordinary"], record["unexplained_drift_units_strict"]
    _check_units(ordinary)
    _check_units(strict)
    if identical is True and (ordinary != [] or strict != []):
        raise ValueError("Identical objects cannot carry unexplained drift.")
    _check_conditional(record["partial_conditional_rows"])
    check_partial_facts(record["partial_regressed"])
    rows = record["emitted_complete_rows"]
    if (not isinstance(rows, list) or len(rows) > MAX_ROWS
            or not all(isinstance(row, list) and len(row) == 2 and isinstance(row[0], str) and RVA8.fullmatch(row[0])
                       and isinstance(row[1], str) and STATUS.fullmatch(row[1]) for row in rows)
            or [row[0] for row in rows] != sorted({row[0] for row in rows})):
        raise ValueError("A native head receipt has malformed complete emitted rows.")
    return record


def check_side_record(record, side):
    """Pre-resolution select-any facts on both sides; the paired facts only on the head ("candidate") side."""
    if side not in ("parent", "candidate") or not isinstance(record, dict):
        raise ValueError("Unknown native receipt side.")
    check_select_any_facts(record.get("select_any_facts"))
    if side == "candidate":
        check_paired_fields(record)
    elif any(name in record for name in PAIRED_FIELDS):
        raise ValueError("A parent receipt carries head-only paired facts.")
    return record


# ------------------------------------------------------------------------------------------ the single exact pass
def _core(tu, record):
    if not _tu(tu) or not isinstance(record, dict) or type(record.get("object_verified")) is not bool:
        raise ValueError("A compact side table has a malformed translation unit record.")
    check_blockers(record.get("blockers"))
    facts = check_select_any_facts(record.get("select_any_facts"))
    if record["object_verified"] != facts["verified"]:
        raise ValueError("A compact side table is not in its pre-resolution state.")
    present = {fact[1] for fact in record["blockers"] if fact[0] == "unexpected-code"}
    if any(candidate[4] not in present for candidate in facts["candidates"]):
        raise ValueError("A select-any candidate has no unexpected-code blocker.")
    return facts


def resolve_compact_extras(side_tables, pre_resolved_witnesses=()):
    """Resolve one complete side in one pass and return new tables (the input is not changed)."""
    if not isinstance(side_tables, dict):
        raise ValueError("Resolve one complete side table.")
    tables = copy.deepcopy(side_tables)
    facts = {tu: _core(tu, record) for tu, record in tables.items()}
    witnesses = check_witness_rows([list(row) for row in pre_resolved_witnesses])
    pool = {}
    for tu in sorted(tables):
        if facts[tu]["verified"]:
            for owner, rva, symbol, link_index in facts[tu]["providers"]:
                pool.setdefault((owner, rva, symbol), []).append((tu, link_index))
    measured = {tu.casefold() for tu in tables}
    for tu, owner, rva, symbol, link_index in witnesses:
        # The measured side overrides saved state for the same unit.
        if tu.casefold() not in measured:
            pool.setdefault((owner, rva, symbol), []).append((tu, link_index))
    for tu in sorted(tables):
        record, current = tables[tu], facts[tu]
        resolved = set()
        for owner, rva, symbol, link_index, blocker in current["candidates"]:
            matches = pool.get((owner, rva, symbol), [])
            if len(matches) == 1 and matches[0][1] < link_index:
                resolved.add(blocker)
        if not resolved:
            continue
        record["blockers"] = [fact for fact in record["blockers"]
                              if not (fact[0] == "unexpected-code" and fact[1] in resolved)]
        if "unexpected_symbols" in record:
            record["unexpected_symbols"] = [pair for pair in record["unexpected_symbols"] if pair[0] not in resolved]
        remaining = current["rejected_extras"] - len(resolved)
        record["object_verified"] = not current["has_non_extra_blockers"] and remaining == 0
    return tables


def resolved_refusals(base_tables, head_tables):
    """Structural blocker kinds and VERIFIED loss per TU, rebuilt from complete resolved base and head tables."""
    if not isinstance(base_tables, dict) or not isinstance(head_tables, dict) or set(base_tables) != set(head_tables):
        raise ValueError("Resolved refusals need one complete pair of side tables.")
    rules, per_unit = set(), {}
    for tu in sorted(head_tables):
        before, after = base_tables[tu], head_tables[tu]
        added = {tuple(fact) for fact in check_blockers(after["blockers"])} - {
            tuple(fact) for fact in check_blockers(before["blockers"])}
        kinds = {kind for kind, _ in added}
        if before["object_verified"] and not after["object_verified"]:
            kinds.add("verified")
        if kinds:
            per_unit[tu] = sorted(kinds)
            rules |= kinds
    return rules, per_unit


# --------------------------------------------------------------------------------- merge-queue per-shard receipts
def receipt_record(outcome, side):
    """The source-free per-TU record a merge-queue shard transports for the group's resolution."""
    record = {"object_verified": bool(outcome["object_verified"]), "blockers": outcome["blockers"],
              "select_any_facts": outcome["select_any_facts"]}
    if side == "candidate":
        record.update({name: outcome[name] for name in PAIRED_FIELDS})
        if outcome.get("error"):
            record["error"] = True
    return check_side_record(record, side)


def check_group_receipt(receipt, *, run, binding, rollout):
    """One shard's mandatory receipt: this exact run attempt, plan, revision and rollout; complete pre-resolution
    tables for both sides; and the refusals the shard decided without select-any resolution."""
    fields = {"schema", "run", "binding", "object_drift_mode", "object_drift_generation", "tables",
              "independent_rules"}
    if (not isinstance(receipt, dict) or set(receipt) != fields or receipt["schema"] != RECEIPT_SCHEMA
            or receipt["run"] != run or receipt["binding"] != binding
            or {key: receipt[key] for key in ("object_drift_mode", "object_drift_generation")} != rollout):
        raise ValueError("A merge-queue receipt is stale, foreign or from another attempt.")
    tables, rules = receipt["tables"], receipt["independent_rules"]
    if (not isinstance(tables, dict) or set(tables) != {"base", "head"}
            or not isinstance(tables["base"], dict) or not tables["base"]
            or set(tables["base"]) != set(tables["head"]) or len(tables["base"]) > 64):
        raise ValueError("A merge-queue receipt has incomplete side tables.")
    for side, name in (("base", "parent"), ("head", "candidate")):
        for tu, record in tables[side].items():
            allowed = {"object_verified", "blockers", "select_any_facts"}
            if name == "candidate":
                allowed |= set(PAIRED_FIELDS) | {"error"}
            if set(record) - allowed or (record.get("error", True) is not True):
                raise ValueError("A merge-queue receipt carries private or unsupported fields.")
            _core(tu, record)
            check_side_record(record, name)
    if (not isinstance(rules, list) or rules != sorted(set(rules)) or set(rules) & RESOLVED_RULES
            or not all(_text(rule, 64) for rule in rules)):
        raise ValueError("A merge-queue receipt has malformed independent refusals.")
    return receipt


def run_binding(env):
    run, attempt = env.get("GITHUB_RUN_ID", ""), env.get("GITHUB_RUN_ATTEMPT", "")
    if not RUN.fullmatch(run) or not RUN.fullmatch(attempt):
        raise ValueError("Merge-queue artifacts require an exact Actions run and attempt.")
    return {"id": run, "attempt": attempt}
