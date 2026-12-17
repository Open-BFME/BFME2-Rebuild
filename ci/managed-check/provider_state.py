"""Bind unchanged select-any providers to the protected plan before partitioning its TUs."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys

from common import read

STATE = Path(__file__).resolve().parents[1] / "managed-state"
JUDGE = Path(__file__).resolve().parents[2] / "tools" / "judge"
sys.path.append(str(STATE))
ENTRY = re.compile(rb"([0-9a-f]{64})  ([^\s].*)")


def eligible(snapshot, identity, affected, changed):
    if (set(snapshot) != set(identity) | {"evidence"}
            or any(snapshot[key] != value for key, value in identity.items())):
        return {}
    excluded = {p.casefold() for p in affected}
    changed_ci = {p.casefold() for p in changed}
    providers = {}
    for tu, entry in snapshot["evidence"].items():
        native = entry.get("wide_native", entry["native"])
        compiler = entry["compiler"]
        if (tu.casefold() in excluded or tu.casefold() in changed_ci or native.get("object_verified") is not True
                or native.get("error") or compiler["tu"] != tu or compiler["status"] != "compiled"
                or any(path.casefold() in changed_ci for path, _ in compiler["dependencies"])):
            continue
        nonmatches = {int(row["rva"], 16) for row in native["rows"] if row["status"] != "MATCH"}
        rows = [rva for rva in native.get("select_any_matches", []) if rva not in nonmatches]
        if rows:
            providers[tu] = rows
    return providers


def for_plan(git, base, affected, changed):
    path = os.environ.get("BFME_PROVIDER_STATE")
    if not path or not Path(path).is_file():
        return {}
    from state_evidence import LIMIT, header
    tree = git.value("rev-parse", base + "^{tree}")
    try:
        rows = eligible(read(path, LIMIT), header(base, tree), affected, changed)
    except (OSError, KeyError, ValueError, TypeError, AttributeError):
        rows = {}
    return {"select_any": rows} if rows else {}


def expand_witnesses(providers, ledger):
    """(tu, key) for each saved provider row the pinned ledger attributes to exactly one linked, owned object."""
    result = []
    for tu, addresses in providers.items():
        units = ledger["objects"].get(tu, ())
        if len(units) != 1:
            continue
        unit = units[0]
        owner = unit["object_id"]
        order = str(unit.get("link_index", ""))
        if unit.get("library") or unit.get("contradictions") or not order.isascii() or not order.isdecimal():
            continue
        for address in addresses:
            row = ledger["rows"].get(address)
            if (row and row["object"] == owner and row.get("object_id", owner) == owner
                    and row.get("role") in ("owned", "comdat") and not row.get("membership_hypothesis")):
                key = {"owner": owner, "object": owner, "rva": address,
                       "symbol": row["name"], "link_index": int(order)}
                result.append((tu, key))
    return result


def witnesses(providers, judge):
    return expand_witnesses(providers, judge.map_index(judge.MAP))


def verify_bundle(root):
    """`sha256sum -c` of a sealed bundle, in process. Nothing from ROOT is imported before this passes."""
    root = Path(root)
    raw = (root / "bundle.sha256").read_bytes()
    lines = raw.split(b"\n")
    if not raw.endswith(b"\n") or b"\r" in raw or len(lines) < 2:
        raise ValueError(f"{root}/bundle.sha256 is malformed.")
    for line in lines[:-1]:
        found = ENTRY.fullmatch(line)
        if not found:
            raise ValueError(f"{root}/bundle.sha256 has a malformed entry.")
        name = found.group(2).decode("utf-8")
        target = root / name
        if target.is_symlink() or not target.is_file():
            raise ValueError(f"{root}/{name} is missing from its sealed bundle.")
        if hashlib.sha256(target.read_bytes()).hexdigest() != found.group(1).decode("ascii"):
            raise ValueError(f"{root}/{name} differs from its seal.")
    return True


def pre_resolve_witnesses(git, base, providers):
    """Sorted [tu, owner, rva, symbol, link_index] witness rows for the plan's select-any-witnesses.json, expanded
    once at planning time against the pinned ledger; [] when no saved provider exists. tools/judge is verified
    against its seal before identity_index is imported or the ledger is read."""
    if not providers:
        return []
    verify_bundle(JUDGE)
    spec = importlib.util.spec_from_file_location("bfme_plan_identity_index", JUDGE / "identity_index.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    document = json.loads(git.run("cat-file", "blob", f"{base}:config/map.json").stdout)
    rows = {(tu, key["owner"], key["rva"], key["symbol"], key["link_index"])
            for tu, key in expand_witnesses(providers, module.map_index(document))}
    return [list(row) for row in sorted(rows)]
