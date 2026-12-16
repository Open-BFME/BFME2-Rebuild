"""Bind a protected PR scope, portable compiler plans and matrix result receipts."""

import json
import math
import re
from pathlib import Path

from common import digest
from compact_extras import (PAIRED_FIELDS, VALID_STATUSES, check_blockers, check_paired_fields,
                            check_select_any_facts)
from reporting import GATES, SYMBOL
from wide_plan import encoded, identity, plan

SIDES = {"base": "parent", "head": "candidate"}
SHA = re.compile(r"[a-f0-9]{64}\Z")
STATUS = re.compile(r"[A-Z][A-Z_]{0,31}\Z")
RVA = re.compile(r"0x[0-9a-fA-F]{1,8}\Z")
MAX_GATES = 512
GATE_CATEGORIES = ("annotations", "banned construct", "assembly", " asm ")
FINGERPRINT = re.compile(r"(?P<label>.+) (?P<digest>[0-9a-f]{64})\Z")


def gate_label(value):
    """The reduction category and owner-facing reporting.GATES phrase of one producer-origin gate occurrence."""
    reason = next((phrase for phrase in GATES if phrase in value), "native")
    category = next((label for label in GATE_CATEGORIES if label in value), "")
    if category == " asm ":
        category = "assembly"
    return category + " " + reason if category and category not in reason else reason


def gate_fingerprint(value):
    """`<label> <sha256(value)>` for one ordinalized occurrence (`phrase: digest#n`). Its label keeps the category and
    remedy; its digest keeps each occurrence distinct, so a second identical construct adds exactly one fingerprint
    and a construct that only moves keeps its fingerprint. The same rule serves the narrow, cached, wide, group and
    state routes, and state_snapshot.compact(prehashed=True) reads the digest back."""
    if not isinstance(value, str) or not value:
        raise ValueError("A native gate occurrence is malformed.")
    return gate_label(value) + " " + digest(value.encode("utf-8"))


def canonical_gate(value):
    """A gate fingerprint, unchanged, or the fingerprint of a raw producer-origin occurrence."""
    found = FINGERPRINT.fullmatch(value) if isinstance(value, str) else None
    if found and gate_label(found["label"]) == found["label"]:
        return value
    return gate_fingerprint(value)


def check_gate_budget(values):
    """At most 512 occurrences, refused before any set, truncation or boolean collapse."""
    if not isinstance(values, list):
        raise ValueError("The native comparison has malformed gate occurrences.")
    if len(values) > MAX_GATES:
        raise ValueError("The native comparison reported more than 512 gate occurrences.")
    return values


def gate_fingerprints(values):
    check_gate_budget(values)
    return sorted({gate_fingerprint(value) for value in values})


def digest_pins(scope):
    names = ("image_sha256", "profile_sha256", "checker", "policy_sha256")
    pins = {name: scope["policy" if name == "policy_sha256" and "policy" in scope else name] for name in names}
    if not all(isinstance(value, str) and SHA.fullmatch(value) for value in pins.values()):
        raise ValueError("The managed plan requires exact image, compiler profile, checker and policy pins.")
    return pins


def make(scope, commands, *, limit, weights=None, max_tus_per_shard=None):
    """Commands are portable native compiler instructions from the protected planner."""
    if scope.get("version", scope.get("schema")) != 1 or set(commands) != set(SIDES):
        raise ValueError("Unknown managed plan format.")
    paths = scope["request_paths"]
    if not isinstance(paths, list) or not paths or paths != sorted(set(paths)):
        raise ValueError("The managed native scope must identify each requested TU once.")
    weights = weights or {}
    input_rows, instructions = [], {}
    for input_side, side in SIDES.items():
        rows = commands[input_side]
        if [row["tu"] for row in rows] != paths:
            raise ValueError("Native compile instructions do not cover the complete planned scope.")
        instructions[side] = {row["tu"]: row for row in rows}
        for row in rows:
            if (set(row) != {"tu", "source", "flags", "env", "contract"}
                    or not isinstance(row["flags"], list) or not isinstance(row["env"], dict)):
                raise ValueError("A managed compile instruction is malformed.")
            path = row["tu"]
            input_rows.append({"side": side, "tu": path, "source": row["source"], "contract": row["contract"],
                               "weight": weights.get(path, 1)})
    pins = digest_pins(scope)
    binding = {name: scope[name] for name in ("base", "head", "tree")}
    partition = plan(binding, input_rows, image_sha256=pins["image_sha256"],
                     policy_sha256=pins["policy_sha256"], limit=limit,
                     max_tus_per_shard=max_tus_per_shard)
    return {"schema": 1, "scope_sha256": identity(scope), "pins": pins,
            "partition": partition, "instructions": instructions}


def assignment(document, index, *, expected):
    if type(index) is not int or index < 0 or index >= len(document["partition"]["shards"]):
        raise ValueError("Unknown managed matrix shard.")
    if identity(document) != expected:
        raise ValueError("The managed matrix plan has changed.")
    shard = document["partition"]["shards"][index]
    if shard["index"] != index:
        raise ValueError("The matrix assignment has an unexpected index.")
    instructions = {}
    for side in SIDES.values():
        instructions[side] = []
    for row in shard["compile"]:
        side, tu = row["side"], row["tu"]
        command = document["instructions"][side][tu]
        if any(command[field] != row[field] for field in ("source", "contract")):
            raise ValueError("A matrix instruction differs from its assignment.")
        instructions[side].append(command)
    return instructions


def compiler_receipt(document, index, rows):
    return {"schema": 1, "plan_sha256": identity(document["partition"]),
            "image_sha256": document["pins"]["image_sha256"], "shard": index, "results": rows}


def check_pct(value):
    """A finite, non-boolean percentage in [0.0, 100.0]."""
    return type(value) in (int, float) and math.isfinite(value) and 0.0 <= value <= 100.0


def check_row(row):
    if not isinstance(row, dict):
        return False
    rva, status, symbol = row.get("rva"), row.get("status"), row.get("symbol_sha256")
    return (isinstance(rva, str) and RVA.fullmatch(rva) is not None
            and status in VALID_STATUSES and type(row.get("credited", False)) is bool
            and row.get("proof") in (None, "proven", "unproven")
            and (not row.get("credited") or status == "MATCH")
            and ("pct" not in row or check_pct(row["pct"]))
            and ("symbol_sha256" not in row or symbol is None
                 or (status in ("PARTIAL", "MATCH") and isinstance(symbol, str) and SHA.fullmatch(symbol) is not None)))


def check_native(outcome):
    if isinstance(outcome, dict) and isinstance(outcome.get("gates"), list):
        check_gate_budget(outcome["gates"])
    if (not isinstance(outcome, dict) or type(outcome.get("object_verified", False)) is not bool
            or not isinstance(outcome.get("rows"), list) or not all(map(check_row, outcome["rows"]))
            or not isinstance(outcome.get("gates"), list)
            or any(not isinstance(gate, str) for gate in outcome["gates"])):
        raise ValueError("The native comparison has a malformed verdict.")
    if "blockers" in outcome:
        check_blockers(outcome["blockers"])
    if "select_any_facts" in outcome:
        check_select_any_facts(outcome["select_any_facts"])
    if any(name in outcome for name in PAIRED_FIELDS):
        check_paired_fields(outcome)
    if "unexpected_symbols" in outcome:
        pairs = outcome["unexpected_symbols"]
        if (not isinstance(pairs, list) or len(pairs) > 32
                or not all(isinstance(pair, list) and len(pair) == 2
                           and isinstance(pair[0], str) and SHA.fullmatch(pair[0])
                           and isinstance(pair[1], str) and SYMBOL.fullmatch(pair[1])
                           for pair in pairs)):
            raise ValueError("The native comparison has invalid unexpected symbol labels.")
    addresses = [int(row["rva"], 16) for row in outcome["rows"]]
    if len(addresses) != len(set(addresses)):
        raise ValueError("The native comparison repeated a row.")


def read_document(path):
    return json.loads(Path(path).read_bytes())


def write_document(path, document):
    Path(path).write_bytes(encoded(document))
