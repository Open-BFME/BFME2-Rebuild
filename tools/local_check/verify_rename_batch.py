#!/usr/bin/env python3
"""Check one Class L ledger batch (unit moves and symbol renames) before it lands: nothing but the declared mapping
may change, and no measured row of the donor, the destination or any affected peer may move.

    python3 -B tools/local_check/verify_rename_batch.py --repo . --before BASE --after HEAD \
        --mapping batch.json --before-state STATE_BEFORE --after-state STATE_AFTER [--json OUT]

The mapping (JSON) declares the batch: {"moves": [{"rva": "0x...", "from": "src/unk/X.cpp", "to": "src/.../Y.cpp"}],
"symbols": [{"rva": "0x...", "from": "?old@@...", "to": "?new@@..."}]}. A state is an export of the `state` branch
(files/<tu>.json with "functions": {rva: [status, score, proven]} and "verified") or one JSON file {tu: that record}
holding at least every affected file; the after state comes from judging HEAD (Boat or the local judge).

Compared, over the complete before/after union of donor files (with every row that stays behind), destination files
and the affected peers (fold groups, EH / thunk parents, name collisions and folded-identity providers of a moved
row), by stable (role, numeric RVA, logical id = decorated name after the declared renames):

  ledger     every row of config/map.json: no row missing, duplicated or added; a row's placement fields change only
             for a declared move (and to the declared file), its name fields only for a declared rename, nothing
             else ever (extent, section, role, parent, fold group)
  verdicts   every owned row of the affected files: the same (status, tenths, proof) before and after; a missing,
             duplicated, re-paired (in a file the mapping does not say) or changed tuple refuses the batch
  sidecars   expected/<tu>.json rows of the affected files: the same set before and after, none listed twice
  collisions the set of rows (role, RVA) sharing each colliding name, after the declared renames
  groups     fold groups and EH / thunk parent links
  paths      the pre-landing composition: only config/map.json, expected/** and the affected src/ files change

TU-level transitions (a file becoming VERIFIED or fully matching, or ceasing to be) are reported, never refused.
Exit 0 when the batch is clean, 1 when it is refused, 2 on unusable inputs.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import subprocess
import sys

PLACEMENT_FIELDS = frozenset({"object", "object_id", "object_evidence", "membership_hypothesis", "placement_grade",
                              "seed_tier", "confidence", "evidence", "depends_on", "weakest_link"})
NAME_FIELDS = frozenset({"name", "accepted_names", "name_evidence", "alias_evidence", "identity_corrections"})
ADDRESS = re.compile(r"0x[0-9A-Fa-f]{1,8}\Z")
PEER_ROLES = ("unwind", "ehhandler", "thunk", "icf_fold", "comdat", "initializer", "terminator", "jumptable")


class Unusable(ValueError):
    pass


def rva_of(text):
    if not isinstance(text, str) or not ADDRESS.match(text):
        raise Unusable(f"expected an RVA like 0x00401000, found {text!r}")
    return int(text, 16)


def load_mapping(doc):
    moves, symbols = {}, {}
    for item in doc.get("moves") or []:
        rva = rva_of(item.get("rva"))
        if rva in moves:
            raise Unusable(f"the mapping moves {rva:#010x} twice")
        moves[rva] = (item.get("from"), item.get("to"))
    for item in doc.get("symbols") or []:
        rva = rva_of(item.get("rva"))
        if rva in symbols:
            raise Unusable(f"the mapping renames {rva:#010x} twice")
        symbols[rva] = (item.get("from"), item.get("to"))
    return moves, symbols


def tu_index(ledger):
    return {o["object_id"]: o.get("tu") for o in ledger.get("objects", [])}


def row_key(row, rename=None):
    """(role, numeric rva, logical id); RENAME maps a before name to its declared after name."""
    name = row.get("name") or ""
    if rename:
        name = rename.get((int(row["rva"], 16), name), name)
    return (row.get("role") or "", int(row["rva"], 16), name)


def parents(row):
    out = set()
    for field in ("parent_rva", "parent"):
        value = row.get(field)
        if isinstance(value, str) and ADDRESS.match(value):
            out.add(int(value, 16))
    for value in str(row.get("parent_rvas") or "").replace(";", ",").split(","):
        if ADDRESS.match(value.strip()):
            out.add(int(value.strip(), 16))
    return out


def affected(before, after, moves, symbols):
    """{tu: why} of every donor, destination and peer file of the batch, on either side."""
    why = defaultdict(set)
    moved = set(moves) | set(symbols)
    for rva, (donor, destination) in moves.items():
        why[donor].add("donor")
        why[destination].add("destination")
    for ledger in (before, after):
        tus = tu_index(ledger)
        rows = ledger.get("rows", [])
        names = set()
        groups = set()
        for row in rows:
            if int(row["rva"], 16) in moved:
                names.update(filter(None, [row.get("name"), *(row.get("accepted_names") or [])]))
                if row.get("fold_group"):
                    groups.add(row["fold_group"])
                if row.get("role") == "owned" and tus.get(row.get("object")):
                    why[tus[row["object"]]].add("donor" if ledger is before else "destination")
        for row in rows:
            tu = tus.get(row.get("object"))
            if not tu:
                continue
            if row.get("fold_group") and row["fold_group"] in groups:
                why[tu].add("fold peer")
            if row.get("role") in PEER_ROLES and parents(row) & moved:
                why[tu].add("EH or provider peer")
            if int(row["rva"], 16) not in moved and names & set(filter(None, [row.get("name"),
                                                                                *(row.get("accepted_names") or [])])):
                why[tu].add("collision peer")
    why.pop(None, None)
    return {tu: sorted(v) for tu, v in sorted(why.items())}


def check_ledger(before, after, moves, symbols, refuse):
    rename = {(rva, old): new for rva, (old, new) in symbols.items()}
    b_tus, a_tus = tu_index(before), tu_index(after)
    before_rows = defaultdict(list)
    for row in before.get("rows", []):
        before_rows[row_key(row, rename)].append(row)
    for key, rows in before_rows.items():
        if len(rows) > 1:
            refuse(f"ledger: {key[0]} row {key[1]:#010x} {key[2]} appears {len(rows)} times before the batch")
    after_rows = defaultdict(list)
    for row in after.get("rows", []):
        after_rows[row_key(row)].append(row)
    for key, rows in after_rows.items():
        if len(rows) > 1:
            refuse(f"ledger: {key[0]} row {key[1]:#010x} {key[2]} appears {len(rows)} times after the batch")
    seen = set()
    for row in before.get("rows", []):
        key = row_key(row, rename)
        if key in seen:
            continue
        seen.add(key)
        rva = key[1]
        found = after_rows.get(key)
        if not found:
            refuse(f"ledger: {key[0]} row {rva:#010x} {key[2]} is missing after the batch")
            continue
        new = found[0]
        for field in sorted(set(row) | set(new)):
            if row.get(field) == new.get(field):
                continue
            if field in PLACEMENT_FIELDS and rva in moves and row.get("role") == "owned":
                continue
            if field in NAME_FIELDS and rva in symbols:
                continue
            refuse(f"ledger: {key[0]} row {rva:#010x} field {field} changed outside the declared mapping")
        old_tu, new_tu = b_tus.get(row.get("object")), a_tus.get(new.get("object"))
        if row.get("role") == "owned":
            if rva in moves:
                donor, destination = moves[rva]
                if old_tu != donor or new_tu != destination:
                    refuse(f"ledger: {rva:#010x} re-paired: declared {donor} -> {destination}, found {old_tu} -> {new_tu}")
            elif old_tu != new_tu:
                refuse(f"ledger: {rva:#010x} re-paired from {old_tu} to {new_tu} without a declared move")
        if rva in symbols and row.get("name") != symbols[rva][0]:
            refuse(f"ledger: {rva:#010x} declared rename from {symbols[rva][0]} but the row is named {row.get('name')}")
    for key in after_rows:
        if key not in seen:
            refuse(f"ledger: {key[0]} row {key[1]:#010x} {key[2]} was added by the batch")


def verdict_rows(state, tus):
    """{(role, rva, name-less id): (status, tenths, proof, tu)} for the owned verdicts of TUS; duplicates refused."""
    out, dupes = {}, []
    for tu in sorted(tus):
        record = state.get(tu)
        if record is None:
            continue
        for rva, value in (record.get("functions") or {}).items():
            number = rva_of(rva)
            item = (value[0], int(round(float(value[1]) * 10)) if len(value) > 1 else None,
                    bool(value[2]) if len(value) > 2 else None, tu)
            if number in out:
                dupes.append((number, out[number][3], tu))
            out[number] = item
    return out, dupes


def owned_owners(ledger, tus_by_obj, refuse, label):
    """{rva: tu} for owned ledger rows, refusing duplicate owned RVAs before building the map."""
    owners = {}
    for row in ledger.get("rows", []):
        if row.get("role") != "owned":
            continue
        rva = int(row["rva"], 16)
        tu = tus_by_obj.get(row.get("object"))
        if rva in owners:
            refuse(f"ledger: {label} defines owned row {rva:#010x} more than once")
        owners[rva] = tu
    return owners


def tu_objects(ledger):
    """{tu: frozenset(object_ids)} from a ledger's objects roster."""
    out = defaultdict(set)
    for obj in ledger.get("objects", []):
        if obj.get("tu") and obj.get("object_id"):
            out[obj["tu"]].add(obj["object_id"])
    return {tu: frozenset(ids) for tu, ids in out.items()}


def check_verdicts(before, after, b_state, a_state, moves, tus, refuse, report):
    b_tus, a_tus = tu_index(before), tu_index(after)
    b_owner = owned_owners(before, b_tus, refuse, "before")
    a_owner = owned_owners(after, a_tus, refuse, "after")
    b_expected = {rva: tu for rva, tu in b_owner.items() if tu in tus}
    a_expected = {rva: tu for rva, tu in a_owner.items() if tu in tus}
    for tu in sorted({tu for tu in b_expected.values() if tu not in b_state}):
        refuse(f"verdicts: the before state has no record for affected file {tu}")
    for tu in sorted({tu for tu in a_expected.values() if tu not in a_state}):
        refuse(f"verdicts: the after state has no record for affected file {tu}")
    old, b_dupes = verdict_rows(b_state, tus)
    new, a_dupes = verdict_rows(a_state, tus)
    for rva, first, second in b_dupes:
        refuse(f"verdicts: {rva:#010x} is judged in both {first} and {second} before the batch")
    for rva, first, second in a_dupes:
        refuse(f"verdicts: {rva:#010x} is judged in both {first} and {second} after the batch")
    for rva, expected_b_tu in sorted(b_expected.items()):
        if rva not in old:
            refuse(f"verdicts: {rva:#010x} owned by {expected_b_tu} is missing from the before state")
            continue
        status, tenth, proof, tu = old[rva]
        if tu != expected_b_tu:
            refuse(f"verdicts: {rva:#010x} before owner mismatch: ledger says {expected_b_tu}, state judged in {tu}")
            continue
        expected_tu = moves[rva][1] if rva in moves else expected_b_tu
        if rva not in new:
            refuse(f"verdicts: {rva:#010x} ({status} {tenth}) is missing after the batch")
            continue
        n_status, n_tenth, n_proof, n_tu = new[rva]
        if n_tu != expected_tu or a_owner.get(rva) != expected_tu:
            refuse(f"verdicts: {rva:#010x} re-paired: expected in {expected_tu}, found in {n_tu}")
        if (status, tenth, proof) != (n_status, n_tenth, n_proof):
            refuse(f"verdicts: {rva:#010x} in {expected_tu} changed from ({status}, {tenth}, {proof}) "
                   f"to ({n_status}, {n_tenth}, {n_proof})")
    for rva, (_, _, _, tu) in sorted(old.items()):
        if rva not in b_expected:
            refuse(f"verdicts: {rva:#010x} in {tu} is a surplus measurement before the batch")
    for rva, expected_a_tu in sorted(a_expected.items()):
        if rva not in new:
            if rva not in b_expected:
                refuse(f"verdicts: {rva:#010x} owned by {expected_a_tu} is missing from the after state")
        elif rva not in b_expected:
            refuse(f"verdicts: {rva:#010x} in {new[rva][3]} is judged after the batch but not before")
        elif new[rva][3] != expected_a_tu and rva not in old:
            refuse(f"verdicts: {rva:#010x} after owner mismatch: ledger says {expected_a_tu}, state judged in {new[rva][3]}")
    for rva, (_, _, _, tu) in sorted(new.items()):
        if rva not in a_expected:
            refuse(f"verdicts: {rva:#010x} in {tu} is a surplus measurement after the batch")
        elif a_expected[rva] != tu and rva not in b_expected:
            refuse(f"verdicts: {rva:#010x} after owner mismatch: ledger says {a_expected[rva]}, state judged in {tu}")
    for tu in sorted(tus):
        b, a = b_state.get(tu), a_state.get(tu)
        if not b or not a:
            continue
        b_full = all(v[0] == "MATCH" for v in (b.get("functions") or {}).values())
        a_full = all(v[0] == "MATCH" for v in (a.get("functions") or {}).values())
        if bool(b.get("verified")) != bool(a.get("verified")):
            report.append(f"{tu}: VERIFIED {bool(b.get('verified'))} -> {bool(a.get('verified'))}")
        if b_full != a_full:
            report.append(f"{tu}: fully matching {b_full} -> {a_full}")


def collision_sets(ledger, rename=None):
    """{name: frozenset((role, rva))} for every name two or more rows claim."""
    claims = defaultdict(set)
    for row in ledger.get("rows", []):
        rva = int(row["rva"], 16)
        for name in set(filter(None, [row.get("name"), *(row.get("accepted_names") or [])])):
            if rename:
                name = rename.get((rva, name), name)
            claims[name].add((row.get("role") or "", rva))
    return {name: frozenset(rows) for name, rows in claims.items() if len(rows) > 1}


def groups(ledger):
    folds, links = defaultdict(set), {}
    for row in ledger.get("rows", []):
        rva = int(row["rva"], 16)
        if row.get("fold_group"):
            folds[row["fold_group"]].add(rva)
        if row.get("role") in PEER_ROLES and parents(row):
            links[(row.get("role"), rva)] = frozenset(parents(row))
    return {k: frozenset(v) for k, v in folds.items()}, links


def sidecar_rows(sidecars, tus, expected_objects, refuse, label):
    """{(role, rva, name): tu} over validated per-file sidecar documents; refuses missing, malformed, wrong-object,
    stray, or duplicate rows."""
    allowed = set(tus)
    for tu in sorted(set(sidecars) - allowed):
        refuse(f"sidecars: {label} contains sidecar for unaffected file {tu}")
    required = {tu: objs for tu, objs in expected_objects.items() if tu in allowed and sidecar_path(tu)}
    for tu in sorted(set(required) - set(sidecars)):
        refuse(f"sidecars: {label} is missing sidecar for {tu}")
    by_key = {}
    counts = Counter()
    for tu in sorted(allowed & set(sidecars)):
        doc = sidecars[tu]
        if (not isinstance(doc, dict) or not isinstance(doc.get("rows"), list)
                or not isinstance(doc.get("snapshot"), str) or not doc["snapshot"]
                or not isinstance(doc.get("object"), str) or not doc["object"]):
            refuse(f"sidecars: {label} sidecar for {tu} is malformed (expected 'snapshot', 'object' and 'rows')")
            continue
        if tu in required and doc["object"] not in required[tu]:
            refuse(f"sidecars: {label} sidecar for {tu} declares object {doc['object']!r}, expected {sorted(required[tu])}")
        if doc.get("tu") is not None and doc.get("tu") != tu:
            refuse(f"sidecars: {label} sidecar for {tu} declares mismatched tu {doc.get('tu')}")
        for row in doc["rows"]:
            if not isinstance(row, dict) or not isinstance(row.get("rva"), str):
                refuse(f"sidecars: {label} sidecar for {tu} contains a malformed row")
                continue
            try:
                addr = rva_of(row["rva"])
            except ValueError:
                refuse(f"sidecars: {label} sidecar for {tu} contains invalid RVA {row.get('rva')!r}")
                continue
            key = (row.get("role") or "", addr, row.get("name") or "")
            counts[key] += 1
            by_key.setdefault(key, tu)
    for key, count in counts.items():
        if count > 1:
            refuse(f"sidecars: {label} lists {key[0]} {key[1]:#010x} {key[2]} {count} times")
    return by_key


def verify(before, after, b_state, a_state, mapping, b_sidecars=None, a_sidecars=None, changed=None):
    """(refusals, transitions, affected) for one batch. BEFORE/AFTER are config/map.json documents."""
    moves, symbols = load_mapping(mapping)
    refusals, transitions = [], []
    refuse = refusals.append
    tus = affected(before, after, moves, symbols)
    check_ledger(before, after, moves, symbols, refuse)
    check_verdicts(before, after, b_state, a_state, moves, set(tus), refuse, transitions)
    rename = {(rva, old): new for rva, (old, new) in symbols.items()}
    b_sets, a_sets = collision_sets(before, rename), collision_sets(after)
    for name in sorted(set(b_sets) | set(a_sets)):
        if b_sets.get(name) != a_sets.get(name):
            refuse(f"collisions: the rows sharing {name} changed from "
                   f"{sorted(f'{r} {a:#010x}' for r, a in b_sets.get(name, ()))} to "
                   f"{sorted(f'{r} {a:#010x}' for r, a in a_sets.get(name, ()))}")
    (b_folds, b_links), (a_folds, a_links) = groups(before), groups(after)
    if b_folds != a_folds:
        refuse("groups: the fold groups changed")
    if b_links != a_links:
        refuse("groups: an EH, thunk or provider parent link changed")
    if b_sidecars is not None and a_sidecars is not None:
        rename_key = {(r, old): new for r, (old, new) in symbols.items()}
        old_map = {(role, rva, rename_key.get((rva, name), name)): tu
                   for (role, rva, name), tu in sidecar_rows(b_sidecars, tus, tu_objects(before), refuse, "before").items()}
        new_map = sidecar_rows(a_sidecars, tus, tu_objects(after), refuse, "after")
        move_pairs = set(moves.values())
        for key in sorted(set(old_map) ^ set(new_map)):
            role, rva, name = key
            refuse(f"sidecars: {role} {rva:#010x} {name} is only on one side of the batch")
        for key in sorted(set(old_map) & set(new_map)):
            old_tu, new_tu = old_map[key], new_map[key]
            if old_tu != new_tu and (old_tu, new_tu) not in move_pairs:
                role, rva, name = key
                refuse(f"sidecars: {role} {rva:#010x} {name} moved from {old_tu} to {new_tu} without a declared donor->destination pair")
    if changed is not None:
        allowed = set(tus)
        allowed_sidecars = {sidecar_path(tu) for tu in allowed if sidecar_path(tu)}
        for path in sorted(changed):
            ok = (path == "config/map.json" or path in allowed or path in allowed_sidecars)
            if not ok:
                refuse(f"paths: the batch changes {path}, outside config/map.json, affected expected/ sidecars and the affected files")
    return refusals, transitions, tus


# ---------------------------------------------------------------------------------------------------------------
# Command line


def git_show(repo, revision, path):
    done = subprocess.run(["git", "-C", str(repo), "show", f"{revision}:{path}"], capture_output=True)
    return done.stdout if done.returncode == 0 else None


def read_state(path, tus):
    path = Path(path)
    if path.is_file():
        doc = json.loads(path.read_text(encoding="utf-8"))
        return {tu: doc[tu] for tu in tus if tu in doc}
    out = {}
    for tu in tus:
        record = path / "files" / (tu + ".json")
        if record.is_file():
            out[tu] = json.loads(record.read_text(encoding="utf-8"))
    return out


def sidecar_path(tu):
    return "expected/" + tu[len("src/"):] + ".json" if tu.startswith("src/") else None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=".")
    parser.add_argument("--before", required=True)
    parser.add_argument("--after", required=True)
    parser.add_argument("--mapping", required=True)
    parser.add_argument("--before-state", required=True)
    parser.add_argument("--after-state", required=True)
    parser.add_argument("--json", help="write the full result here")
    args = parser.parse_args(argv)
    try:
        before = json.loads(git_show(args.repo, args.before, "config/map.json") or b"null")
        after = json.loads(git_show(args.repo, args.after, "config/map.json") or b"null")
        if not isinstance(before, dict) or not isinstance(after, dict):
            raise Unusable("expected config/map.json at both revisions")
        mapping = json.loads(Path(args.mapping).read_text(encoding="utf-8"))
        moves, symbols = load_mapping(mapping)
        tus = affected(before, after, moves, symbols)
        sidecars = []
        for revision in (args.before, args.after):
            found = {}
            for tu in tus:
                where = sidecar_path(tu)
                data = git_show(args.repo, revision, where) if where else None
                if data is not None:
                    found[tu] = json.loads(data)
            sidecars.append(found)
        changed = subprocess.run(["git", "-C", args.repo, "diff", "--name-only", "-z", args.before, args.after],
                                 capture_output=True, check=True).stdout.decode().split("\0")
        refusals, transitions, tus = verify(before, after, read_state(args.before_state, tus),
                                            read_state(args.after_state, tus), mapping, sidecars[0], sidecars[1],
                                            [p for p in changed if p])
    except (Unusable, ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"verify_rename_batch: unusable inputs: {error}", file=sys.stderr)
        return 2
    result = {"ok": not refusals, "refusals": refusals, "transitions": transitions, "affected": tus}
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(tus)} affected files; {len(refusals)} refusals; {len(transitions)} file-level transitions.")
    for line in refusals:
        print(f"REFUSED {line}")
    for line in transitions:
        print(f"note {line}")
    return 0 if not refusals else 1


if __name__ == "__main__":
    sys.exit(main())
