"""Write the progress card (README.md, progress.svg, history.svg, history.json, card.json).

    python3 -B ci/progress/card.py --checkout . --state-dir STATE --nightly NIGHTLY.json|'' \
        --previous-history HISTORY.json|'' --out OUT

Inputs, and nothing else: the `state` branch (verdicts per function for one main commit),
the ledger and source tree of that same main commit (`config/map.json`, `src/`, `include/`),
the nightly result (`nightly` branch, `latest.json`; optional), and the previous history.
The figures are computed by `card_measure` (using the same formulas as the
pull-request report); this file arranges them for readers. Every formula is in
`ci/progress/README.md`. Same inputs give the same bytes: the date shown is the main commit's.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
CI = HERE.parent
for extra in (CI / "managed-state", CI / "managed-check", CI / "managed-nt2", CI / "state"):
    sys.path.insert(1, str(extra))

from collections import Counter, defaultdict
import hashlib
from pathlib import PurePosixPath
import re

sys.path.insert(1, str(HERE))
from harvesters import debt_inventory, pe_exports, SourceModel  # noqa: E402  (sealed: ../../tools/gates/)

from finished_index import Owners, RealHeaders  # noqa: E402
from gitrepo import Git  # noqa: E402
from header_definitions import global_class_defs  # noqa: E402
from layout import Refused, canonical, join  # noqa: E402  (ci/state)
from progress_delta import drafts_in_use, states  # noqa: E402
from state_snapshot import OID, SHA, authoritative_units  # noqa: E402
import design  # noqa: E402  (ci/progress/design.py: the front-page picture)

RUNTIME_FIELDS = ("starts", "menu", "skirmish", "simulation_equal", "save_load")


def subsystem(tu):
    parts = PurePosixPath(tu).parts if tu else ()
    if len(parts) > 5 and parts[:2] == ("src", "Code"):
        if parts[2] in {"GameEngine", "GameEngineDevice"} and parts[3] == "Source":
            return parts[2] + " / " + parts[4]
        return parts[2]
    return parts[1] if len(parts) > 2 else "Unplaced"


def _acceptable_pair(value):
    return (isinstance(value, list) and len(value) == 2 and all(type(n) is int for n in value)
            and 0 <= value[0] <= value[1] and value[1] > 0)


def card_measure(git, pin, state, definitions, runtime=None):
    if not OID.fullmatch(pin) or state["sha"] != pin or not SHA.fullmatch(state["checker"]):
        raise ValueError("Measure the progress card from one exact protected main snapshot.")
    if sorted(state["tus"]) != authoritative_units(git.path, pin):
        raise ValueError("The progress state is incomplete. Keep the last dated card.")
    owners = Owners(git, pin)
    headers = RealHeaders(git, pin, definitions)
    matched, proven = states(state["tus"], owners.path)
    by_component = defaultdict(lambda: [0, 0])
    counts = {"matched_bytes": [0, 0], "proven_bytes": [0, 0], "finished_rows": [0, 0]}
    for rva, (source, name, size) in owners.functions.items():
        if type(size) is not int or size < 0:
            raise ValueError("An owned function is missing its exact reference size.")
        counts["matched_bytes"][1] += size
        counts["proven_bytes"][1] += size
        counts["finished_rows"][1] += 1
        group = by_component[subsystem(source)]
        group[1] += size
        if rva in matched:
            counts["matched_bytes"][0] += size
            group[0] += size
        if rva in proven:
            counts["proven_bytes"][0] += size
            if headers.ready(source, name):
                counts["finished_rows"][0] += 1
    runtime = runtime if isinstance(runtime, dict) and runtime.get("sha") == pin else {}
    pair = runtime.get("provided_required_symbols")
    flags = {field: runtime.get(field) if type(runtime.get(field)) is bool else None for field in RUNTIME_FIELDS}
    frames = runtime.get("equal_frames")
    frames = frames if type(frames) is int and frames > 0 and flags["simulation_equal"] is True else None
    return {"sha": pin, "checker": state["checker"], **counts,
            "link_symbols": pair if _acceptable_pair(pair) else None,
            "runtime": flags, "equal_frames": frames, "components": dict(by_component),
            "drafts_in_use": drafts_in_use(git, pin)}

# ---------------------------------------------------------------------------------------------------------------
# Clean scoreboard (CPB): disjoint placement x proof cells of clean, allowlisted, byte-matched owned rows.
#
# A row is clean when its name evidence belongs to an allowlisted family and its decorated name has no placeholder
# shape (PLACEHOLDER_NAME). The four cells split the clean MATCH rows by proof (proven or not) and placement
# (inside src/unk/ or not); they are disjoint and sum to the numerator. The denominator is every owned byte.

CPB_POLICY_VERSION = 1
CPB_CELLS = ("proven_outside_unk", "proven_inside_unk", "unproven_outside_unk", "unproven_inside_unk")
ALLOWED_EXACT = ("N:ledger",)
ALLOWED_PREFIXES = ("X:retail PE exports", "X:proven", "S:strong", "L:vendored=")
# Every other family seen in the ledger, named so that a new spelling fails the tests instead of defaulting in.
EXCLUDED_PREFIXES = ("X:retail body:", "X:retail vtable", "X:retail fld", "X:retail mov", "X:map request",
                     "X:request", "X:loss", "X:review", "X:fix", "X:placeholder", "X:sole", "X:slot",
                     "X:lead2-override", "X:State::", "S:token", "S:provisional", "H:harvest", "P:provisional",
                     "?:placeholder", "D:")
PLACEHOLDER_NAME = re.compile(
    r"(?i)rva_?(?![0-9a-f]{9,}(?![0-9a-z]))[0-9a-f]{4,8}|bfme|"
    r"vfunc_0x(?![0-9a-f]{9,}(?![0-9a-z]))[0-9a-f]+|(?<![a-z])v?slot_?\d+|"
    r"gen_(?:t_|uw_|dtor_)?(?![0-9a-f]{9,}(?![0-9a-z]))[0-9a-f]{6,8}|"
    r"_0x(?![0-9a-f]{9,}(?![0-9a-z]))[0-9a-f]{2,8}|"
    r"(?<![0-9a-z])(?=[0-9a-f]*\d)[0-9a-f]{8}(?![0-9a-z])|"
    r"_(?=[0-9a-f]*\d)[0-9a-f]{5,8}(?![0-9a-z_])|(?<![a-z0-9])uw_|\$L\d+"
)
FORCERS_SCHEMA = "bfme2-emission-forcers/1"
FORCER_POLICY_VERSIONS = (1,)
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")


def name_family(evidence):
    """('allowed' | 'excluded' | 'unknown', family) for one name_evidence value."""
    if evidence in ALLOWED_EXACT:
        return "allowed", evidence
    for prefix in ALLOWED_PREFIXES:
        if evidence.startswith(prefix):
            return "allowed", prefix
    for prefix in EXCLUDED_PREFIXES:
        if evidence.startswith(prefix):
            return "excluded", prefix
    return "unknown", evidence


def clean_name(name):
    return not PLACEHOLDER_NAME.search(name or "")


def canonical_digest(value):
    """The nightly's digest of a JSON value (ci/nightly/link_census.py: canonical)."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def ledger_rows(git, pin):
    """{rva: row} of the owned rows of config/map.json at PIN, each with its owning source file as `tu`."""
    document = json.loads(git.run("cat-file", "blob", pin + ":config/map.json").stdout)
    objects = {o["object_id"]: o.get("tu") for o in document["objects"]}
    rows = {}
    for row in document["rows"]:
        address = row.get("rva")
        if row.get("role") != "owned" or not isinstance(address, str) or not re.fullmatch(r"0x[0-9a-fA-F]{1,8}", address):
            continue
        rows[int(address, 16)] = {"tu": objects.get(row.get("object")), "name": row.get("name") or "",
                                  "accepted": list(row.get("accepted_names") or []), "size": row.get("size") or 0,
                                  "evidence": row.get("name_evidence") or ""}
    return rows


def tenths(value):
    return int(round(float(value) * 10)) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def cpb_measure(rows, tus):
    """The clean scoreboard of one state: cells, numerator, denominator, ceilings and the per-cell row sets."""
    cells = {key: [0, 0] for key in CPB_CELLS}
    members = {key: [] for key in CPB_CELLS}
    families, unknown = Counter(), Counter()
    family_bytes = Counter()
    allowed, ceiling, measurable = [0, 0], [0, 0], [0, 0]
    partial = {}
    denominator = 0
    for rva, row in rows.items():
        size = row["size"]
        denominator += size
        verdict = (tus.get(row["tu"], {}).get("rows", {}).get(f"0x{rva:08X}") if row["tu"] else None)
        if verdict and verdict[0] == "PARTIAL" and tenths(verdict[1] if len(verdict) > 1 else None) is not None:
            partial[f"0x{rva:08X}"] = tenths(verdict[1])
        kind, family = name_family(row["evidence"])
        families[(kind, family)] += 1
        family_bytes[(kind, family)] += size
        if kind == "unknown":
            unknown[family] += 1
        if kind != "allowed":
            continue
        allowed[0] += 1
        allowed[1] += size
        if not clean_name(row["name"]):
            continue
        ceiling[0] += 1
        ceiling[1] += size
        if row["tu"] in tus:
            measurable[0] += 1
            measurable[1] += size
        if not verdict or verdict[0] != "MATCH":
            continue
        proven = f"0x{rva:08X}" in tus[row["tu"]].get("proven", ())
        inside = row["tu"].startswith("src/unk/")
        key = CPB_CELLS[(0 if proven else 2) + (1 if inside else 0)]
        cells[key][0] += 1
        cells[key][1] += size
        members[key].append(rva)
    numerator = [sum(cells[k][0] for k in CPB_CELLS), sum(cells[k][1] for k in CPB_CELLS)]
    return {
        "cpb_policy_version": CPB_POLICY_VERSION,
        "cells": cells,
        "clean_proven": [cells[CPB_CELLS[0]][0] + cells[CPB_CELLS[1]][0], cells[CPB_CELLS[0]][1] + cells[CPB_CELLS[1]][1]],
        "clean_unproven": [cells[CPB_CELLS[2]][0] + cells[CPB_CELLS[3]][0], cells[CPB_CELLS[2]][1] + cells[CPB_CELLS[3]][1]],
        "numerator": numerator,
        "denominator": denominator,
        "allowlisted_raw": allowed,
        "ceiling": ceiling,
        "coverage": {"measured_files": len(tus), "ceiling_measurable": measurable},
        "families": sorted([kind, family, families[(kind, family)], family_bytes[(kind, family)]]
                           for kind, family in families),
        "unknown_families": sorted(unknown),
    }, {k: sorted(v) for k, v in members.items()}, partial


def pe_cohort(rows, image, tus):
    """True owned retail PE-export rows: by export RVA and by literal export name (and how many are MATCH)."""
    if image is None:
        return None
    exports = pe_exports.exports(image)
    by_rva = {e.rva for e in exports}
    names = {e.name for e in exports}
    out = {"exports": len(exports), "distinct_rvas": len(by_rva)}
    for label, test in (("by_rva", lambda rva, row: rva in by_rva),
                        ("by_name", lambda rva, row: row["name"] in names)):
        pair, matched = [0, 0], [0, 0]
        for rva, row in rows.items():
            if test(rva, row):
                pair[0] += 1
                pair[1] += row["size"]
                verdict = tus.get(row["tu"], {}).get("rows", {}).get(f"0x{rva:08X}") if row["tu"] else None
                if verdict and verdict[0] == "MATCH":
                    matched[0] += 1
                    matched[1] += row["size"]
        out[label] = pair
        out[label + "_match"] = matched
    return out


def member_cohorts(model, table):
    """`table-named / all members` and the three absolute cohorts over non-Draft, non-vendored class members."""
    total = offset = named = 0
    for members in model.members.values():
        for m in members:
            total += 1
            if debt_inventory.is_offset_shaped(m.name):
                offset += 1
            elif (m.owner, m.name) in table or (m.owner.rsplit("::", 1)[-1], m.name) in table:
                named += 1
    return {"all_members": total, "table_named": named, "offset_shaped": offset,
            "descriptive_unverified": total - offset - named,
            "table_named_ratio": round(named / total, 6) if total else None}


def member_table(git, pin):
    """{(class, name)} of config/member_names.tsv at PIN (empty when the table is not on main yet), and its state."""
    found = git.run("cat-file", "blob", pin + ":config/member_names.tsv", check=False)
    if found.returncode:
        return set(), "absent"
    table = set()
    for line in found.stdout.decode("utf-8", "replace").splitlines():
        cells = line.split("\t")
        if line.startswith("#") or len(cells) < 2 or cells[0] == "declaring_qualified_class":
            continue
        table.add((cells[0], cells[1]))
    return table, "present"


def debt_view(files, drafts_boat):
    """Boat's Draft count beside every debt_inventory.py cohort of the same tree."""
    summary = debt_inventory.inventory(files).summary()
    kinds = summary.get("draft", {}).get("kinds", {})
    return {"drafts": {"boat_in_use": drafts_boat, "active_external_direct": kinds.get("active", 0),
                       "draft_only": kinds.get("draft_only", 0), "unused_deferred": kinds.get("unused", 0)},
            "cohorts": {cohort: {"rows": value.get("rows", 0), "files": value.get("files", 0),
                                 "class_a_eligible": value.get("class_a_eligible", 0)}
                        for cohort, value in sorted(summary.items()) if isinstance(value, dict) and "rows" in value}}


def forcer_adjustment(doc, pin, git, rows, tus, members, retail_roots, baseline_sha):
    """Apply emission-forcers.json as a live COFF-adjusted CPB only when it provably describes PIN's inputs.

    Returns {"status": "live" | "historical" | "unavailable", ...}. Live needs a bound inventory (complete retained
    reference-base projection) whose comparable_input_digest equals the digest of PIN's own trees, retail roots,
    baseline, projection, profile and policy; on another revision with identical trees every forcer target is
    re-projected onto PIN's ledger and state. Each qualifying clean row (target of a held forcer) is subtracted at
    most once, by its RVA, however many forcers name it. Nothing unknown ever becomes zero."""
    if not isinstance(doc, dict):
        return {"status": "unavailable", "reason": "no emission-forcers.json for this night"}
    rev = doc.get("revision")
    if (doc.get("schema") != FORCERS_SCHEMA or not isinstance(rev, str) or not HEX40.fullmatch(rev)
            or doc.get("census_policy_version") not in FORCER_POLICY_VERSIONS):
        return {"status": "unavailable", "reason": "emission-forcers.json of an unknown schema or policy"}
    label = {"revision": rev, "run_id": doc.get("run_id"), "run_attempt": doc.get("run_attempt"),
             "measured_roster_digest": doc.get("measured_roster_digest"),
             "object_set_sha256": doc.get("object_set_sha256"),
             "comparable_input_digest": doc.get("comparable_input_digest")}
    for key in ("measured_roster_digest", "object_set_sha256", "comparable_input_digest"):
        if not isinstance(doc.get(key), str) or not HEX64.fullmatch(doc[key]):
            return {"status": "unavailable", "reason": f"emission-forcers.json without {key}", **label}
    roster = doc.get("measured_roster")
    if not isinstance(roster, list) or canonical_digest(roster) != doc["measured_roster_digest"]:
        return {"status": "unavailable", "reason": "a measured roster that differs from its digest", **label}
    inputs = doc.get("comparable_inputs")
    if not isinstance(inputs, dict) or canonical_digest(inputs) != doc["comparable_input_digest"]:
        return {"status": "unavailable", "reason": "comparable inputs that differ from their digest", **label}
    historical = dict(label, status="historical")
    if doc.get("inventory") != "bound" or not (doc.get("projection") or {}).get("complete"):
        return dict(historical, reason="the retained reference-base projection is not complete and bound")
    if retail_roots is None:
        return {"status": "unavailable", "reason": "the retail image is not at hand to bind the retail roots", **label}
    expected = {"src_tree": tree_of(git, pin, "src"), "include_tree": tree_of(git, pin, "include"),
                "retail_data_roots_digest": canonical_digest(retail_roots),
                "retained_ref_projection_digest": inputs.get("retained_ref_projection_digest"),
                "baseline_sha256": baseline_sha, "compile_profile": inputs.get("compile_profile"),
                "census_policy_version": doc["census_policy_version"]}
    if expected["retained_ref_projection_digest"] is None or expected["compile_profile"] is None:
        return dict(historical, reason="the night measured no projection or compile profile")
    if canonical_digest(expected) != doc["comparable_input_digest"]:
        return dict(historical, reason="its comparable inputs are not this commit's")
    by_name = defaultdict(set)
    for rva, row in rows.items():
        for name in {row["name"], *row["accepted"]}:
            if name:
                by_name[name].add(rva)
    clean = {rva: key for key, rvas in members.items() for rva in rvas}
    held, unresolved = set(), 0
    for cand in doc.get("candidates") or []:
        if not isinstance(cand, dict):
            continue
        for target in cand.get("targets") or []:
            if not isinstance(target, dict):
                continue
            if cand.get("classification") != "LOAD_BEARING_HOLD" and target.get("reachable") is not False:
                continue
            owners = by_name.get(target.get("target"), set())
            if len(owners) != 1:
                unresolved += 1 if not owners else 0
                continue
            rva = next(iter(owners))
            tu = rows[rva]["tu"]
            if tu not in tus:
                return dict(historical, reason=f"a forcer target's file {tu} is not in this commit's state")
            if rva in clean:
                held.add(rva)
    subtract = {key: [0, 0] for key in CPB_CELLS}
    for rva in sorted(held):
        cell = subtract[clean[rva]]
        cell[0] += 1
        cell[1] += rows[rva]["size"]
    removed = [sum(v[0] for v in subtract.values()), sum(v[1] for v in subtract.values())]
    how = "same commit" if rev == pin else "identical trees, re-projected onto this commit's ledger and state"
    return dict(label, status="live", basis=how, subtracted=removed, subtracted_cells=subtract,
                unresolved_targets=unresolved)


def read_forcers(path):
    """emission-forcers.json as a dict; None when absent, {} when unreadable (shown as unavailable, never zero)."""
    if not path or not Path(path).is_file():
        return None
    try:
        doc = json.loads(Path(path).read_bytes())
    except ValueError:
        return {}
    return doc if isinstance(doc, dict) else {}


def tree_of(git, pin, path):
    found = git.run("rev-parse", "--verify", f"{pin}:{path}", check=False)
    value = found.stdout.decode().strip() if isinstance(found.stdout, bytes) else str(found.stdout).strip()
    return value if found.returncode == 0 and HEX40.fullmatch(value) else None


def drift(previous, partial, policy, checker, main):
    """The dual cumulative PARTIAL drift series against the previous tracking record.

    partial_fixed_baseline_loss: tenths lost against each row's tenths at the activation snapshot (a row first seen
    later enters at its first value). partial_rolling_best_loss: tenths lost against each row's best tenths since
    the last reset. Both reset only when the cpb_policy_version or the checker changes."""
    old = previous if isinstance(previous, dict) else None
    reason = None
    if old is None:
        reason = "no earlier tracking record (first card with this series, or a legacy history)"
    elif old.get("cpb_policy_version") != policy:
        reason = f"cpb_policy_version {old.get('cpb_policy_version')} -> {policy}"
    elif old.get("checker") != checker:
        reason = "checker changed"
    if reason:
        tracking = {"cpb_policy_version": policy, "checker": checker, "activated_main": main,
                    "baseline": dict(partial), "best": dict(partial)}
        return {"partial_fixed_baseline_loss": 0, "partial_rolling_best_loss": 0, "reset": reason,
                "left_partial": 0}, tracking
    baseline = dict(old.get("baseline") or {})
    best = dict(old.get("best") or {})
    fixed = rolling = 0
    for rva, value in partial.items():
        base = baseline.setdefault(rva, value)
        best[rva] = max(best.get(rva, value), value)
        fixed += max(0, base - value)
        rolling += max(0, best[rva] - value)
    tracking = {"cpb_policy_version": policy, "checker": checker, "activated_main": old.get("activated_main"),
                "baseline": baseline, "best": best}
    left = sorted(set(old.get("best") or {}) - set(partial))
    return {"partial_fixed_baseline_loss": fixed, "partial_rolling_best_loss": rolling, "reset": None,
            "left_partial": len(left)}, tracking


def transfers(before, after):
    """Row-intersection movement between two per-cell row sets of compatible cohorts."""
    where_before = {rva: key for key, rvas in before.items() for rva in rvas}
    where_after = {rva: key for key, rvas in after.items() for rva in rvas}
    out = {"entrants": 0, "exits": 0, "placement_transfers": 0, "proof_transfers": 0,
           "placement_and_proof_transfers": 0}
    for rva in set(where_before) | set(where_after):
        a, b = where_before.get(rva), where_after.get(rva)
        if a is None:
            out["entrants"] += 1
        elif b is None:
            out["exits"] += 1
        elif a != b:
            proof = a.startswith("proven") != b.startswith("proven")
            place = a.endswith("inside_unk") != b.endswith("inside_unk")
            out["placement_and_proof_transfers" if proof and place else
                "proof_transfers" if proof else "placement_transfers"] += 1
    return out


def scoreboard(git, pin, state, files, image, forcers, drafts_boat):
    """Everything the clean scoreboard shows for one state, plus its heavy tracking inputs."""
    rows = ledger_rows(git, pin)
    cpb, members, partial = cpb_measure(rows, state["tus"])
    cpb["checker"] = state["checker"]
    table, table_state = member_table(git, pin)
    cpb["members"] = dict(member_cohorts(SourceModel(files), table), table=table_state)
    cpb["pe_exports"] = pe_cohort(rows, image, state["tus"])
    cpb["debt"] = debt_view(files, drafts_boat)
    roots = pe_exports.data_roots(image) if image is not None else None
    cpb["forcers"] = forcer_adjustment(forcers, pin, git, rows, state["tus"], members, roots,
                                       pe_exports.RETAIL_SHA256 if image is not None else None)
    cpb["pr_holds_and_refusals"] = "unavailable"
    return cpb, members, partial


HISTORY_LIMIT = 2000
BARS = (
    ("matched", "Byte match",
     "How much of the original game's code, by size, our source code compiles back to byte for byte."),
    ("linking", "Linking",
     "How many of the names the game needs to be assembled into one program our source already provides."),
    ("proven", "Code proven",
     "How much of the code, by size, is byte-matched and also confirmed at every place it refers to other "
     "code or data, so the match cannot be a coincidence."),
    ("finished", "Finished functions",
     "Functions that are proven, sit in a properly named source file, and belong to a class declared in a "
     "final header. Counted in functions, not bytes: small functions are often finished first, so this "
     "figure can be ahead of the byte figures."),
)
LINK_MEANING = {
    "names": "How many of the names the game needs to be assembled into one program our source already provides.",
    "functions": "How many of the original program's functions our compiled source already supplies to a link "
                 "of the whole game.",
}
HEADLINE = ("matched", "linking")  # the two figures the repository's front page names
UNITS = {"matched": "bytes", "proven": "bytes", "linking": "names", "finished": "functions"}
LINK_UNITS = ("names", "functions")  # what the daily build's Linking pair counts (its linking_unit field)
# Readable names for the parts of the source tree (subsystem labels).
PART_NAMES = {
    "Libraries": "Game libraries", "Tools": "Tools", "fesl": "FESL (EA online library)",
    "gamespy-sdk": "GameSpy SDK (online library)", "lua-4.0.1": "Lua 4.0.1 (scripting library)",
    "lzhl-1.0": "LZHL 1.0 (compression library)", "nbench": "nbench (benchmark library)",
    "ppmalloc-1.26.11": "ppmalloc 1.26.11 (memory allocator)", "stlport-4.6": "STLport 4.6 (C++ library)",
    "zlib-1.1.4": "zlib 1.1.4 (compression library)",
    "unk": "Not yet placed in a named file", "Unplaced": "Not yet assigned to any file",
}
LAST = ("unk", "Unplaced")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December")
CHECKLIST = (
    ("starts", "Starts"),
    ("menu", "Reaches the main menu"),
    ("skirmish", "Plays a skirmish"),
    ("simulation_equal", "Equals the original game"),
    ("save_load", "Saves and loads"),
)


def pct(pair):
    return None if not pair or not pair[1] else 100.0 * pair[0] / pair[1]


def main_date(checkout, sha):
    raw = subprocess.check_output(["git", "-C", str(checkout), "show", "-s", "--format=%ct", sha], text=True)
    return datetime.fromtimestamp(int(raw), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def nightly_view(nightly):
    """The nightly result reduced to what the card shows; None when it has not run."""
    if not isinstance(nightly, dict) or not nightly.get("sha"):
        return None
    flags = {key: nightly.get(key) if type(nightly.get(key)) is bool else None for key, _ in CHECKLIST}
    frames = nightly.get("equal_frames")
    pair = nightly.get("provided_required_symbols")
    ok_pair = (isinstance(pair, list) and len(pair) == 2 and all(type(n) is int for n in pair)
               and 0 <= pair[0] <= pair[1] and pair[1] > 0)
    compile_ = nightly.get("compile") if isinstance(nightly.get("compile"), dict) else {}
    counts = {key: compile_.get(key) if type(compile_.get(key)) is int and compile_.get(key) >= 0 else None
              for key in ("compiled", "files", "fully_matching")}
    stages = nightly.get("stages") if isinstance(nightly.get("stages"), dict) else {}
    result = nightly.get("result") if nightly.get("result") in ("pass", "fail", "partial") else None
    # linking_measured (nightly r10): which build measured the pair. A run that measured none carries the
    # last good pair with that build's commit and date (this_run false); credit the pair to that build.
    measured = nightly.get("linking_measured") if isinstance(nightly.get("linking_measured"), dict) else {}
    source_sha, source_date = str(nightly["sha"])[:40], str(nightly.get("date", ""))[:25]
    carried = measured.get("this_run") is False
    if carried:
        sha = measured.get("sha")
        date = measured.get("date")
        if not (isinstance(sha, str) and len(sha) == 40 and all(c in "0123456789abcdef" for c in sha)
                and isinstance(date, str) and len(date) >= 10):
            ok_pair = False  # a carried pair without its own build identity is not shown
        else:
            source_sha, source_date = sha, date[:25]
    return {"sha": str(nightly["sha"])[:40], "date": str(nightly.get("date", ""))[:25], **flags,
            "equal_frames": frames if type(frames) is int and frames > 0 else None,
            "control_caught": nightly.get("control_caught") if type(nightly.get("control_caught")) is bool else None,
            "linking": pair if ok_pair else None, "result": result, **counts,
            "linking_sha": source_sha, "linking_source_date": source_date,
            "linking_carried": carried and ok_pair,
            "linking_unit": nightly.get("linking_unit") if nightly.get("linking_unit") in LINK_UNITS else "names",
            # "runs separately": the public build has no game run; the game runs elsewhere and is folded in.
            "game_live": stages.get("link_and_play") not in (None, "not live", "skipped", "runs separately"),
            "game_elsewhere": stages.get("link_and_play") == "runs separately",
            "files_substituted": nightly.get("files_substituted")
            if type(nightly.get("files_substituted")) is int and nightly["files_substituted"] >= 0 else None}


def nightly_sentence(night):
    """One plain sentence for the nightly result."""
    if night["compiled"] is not None and night["files"]:
        built = f"{night['compiled']:,} of {night['files']:,} source files compile"
        if night["fully_matching"] is not None:
            built += f", {night['fully_matching']:,} of them match the original completely"
    else:
        built = ""
    if night["result"] == "partial" and night["game_elsewhere"]:
        return "Compiles; the game is run separately" + (f" ({built})." if built else ".")
    if night["result"] == "partial" and not night["game_live"]:
        return "Compiles; the game run is not live yet" + (f" ({built})." if built else ".")
    if night["result"] == "pass":
        return "Builds and runs" + (f" ({built})." if built else ".")
    if night["result"] == "fail":
        return "The nightly build failed" + (f" ({built})." if built else ".")
    return "Partly checked" + (f" ({built})." if built else ".")


def game_sentence(game):
    """The game run's own line: where and when it ran, and what it showed."""
    where = (f"Game run on a private machine (the game's files cannot be published) on {human_date(game['date'])}, "
             f"with the objects built from commit {commit_link(game['sha'])}")
    if game["run_url"]:
        where += f" by [the public nightly run]({game['run_url']})"
    if game["shown"]:
        functions = f" ({game['functions']:,} functions)" if game["functions"] is not None else ""
        return where + f": {game['files']:,} rebuilt files{functions} play identically inside the original game."
    return where + f": the identical-files figure is not shown ({game['reason']})."


def human_date(stamp):
    """An ISO time stamp in UTC becomes day, month name, year and time of day; a plain date stays a date."""
    try:
        moment = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")
        return f"{moment.day} {MONTHS[moment.month - 1]} {moment.year}, {moment:%H:%M} UTC"
    except ValueError:
        try:
            moment = datetime.strptime(stamp, "%Y-%m-%d")
            return f"{moment.day} {MONTHS[moment.month - 1]} {moment.year}"
        except ValueError:
            return stamp or "date not given"


def part_name(name):
    if name in PART_NAMES:
        return PART_NAMES[name]
    for prefix, label in (("GameEngine / ", "Game engine: "), ("GameEngineDevice / ", "Platform layer: ")):
        if name.startswith(prefix):
            return label + name[len(prefix):]
    return name


def part_order(item):
    name, pair = item
    return (name in LAST, -pair[1], name)


GAME_MAX_AGE_DAYS = 7
GAME_CHECKS = ("starts", "menu", "skirmish", "simulation_equal", "save_load", "control_caught")


def game_view(game, checkout, main, measured_day):
    """The last game run folded in (game/latest.json on branch nightly), and whether the card may show
    its identical-files figure: only when the run equalled the original, its deliberately altered
    control run was caught, it ran on a commit of main, and it is at most GAME_MAX_AGE_DAYS old
    (counted from the card's own measured day, so the same inputs give the same card)."""
    if not isinstance(game, dict) or not isinstance(game.get("sha"), str) or not isinstance(game.get("date"), str):
        return None
    sha, day = game["sha"], game["date"][:10]
    if len(sha) != 40 or any(c not in "0123456789abcdef" for c in sha):
        return None
    try:
        age = (datetime.strptime(measured_day, "%Y-%m-%d") - datetime.strptime(day, "%Y-%m-%d")).days
    except ValueError:
        return None
    checks = {key: game.get(key) if type(game.get(key)) is bool else None for key in GAME_CHECKS}
    files = game.get("files_substituted") if type(game.get("files_substituted")) is int else None
    functions = game.get("functions") if type(game.get("functions")) is int else None
    frames = game.get("equal_frames") if type(game.get("equal_frames")) is int else None
    on_main = subprocess.run(["git", "-C", str(checkout), "merge-base", "--is-ancestor", sha, main],
                             capture_output=True).returncode == 0
    if checks["simulation_equal"] is not True:
        reason = "differs from the original" if checks["simulation_equal"] is False else "not run yet"
    elif checks["control_caught"] is not True:
        reason = "control run not caught"
    elif not on_main:
        reason = "commit not on main"
    elif age > GAME_MAX_AGE_DAYS:
        reason = f"last run {age} days ago"
    elif files is None:
        reason = "not run yet"
    else:
        reason = None
    # bfme2-nightly-game/1 names the public nightly run that built the objects: public_run_id (and run_url).
    run = game.get("public_run_id")
    url = game.get("run_url")
    if isinstance(run, (int, str)) and str(run).isdecimal():
        url = f"{REPO_URL}/actions/runs/{run}"
    elif not (isinstance(url, str) and url.startswith(REPO_URL + "/actions/runs/")
              and url[len(REPO_URL + "/actions/runs/"):].isdecimal()):
        url = None
    return {"sha": sha, "date": day, "files": files, "functions": functions, "equal_frames": frames,
            "run_url": url,
            "shown": reason is None, "reason": reason, **checks}


def measure(checkout, state, nightly, game=None, linking=None, image=None, forcers=None):
    git = Git(Path(checkout) / ".git")
    raw = card_measure(git, state["sha"], state, global_class_defs, None)
    files = debt_inventory.git_tree_files(checkout, state["sha"])
    cpb, cpb_rows, partial = scoreboard(git, state["sha"], state, files, image, forcers, raw["drafts_in_use"])
    night = nightly_view(nightly)
    # The Linking pair comes from the newest night that measured it: a failed night carries none, so
    # the last measured pair (history/ on branch nightly) stands, labelled with its own build.
    link = night if night and night["linking"] else None
    if link is None:
        older = nightly_view(linking)
        link = older if older and older["linking"] else None
    date = main_date(checkout, state["sha"])
    # The day a visitor reads: the later of the measured commit's date and the daily build's date.
    days = [date[:10]] + ([night["date"][:10]] if night and len(night["date"]) >= 10 else [])
    return {"main": state["sha"], "date": date, "measured": max(days),
            "matched": raw["matched_bytes"], "proven": raw["proven_bytes"], "finished": raw["finished_rows"],
            "linking": link["linking"] if link else None,
            "linking_main": link["linking_sha"] if link else None,
            "linking_date": link["linking_source_date"] if link else None,
            "linking_unit": link["linking_unit"] if link else "names",
            "subsystems": {k: list(v) for k, v in sorted(raw["components"].items())},
            "drafts_in_use": raw["drafts_in_use"], "nightly": night, "files_measured": len(state["tus"]),
            "game": game_view(game, checkout, state["sha"], max(days)),
            "checker": state["checker"], "cpb_policy_version": CPB_POLICY_VERSION, "cpb": cpb,
            "_cpb_rows": cpb_rows, "_partial": partial}


HEAVY = ("cpb_rows", "partial_tracking")  # kept only on the newest two mains of history.json
HISTORY_KEYS = ("main", "date", "matched", "proven", "linking", "linking_main", "finished")
CPB_HISTORY_KEYS = ("checker", "cpb_policy_version", "cpb_numerator", "cpb_denominator", "cpb_cells",
                    "cpb_coverage", "cpb_trend", "cpb_forcers", "partial_fixed_baseline_loss",
                    "partial_rolling_best_loss", "partial_reset")


def previous_record(previous, point):
    """The newest earlier history row of another main that carries the heavy tracking keys, else None."""
    rows = [row for row in previous if isinstance(row, dict) and row.get("main") != point["main"]
            and isinstance(row.get("date"), str) and row["date"] <= point["date"] and "partial_tracking" in row]
    return max(rows, key=lambda r: (r["date"], r["main"])) if rows else None


def carry(previous, point):
    """Add the drift series and the intersection trend to POINT; returns its heavy tracking keys."""
    cpb, rows, partial = point["cpb"], point.pop("_cpb_rows"), point.pop("_partial")
    before = previous_record(previous, point)
    series, tracking = drift(before.get("partial_tracking") if before else None, partial,
                             CPB_POLICY_VERSION, point["checker"], point["main"])
    cpb["drift"] = series
    compatible = (before is not None and before.get("cpb_policy_version") == CPB_POLICY_VERSION
                  and before.get("checker") == point["checker"] and isinstance(before.get("cpb_rows"), dict))
    if compatible:
        cpb["trend"] = dict(transfers(before["cpb_rows"], rows), since=before["main"])
    else:
        cpb["trend"] = {"status": "unavailable",
                        "reason": "no earlier compatible record (cpb_policy_version and checker must match)"}
    return {"cpb_rows": rows, "partial_tracking": tracking}


def history_with(previous, point, heavy=None):
    rows = {row["main"]: dict(row) for row in previous if isinstance(row, dict) and "main" in row}
    row = {key: point[key] for key in HISTORY_KEYS}
    cpb = point.get("cpb")
    if cpb:
        row.update({"checker": point["checker"], "cpb_policy_version": point["cpb_policy_version"],
                    "cpb_numerator": cpb["numerator"], "cpb_denominator": cpb["denominator"],
                    "cpb_cells": cpb["cells"], "cpb_coverage": dict(cpb["coverage"], ceiling=cpb["ceiling"]),
                    "cpb_trend": cpb.get("trend"),
                    "cpb_forcers": {k: v for k, v in cpb["forcers"].items()
                                    if k in ("status", "revision", "reason", "subtracted", "basis")},
                    "partial_fixed_baseline_loss": cpb["drift"]["partial_fixed_baseline_loss"],
                    "partial_rolling_best_loss": cpb["drift"]["partial_rolling_best_loss"],
                    "partial_reset": cpb["drift"]["reset"]})
    row.update(heavy or {})
    rows[point["main"]] = row
    ordered = sorted(rows.values(), key=lambda r: (r["date"], r["main"]))[-HISTORY_LIMIT:]
    for old in ordered[:-2]:
        for key in HEAVY:
            old.pop(key, None)
    return ordered


def drops(history, point):
    """Lines naming every headline count that is lower than at the previous main measured."""
    earlier = [row for row in history if row["main"] != point["main"] and row["date"] <= point["date"]]
    if not earlier:
        return []
    before = earlier[-1]
    lines = []
    for key, label, _ in BARS:
        old, new = before.get(key), point.get(key)
        if old and new and new[0] < old[0]:
            lines.append(f"{label}: expected at least {old[0]:,} (main {before['main'][:12]}, {before['date']}), "
                         f"found {new[0]:,} (main {point['main'][:12]}, {point['date']})")
    return lines


def figure(pair, unit):
    value = pct(pair)
    if value is None:
        return "not measured yet"
    return f"{value:.1f}% ({pair[0]:,} of {pair[1]:,} {unit})"


def text_bar(pair):
    value = pct(pair)
    if value is None:
        return "`░░░░░░░░░░░░░░░░░░░░`"
    fill = int(round(value / 5))
    return "`" + "█" * fill + "░" * (20 - fill) + "`"


REPO_URL = "https://github.com/Open-BFME/BFME2-Rebuild"


def commit_link(sha):
    return f"[`{sha[:12]}`]({REPO_URL}/commit/{sha})"


def markdown(point, history):
    lines = ["# Battle for Middle-earth II rebuild: progress", "",
             "How much of the original game (version 1.06) has been rebuilt as source code that compiles back "
             "to the same machine code. Measured automatically after every change; nobody edits this page.", "",
             f"Measured **{human_date(point['measured'])}**. The code figures describe commit "
             f"{commit_link(point['main'])} ({human_date(point['date'])}); the build checks run every day.", "",
             "![Progress](progress.svg)", "", "## The figures", "", "![The four figures](detail.svg)", ""]
    for key, label, meaning in BARS:
        unit = point["linking_unit"] if key == "linking" else UNITS[key]
        lines += [f"**{label}**: {text_bar(point[key])} {figure(point[key], unit)}  ",
                  LINK_MEANING[unit] if key == "linking" else meaning]
        if key == "linking" and point[key] is None:
            lines.append("Not measured yet: the daily build will report this figure.")
        elif key == "linking":
            lines.append(f"Measured by the daily build of commit {commit_link(point['linking_main'])} "
                         f"({human_date(point['linking_date'])}), which can be newer or older than the commit "
                         f"the other figures describe.")
        lines.append("")
    lines += ["## Does the rebuilt game run?", ""]
    night = point["nightly"]
    if night is None:
        lines += ["The nightly build has not run yet. Each line below will say passed or failed once it has.", ""]
        lines += [f"- {label}: not run yet" for _, label in CHECKLIST]
    else:
        lines += [f"Nightly build of commit {commit_link(night['sha'])} ({human_date(night['date'])}): "
                  + nightly_sentence(night), ""]
        game = point.get("game")
        if game:
            lines += [game_sentence(game), ""]
        source = game or night
        for key, label in CHECKLIST:
            if key == "simulation_equal" and source["equal_frames"]:
                label = f"Equals the original game for {source['equal_frames']:,} frames"
            result = source[key]
            lines.append(f"- {label}: " + ("passed" if result is True else "failed" if result is False else "not run yet"))
        if (game or night)["control_caught"] is False:
            lines.append("- Warning: a deliberately altered test run was not told apart from the original, "
                         "so tonight's comparison cannot be trusted.")
    lines += ["", "## By part of the game", "",
              "Byte match, by size, in each part of the source tree, largest part first.", "",
              "| Part | Byte match | Bar |", "| --- | ---: | --- |"]
    for name, pair in sorted(point["subsystems"].items(), key=part_order):
        lines.append(f"| {part_name(name)} | {figure(pair, 'bytes')} | {text_bar(pair)} |")
    lines += ["", f"Provisional class declarations still in use (files under `include/Draft/` that some source "
                  f"file includes): {point['drafts_in_use']:,}. Each should become a final header.", ""]
    lines += scoreboard_lines(point)
    lines += ["## Over time", "", "![Progress over time](history.svg)", "",
              "| Commit | Date | Byte match | Linking | Proven | Finished |",
              "| --- | --- | ---: | ---: | ---: | ---: |"]
    for row in reversed(history[-30:]):
        cells = [f"{pct(row.get(k)):.2f}%" if pct(row.get(k)) is not None else "—"
                 for k, _, _ in BARS]
        linking_main = row.get("linking_main")
        if cells[1] != "—" and linking_main and linking_main != row["main"]:
            cells[1] += f" (build `{linking_main[:7]}`)"
        lines.append(f"| {commit_link(row['main'])} | {human_date(row['date'])} | " + " | ".join(cells) + " |")
    lines += ["", f"How each figure is computed, with its exact formula: [ci/progress/README.md]({REPO_URL}/blob/main/ci/progress/README.md).", ""]
    return "\n".join(lines)


CELL_LABELS = (("proven_outside_unk", "Proven, in a named file"), ("proven_inside_unk", "Proven, in `src/unk/`"),
               ("unproven_outside_unk", "Not yet proven, in a named file"),
               ("unproven_inside_unk", "Not yet proven, in `src/unk/`"))


def bytes_figure(pair, denominator):
    return figure([pair[1], denominator], "bytes") + f", {pair[0]:,} functions"


def forcer_line(adjust, cpb):
    status = adjust.get("status")
    if status == "live":
        removed = adjust["subtracted"]
        net = [cpb["numerator"][1] - removed[1], cpb["denominator"]]
        return (f"Adjusted for emission forcers (live, nightly {adjust['revision'][:12]}, {adjust['basis']}): "
                f"{figure(net, 'bytes')}; {removed[0]:,} clean functions ({removed[1]:,} bytes) a held forcer "
                f"still keeps in the program are left out, each counted once.")
    if status == "historical":
        return (f"Adjusted for emission forcers: historical (nightly {adjust['revision'][:12]}): not applied to this "
                f"commit ({adjust.get('reason')}). Historical is the normal case; the figure above is unadjusted.")
    return f"Adjusted for emission forcers: unavailable ({adjust.get('reason')}). The figure above is unadjusted."


def scoreboard_lines(point):
    """The clean scoreboard section of the README."""
    cpb = point.get("cpb")
    if not cpb:
        return []
    total = cpb["denominator"]
    lines = ["## Clean scoreboard", "",
             "Byte-matched functions whose name comes from an allowlisted evidence family (`N:ledger`, "
             "`X:retail PE exports`, `X:proven`, `S:strong`, `L:vendored=`) and has no placeholder shape, split "
             "by proof and by placement. The four cells are disjoint and add up to the total. Descriptive "
             f"(`D:`) names are left out. Policy version {cpb['cpb_policy_version']}, checker "
             f"`{point['checker'][:12]}`.", "",
             f"**Clean matched**: {text_bar([cpb['numerator'][1], total])} {bytes_figure(cpb['numerator'], total)}", "",
             "| Cell | Clean matched |", "| --- | ---: |"]
    for key, label in CELL_LABELS:
        lines.append(f"| {label} | {bytes_figure(cpb['cells'][key], total)} |")
    lines += [f"| Subtotal proven | {bytes_figure(cpb['clean_proven'], total)} |",
              f"| Subtotal not yet proven | {bytes_figure(cpb['clean_unproven'], total)} |", "",
              forcer_line(cpb["forcers"], cpb), "",
              f"Ceiling of the allowlisted, placeholder-free functions: {bytes_figure(cpb['ceiling'], total)} "
              f"({bytes_figure(cpb['coverage']['ceiling_measurable'], total)} in the "
              f"{cpb['coverage']['measured_files']:,} files the state measures).", ""]
    trend = cpb.get("trend") or {}
    if trend.get("status") == "unavailable":
        lines.append(f"Since the previous commit: unavailable ({trend['reason']}).")
    elif trend:
        lines.append(f"Since commit `{trend['since'][:12]}`: {trend['entrants']:,} functions entered, "
                     f"{trend['exits']:,} left, {trend['proof_transfers']:,} changed proof, "
                     f"{trend['placement_transfers']:,} changed placement, "
                     f"{trend['placement_and_proof_transfers']:,} changed both.")
    drift_ = cpb["drift"]
    lines += ["", f"Partial-match drift, in tenths of a percent: {drift_['partial_fixed_baseline_loss']:,} lost "
                  f"against the activation snapshot, {drift_['partial_rolling_best_loss']:,} against each "
                  f"function's best since the last reset"
                  + (f" (reset: {drift_['reset']})." if drift_["reset"] else ".")
              + " Pull-request holds and refusals: unavailable (only landed commits are measured here).", ""]
    pe = cpb.get("pe_exports")
    if pe:
        lines.append(f"Functions the original program exports by name: {pe['by_rva'][0]:,} owned by address "
                     f"({pe['by_rva'][1]:,} bytes; {pe['by_rva_match'][0]:,} matched), {pe['by_name'][0]:,} by "
                     f"their exact name, of {pe['exports']:,} exports at {pe['distinct_rvas']:,} addresses.")
    else:
        lines.append("Functions the original program exports by name: unavailable (no retail image at hand).")
    m = cpb["members"]
    ratio = "—" if m["table_named_ratio"] is None else f"{100 * m['table_named_ratio']:.2f}%"
    lines += ["", f"Class data members: {m['table_named']:,} named from the reviewed table of {m['all_members']:,} "
                  f"({ratio}; table {m['table']}), {m['offset_shaped']:,} still named by their offset, "
                  f"{m['descriptive_unverified']:,} with a descriptive name not yet verified."]
    d = cpb["debt"]["drafts"]
    lines += ["", f"`include/Draft/` headers: {d['boat_in_use']:,} in use as the pull-request check counts them; "
                  f"{d['active_external_direct']:,} included directly from outside `include/Draft/`, "
                  f"{d['draft_only']:,} reached only through other Drafts, {d['unused_deferred']:,} unused "
                  f"(deferred retirements).", ""]
    return lines


STYLE = """<style>
.bg{fill:#fcfcfb}.t1{fill:#0b0b0b}.t2{fill:#52514e}.track{fill:#e4e3df}.fill{fill:#2a78d6}
.grid{stroke:#e4e3df;stroke-width:1}.s1{stroke:#2a78d6}.s2{stroke:#eb6834}.s3{stroke:#1baf7a}.s4{stroke:#eda100}
.d1{fill:#2a78d6}.d2{fill:#eb6834}.d3{fill:#1baf7a}.d4{fill:#eda100}
@media (prefers-color-scheme: dark){.bg{fill:#1a1a19}.t1{fill:#f0efec}.t2{fill:#c3c2b7}.track{fill:#383835}
.fill{fill:#3987e5}.grid{stroke:#383835}.s1{stroke:#3987e5}.s2{stroke:#d95926}.s3{stroke:#199e70}.s4{stroke:#c98500}
.d1{fill:#3987e5}.d2{fill:#d95926}.d3{fill:#199e70}.d4{fill:#c98500}}
text{font-family:-apple-system,'Segoe UI',Helvetica,Arial,sans-serif}
</style>"""


def esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def bars_svg(point):
    """Two large headline bars (byte match, linking), then two smaller ones. Opaque background, so the
    picture reads the same on light and dark pages; the colours follow the reader's colour scheme."""
    width, pad = 830, 24
    inner = width - 2 * pad
    big, small = 90, 58
    rows = [(key, label, key in HEADLINE) for key, label, _ in BARS]
    height = 68 + sum(big if headline else small for _, _, headline in rows) + 8
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
           f'role="img" aria-label="{esc(svg_summary(point))}">',
           STYLE, f'<rect class="bg" width="{width}" height="{height}" rx="8"/>',
           f'<text class="t1" x="{pad}" y="36" font-size="20" font-weight="600">Battle for Middle-earth II rebuild</text>',
           f'<text class="t2" x="{width - pad}" y="36" font-size="18" text-anchor="end">'
           f'Measured {esc(human_date(point["measured"]))}</text>']
    y = 68
    for key, label, headline in rows:
        value = pct(point[key])
        size, bar = (24, 20) if headline else (19, 12)
        out.append(f'<text class="t1" x="{pad}" y="{y + size}" font-size="{size}" font-weight="600">{esc(label)}</text>')
        if value is None:
            out.append(f'<text class="t2" x="{width - pad}" y="{y + size}" font-size="{size - 4}" text-anchor="end">not measured yet</text>')
        else:
            out.append(f'<text class="t1" x="{width - pad}" y="{y + size}" font-size="{size + (6 if headline else 0)}" '
                       f'font-weight="600" text-anchor="end">{value:.1f}%</text>')
        top = y + size + 10
        out.append(f'<rect class="track" x="{pad}" y="{top}" width="{inner}" height="{bar}" rx="{bar // 2}"/>')
        if value:
            w = max(float(bar), inner * value / 100)
            out.append(f'<rect class="fill" x="{pad}" y="{top}" width="{w:.1f}" height="{bar}" rx="{bar // 2}"/>')
        if headline and value is not None:
            source = (f" · daily build of {human_date(point['linking_date'])}"
                      if key == "linking" and point.get("linking_date") else "")
            out.append(f'<text class="t2" x="{pad}" y="{top + bar + 19}" font-size="15">'
                       f'{point[key][0]:,} of {point[key][1]:,} '
                       f'{point["linking_unit"] if key == "linking" else UNITS[key]}{esc(source)}</text>')
        y += big if headline else small
    out.append("</svg>")
    return "\n".join(out) + "\n"


def svg_summary(point):
    parts = [f"{label} {'not measured yet' if pct(point[key]) is None else f'{pct(point[key]):.1f}%'}"
             for key, label, _ in BARS]
    return f"Battle for Middle-earth II rebuild, measured {human_date(point['measured'])}: " + ", ".join(parts)


def history_svg(history):
    width, height, left, right, top, bottom = 830, 300, 52, 150, 24, 40
    plot_w, plot_h = width - left - right, height - top - bottom
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Progress over time, percent">',
           STYLE, f'<rect class="bg" width="{width}" height="{height}" rx="6"/>']
    for tick in (0, 25, 50, 75, 100):
        y = top + plot_h * (1 - tick / 100)
        out.append(f'<line class="grid" x1="{left}" x2="{left + plot_w}" y1="{y:.1f}" y2="{y:.1f}"/>')
        out.append(f'<text class="t2" x="{left - 6}" y="{y + 4:.1f}" font-size="13" text-anchor="end">{tick}%</text>')
    points = history[-365:]
    if len(points) < 2:
        out.append(f'<text class="t2" x="{left + plot_w / 2}" y="{top + plot_h / 2}" font-size="15" text-anchor="middle">The chart starts once two main commits are measured.</text>')
    else:
        stamps = [datetime.strptime(r["date"], "%Y-%m-%dT%H:%M:%SZ").timestamp() for r in points]
        lo, hi = stamps[0], max(stamps[-1], stamps[0] + 1)
        x = lambda s: left + plot_w * (s - lo) / (hi - lo)  # noqa: E731
        out.append(f'<text class="t2" x="{left}" y="{height - 12}" font-size="13">{esc(human_date(points[0]["date"][:10]))}</text>')
        out.append(f'<text class="t2" x="{left + plot_w}" y="{height - 12}" font-size="13" text-anchor="end">{esc(human_date(points[-1]["date"][:10]))}</text>')
        labels = []
        for n, (key, label, _) in enumerate(BARS, 1):
            series = [(x(s), pct(r.get(key))) for s, r in zip(stamps, points) if pct(r.get(key)) is not None]
            if not series:
                continue
            path = " ".join(f"{'M' if i == 0 else 'L'}{px:.1f},{top + plot_h * (1 - v / 100):.1f}" for i, (px, v) in enumerate(series))
            out.append(f'<path class="s{n}" d="{path}" fill="none" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>')
            labels.append([top + plot_h * (1 - series[-1][1] / 100), n, label])
        labels.sort()
        for i in range(1, len(labels)):  # keep end labels at least 14 px apart
            labels[i][0] = max(labels[i][0], labels[i - 1][0] + 18)
        for y, n, label in labels:
            out.append(f'<rect class="d{n}" x="{left + plot_w + 8}" y="{y - 4:.1f}" width="8" height="8" rx="2"/>')
            out.append(f'<text class="t1" x="{left + plot_w + 20}" y="{y + 5:.1f}" font-size="14">{esc(label)}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def build(checkout, state_read, nightly, previous_history, game=None, linking=None, image=None, forcers=None):
    state = join(state_read)
    point = measure(checkout, state, nightly, game, linking, image, forcers)
    heavy = carry(previous_history, point)
    history = history_with(previous_history, point, heavy)
    return {
        "card.json": canonical(point),
        "history.json": canonical(history),
        "README.md": markdown(point, history).encode(),
        "progress.svg": design.from_point(point).encode(),
        "detail.svg": bars_svg(point).encode(),
        "history.svg": history_svg(history).encode(),
    }, drops(history, point)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", default=".")
    parser.add_argument("--state-dir", required=True, help="a checkout or export of the state branch")
    parser.add_argument("--nightly", default="")
    parser.add_argument("--game", default="", help="game/latest.json from branch nightly, when present")
    parser.add_argument("--linking", default="", help="the newest nightly history record with a Linking pair")
    parser.add_argument("--previous-history", default="")
    parser.add_argument("--out", required=True)
    parser.add_argument("--drops", default="", help="file to write lines naming figures that went down")
    parser.add_argument("--forcers", default="", help="emission-forcers.json from branch nightly, when present")
    parser.add_argument("--baseline", default="", help="the pinned retail image (default CHECKOUT/baseline/game.dat)")
    args = parser.parse_args()
    root = Path(args.state_dir)
    try:
        nightly = json.loads(Path(args.nightly).read_bytes()) if args.nightly and Path(args.nightly).is_file() else None
        previous = json.loads(Path(args.previous_history).read_bytes()) \
            if args.previous_history and Path(args.previous_history).is_file() else []
        game = json.loads(Path(args.game).read_bytes()) if args.game and Path(args.game).is_file() else None
        linking = json.loads(Path(args.linking).read_bytes()) if args.linking and Path(args.linking).is_file() else None
        forcers = read_forcers(args.forcers)
        baseline = Path(args.baseline or Path(args.checkout) / "baseline/game.dat")
        image = pe_exports.Image.open(baseline) if baseline.is_file() else None
        files, down = build(args.checkout, lambda p: (root / p).read_bytes(), nightly, previous, game, linking,
                            image, forcers)
    except (Refused, ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"::error::progress card: expected a complete state and ledger for one main commit, found: {error}")
        return 1
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (out / name).write_bytes(data)
    point = json.loads(files["card.json"])
    print(f"Progress card for main {point['main']}: matched {figure(point['matched'], 'bytes')}, "
          f"proven {figure(point['proven'], 'bytes')}, finished {figure(point['finished'], 'functions')}, "
          f"linking {figure(point['linking'], 'names')}.")
    cpb = point["cpb"]
    print(f"Clean scoreboard: {figure([cpb['numerator'][1], cpb['denominator']], 'bytes')} "
          f"({cpb['numerator'][0]:,} rows); forcer adjustment {cpb['forcers']['status']}.")
    if args.drops:
        Path(args.drops).write_text("".join(line + "\n" for line in down))
    for line in down:
        print(f"::warning::went down: {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
