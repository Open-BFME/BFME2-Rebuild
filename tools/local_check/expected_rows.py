#!/usr/bin/env python3
"""Audit .c.json and .cpp.json sidecars against the map in a Git tree (default HEAD).

    python3 tools/local_check/expected_rows.py --rev HEAD
    python3 tools/local_check/expected_rows.py --rev HEAD --patch > /tmp/rows.patch

Uses the checker in this checkout. Ignores unstaged and staged edits. Repairs
only row order, symbol names, aliases and their evidence with unchanged row
membership and shape. Diagnostics go to stderr. Exit 0 means clean or requested
patch generated, 1 means drift, 2 means invalid input or unsafe repair. No
patch is emitted on a refusal.
"""
import argparse
import ast
import difflib
import io
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.gates.git_objects import Git, ObjectError
from tools.judge.identity_index import map_index

SYMBOL_FIELDS = {"name", "accepted_names", "name_evidence", "evidence", "confidence"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def emitted_roles(path=ROOT / "tools/judge/bin/judge.py"):
    # The judge sets up Wine, the runner and the cache on import.
    tree = ast.parse(path.read_text(encoding="utf-8"), str(path))
    assignments = [node for node in tree.body if isinstance(node, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "EMITTED" for t in node.targets)]
    require(len(assignments) == 1 and isinstance(assignments[0].value, ast.Set),
            "expected one literal EMITTED set in the judge")
    roles = ast.literal_eval(assignments[0].value)
    require(roles and all(isinstance(r, str) and r for r in roles), "invalid EMITTED roles")
    return roles


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def invalid_number(token):
    raise ValueError(f"invalid JSON number {token!r}")


def document(data):
    value = json.loads(data.decode("utf-8"), object_pairs_hook=unique_keys,
                       parse_constant=invalid_number)
    require(isinstance(value, dict), "expected a JSON object")
    return value


def check_tu(tu):
    require(isinstance(tu, str) and re.fullmatch(r"src/(?:[A-Za-z0-9_+.-]+/)*[A-Za-z0-9_+.-]+\.(?i:c|cpp)", tu)
            and all(part and not part.endswith(".") and part.lower() != ".git"
                    and not re.fullmatch(r"(?i:con|aux|nul|prn|com[1-9]|lpt[1-9])", part.split(".")[0])
                    for part in tu.split("/")), f"unsafe TU path {tu!r}")


def row_address(row):
    require(isinstance(row, dict), "expected a row object")
    rva = row.get("rva")
    require(isinstance(rva, str) and re.fullmatch(r"0[xX][0-9a-fA-F]{1,8}", rva),
            f"invalid row RVA {rva!r}")
    names = row.get("accepted_names")
    require(isinstance(row.get("role"), str) and row["role"] and row["role"].strip() == row["role"]
            and isinstance(row.get("object"), str)
            and type(row.get("size")) is int and row["size"] > 0
            and isinstance(row.get("name"), str)
            and isinstance(names, list) and all(isinstance(n, str) for n in names),
            f"malformed row at {rva}")
    return int(rva, 16)


def ledger_index(ledger):
    snapshot = ledger.get("snapshot")
    require(isinstance(snapshot, str) and re.fullmatch("[0-9a-f]{64}", snapshot),
            "invalid map snapshot")
    for field in ("objects", "rows"):
        require(isinstance(ledger.get(field), list) and ledger[field], f"missing or invalid map {field}")
    ids = set()
    paths = set()
    for obj in ledger["objects"]:
        require(isinstance(obj, dict) and "tu" in obj and type(obj.get("seedable", True)) is bool,
                "malformed map object")
        oid = obj.get("object_id")
        require(isinstance(oid, str) and oid.strip() and oid.strip() == oid and oid.isprintable(),
                f"invalid map object_id {oid!r}")
        require(oid not in ids, f"ambiguous object_id {oid!r}")
        ids.add(oid)
        tu = obj["tu"]
        if tu is None and obj.get("seedable") is False:
            continue  # Unseeded library objects have no source path.
        check_tu(tu)
        require(tu.lower() not in paths, f"ambiguous map TU {tu!r}")
        paths.add(tu.lower())

    # map_index keys rows by integer RVA. Check before a duplicate can shadow a row.
    seen = set()
    for row in ledger["rows"]:
        address = row_address(row)
        require(address not in seen, f"duplicate map RVA {address:#x}")
        seen.add(address)
    return map_index(ledger)


def inventory(git, tree):
    sources, sides = set(), {}
    for path, entry in git.tree(tree, "src", "expected"):
        if path.startswith("src/") and path.lower().endswith((".c", ".cpp")):
            check_tu(path)
            require(path not in sources, f"duplicate source {path}")
            sources.add(path)
        elif path.startswith("expected/") and path.lower().endswith((".c.json", ".cpp.json")):
            tu = "src/" + path[len("expected/"):-len(".json")]
            check_tu(tu)
            require(path.endswith(".json") and tu not in sides, f"invalid or duplicate sidecar {path}")
            sides[tu] = entry.oid
        else:
            continue  # Includes and *.neighbours.json are outside judge_tu's row check.
        require(entry.regular, f"not a regular Git file: {path}")
    require(sources, "empty source inventory")
    missing, extra = sorted(sources - sides.keys()), sorted(sides.keys() - sources)
    require(not missing and not extra, f"missing sidecars for {missing}, missing sources for {extra}")
    return sides


def replacement(data, side, rows):
    # Require the precise original serialization to round-trip first. Keep the
    # sidecar's key order even when the map orders its row fields differently.
    eol = b"\r\n" if b"\r\n" in data else b"\n"
    suffix = eol if data.endswith(eol) else b""

    def encode(value, indent, ascii_only):
        text = json.dumps(value, indent=indent, ensure_ascii=ascii_only, allow_nan=False)
        return text.encode("utf-8").replace(b"\n", eol) + suffix

    for indent in (2, 4, None):
        for ascii_only in (True, False):
            if encode(side, indent, ascii_only) == data:
                return encode(dict(side, rows=rows), indent, ascii_only)
    raise ValueError("cannot round-trip sidecar formatting losslessly")


def check_side(data, snapshot, oid, wanted):
    side = document(data)
    require(side.keys() == {"snapshot", "object", "rows"} and side["snapshot"] == snapshot
            and side["object"] == oid and isinstance(side["rows"], list),
            f"invalid sidecar metadata or foreign object (expected {oid!r})")
    current = {}
    for row in side["rows"]:
        address = row_address(row)
        require(row["object"] == oid, f"foreign row at {address:#x}")
        require(address not in current, f"duplicate sidecar RVA {address:#x}")
        current[address] = row
    addresses = [int(row["rva"], 16) for row in wanted]
    if current.keys() != set(addresses):
        missing = [hex(rva) for rva in sorted(set(addresses) - current.keys())]
        extra = [hex(rva) for rva in sorted(current.keys() - set(addresses))]
        raise ValueError(f"missing or extra emitted rows (missing {missing}, extra {extra})")
    result, changes = [], []
    for address, canonical in zip(addresses, wanted):
        old = current[address]
        require(old.keys() == canonical.keys(), f"row shape changed at {address:#x}")
        changed = [key for key in old if old[key] != canonical[key]
                   or type(old[key]) is not type(canonical[key])]
        # Leave structural changes, provenance changes outside symbol evidence,
        # and sidecar-only data for maintainer review.
        require(set(changed) <= SYMBOL_FIELDS and all(
                isinstance(old[key], str) and isinstance(canonical[key], str)
                for key in changed if key != "accepted_names"),
                f"unsafe row changes at {address:#x}: {changed}")
        if changed:
            changes.append(f"{address:#x} ({', '.join(changed)})")
        result.append(old | {key: canonical[key] for key in changed})
    if list(current) != addresses:
        changes.append("row order")
    if not changes:
        return None, []
    updated = replacement(data, side, result)
    require(document(updated)["rows"] == wanted, "regenerated rows differ from judge input")
    return updated, changes


def unified_patch(path, before, after):
    name = path.encode("ascii")
    output = [b"diff --git a/" + name + b" b/" + name + b"\n"]
    for line in difflib.diff_bytes(difflib.unified_diff, io.BytesIO(before).readlines(),
                                   io.BytesIO(after).readlines(), b"a/" + name, b"b/" + name):
        output.append(line)
        if not line.endswith(b"\n"):
            output.append(b"\n\\ No newline at end of file\n")
    return b"".join(output)


def read(git, oid, limit):
    _, data = git.read_blob(oid, limit)
    require(data is not None, f"oversized Git blob {oid}")
    return data


def audit(git, tree, roles):
    sides = inventory(git, tree)
    ledger = document(read(git, git.ledger_oid(tree), 256 << 20))
    index = ledger_index(ledger)
    absent = [obj["tu"] for obj in ledger["objects"]
              if obj.get("seedable", True) and obj["tu"] not in sides]
    require(not absent, f"mapped TUs missing sources and sidecars: {absent}")
    patches, errors = [], []
    count = 0
    for tu in sorted(sides):
        path = "expected/" + tu[4:] + ".json"
        try:
            objects = index["objects"].get(tu, [])
            require(len(objects) == 1, f"{tu} must map to exactly one object")
            oid = objects[0]["object_id"]
            rows = index["by_object"].get(oid)
            require(rows, f"missing map rows for {oid!r}")
            wanted = [row for row in rows if row["role"] in roles]
            count += len(wanted)
            data = read(git, sides[tu], 32 << 20)
            updated, changes = check_side(data, ledger["snapshot"], oid, wanted)
            if updated is not None:
                print(f"{path}: {', '.join(changes)}", file=sys.stderr)
                patches.append(unified_patch(path, data, updated))
        except ValueError as error:
            errors.append(f"{path}: {error}")
    print(f"{tree}: {len(sides)} sidecars, {count} emitted rows, "
          f"{len(patches)} repairable differences, {len(errors)} refusals", file=sys.stderr)
    if errors:
        raise ValueError("\n".join(errors))
    return b"".join(patches)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--rev", default="HEAD", help="Git revision or tree to inspect")
    parser.add_argument("--patch", action="store_true", help="emit a git apply patch to stdout")
    args = parser.parse_args(argv)
    try:
        with Git(args.repo) as git:
            patch = audit(git, git.tree_oid(args.rev), emitted_roles())
        if args.patch:
            sys.stdout.buffer.write(patch)
            return 0
        return int(bool(patch))
    except (ObjectError, ValueError, TypeError, KeyError, OSError, SyntaxError, RecursionError) as error:
        print(f"expected_rows: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
