"""Aggregate sharded Boat verdicts for a GitHub Merge Queue group and post one status.

Runs from a sparse checkout of ci/managed-check alone: imports stay within the standard library, common.py,
compact_extras.py, fork_admission.py, merge_queue_attest.py and github_status.py.
"""
import os
from pathlib import Path
import sys

from common import CONTEXT, HEX40, REPO_ID, check_rollout, drift_rollout, read
from compact_extras import (MAX_RECEIPT, check_group_receipt, evaluate_object_drift, load_witnesses,
                            resolve_compact_extras, resolved_refusals, run_binding)
from fork_admission import check_policy
from github_status import GitHub
from merge_queue_attest import boat_statuses, check_attestation_proof, live_facts, newest_boat_status

MAX_DESCRIPTION = 140
GROUP_POLICY = {"drift_policy": "merge-group", "cleanup_class": "merge-group"}
POLICY_UNIT_KEYS = ("identity_strict_tus", "trusted_attested_tus", "class_b_tus")
LIVE_LABELS = {"head": "head", "author_association": "role", "trusted_batch": "trusted-batch label",
               "boat_ok_label": "boat-ok label", "cleanup_class": "Cleanup: class"}


def check_manifest_policy(manifest):
    """The group drift policy, its three sorted unit sets and the bounded attestation proof of a passable plan."""
    if check_policy(manifest) != GROUP_POLICY:
        raise ValueError("The merge queue plan does not carry the merge-group drift policy.")
    for key in POLICY_UNIT_KEYS:
        units = manifest.get(key)
        if (not isinstance(units, list) or len(units) > 512 or not all(isinstance(path, str) for path in units)
                or units != sorted(set(units))):
            raise ValueError("The merge queue plan has malformed drift-policy translation units.")
    return check_attestation_proof(manifest.get("attestation_proof"))


def verify_live_manifest(api, manifest, rollout):
    """None while every attributed constituent is unchanged since the plan, else a bounded reason.

    Rechecks each constituent's live head, role, trusted-batch and boat-ok labels and `Cleanup:` class, and its newest
    protected BFME II / Boat status (a newer status of any state, or a new failure, supersedes the attested one). The
    rollout generation is this run's (checked against the manifest before any exit)."""
    if check_rollout(manifest) != rollout:
        return "the object-drift rollout changed after planning"
    for row in check_manifest_policy(manifest)["constituents"]:
        number = row["pr"]
        try:
            facts = live_facts(api.call(f"pulls/{number}"), number)
            if facts is None:
                return f"pull request #{number} is no longer a pull request into main"
            for key, label in LIVE_LABELS.items():
                if facts[key] != row[key]:
                    return f"pull request #{number} changed its {label} after planning"
            newest = newest_boat_status(boat_statuses(api.call, row["head"])) or {}
        except (ValueError, KeyError, TypeError, AttributeError):
            return f"pull request #{number} could not be re-read"
        if (newest.get("id"), newest.get("state")) != (row["status_id"], row["status_state"]):
            return f"pull request #{number} has a newer BFME II / Boat status than the one attested"
    return None


def _clip(text, limit=MAX_DESCRIPTION):
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    return text[:limit - 3].rstrip() + "..."


def _event_shas(env):
    event_path = env.get("GITHUB_EVENT_PATH")
    if not event_path or not Path(event_path).is_file():
        return None, None
    payload = read(event_path, 2 * 1024**2)
    group = payload.get("merge_group") or {}
    base = group.get("base_sha")
    head = group.get("head_sha")
    main_sha = env.get("BFME_MQ_MAIN_SHA", "")
    if HEX40.fullmatch(str(main_sha or "")):
        base = main_sha
    return (base if HEX40.fullmatch(str(base or "")) else None,
            head if HEX40.fullmatch(str(head or "")) else None)


def _artifact(root, kind, run, shard, name):
    """The one artifact of this exact run attempt (bfme-mq-<kind>-<run>-<attempt>-<shard>/<name>)."""
    candidate = Path(root) / f"bfme-mq-{kind}-{run['id']}-{run['attempt']}-{shard}" / name
    return candidate if candidate.is_file() and not candidate.is_symlink() else None


def _failure_detail(report):
    for key in ("messages", "diagnostics"):
        entries = report.get(key)
        if isinstance(entries, list) and entries:
            return str(entries[0])
    lost = report.get("lost")
    if isinstance(lost, list) and lost and isinstance(lost[0], dict):
        row = lost[0]
        return f"{row.get('path', 'unknown')} at {row.get('rva', '?')}: {row.get('old')} -> {row.get('new')}"
    rules = report.get("rules")
    if isinstance(rules, list) and rules:
        return "Refused by rules: " + ", ".join(str(r) for r in rules[:4])
    return f"Comparison verdict: {report.get('kind', 'unknown')}"


def _write_summary(env, lines):
    summary_path = env.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    with Path(summary_path).open("a", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines) + "\n")


def report_merge_group(plans_dir, verdicts_dir, receipts_dir=None, *, env=None, api=None):
    env = os.environ if env is None else env
    plans_dir, verdicts_dir = Path(plans_dir), Path(verdicts_dir)
    receipts_dir = verdicts_dir if receipts_dir is None else Path(receipts_dir)
    event_base, event_head = _event_shas(env)
    api = GitHub() if api is None else api

    manifest_path = plans_dir / "manifest.json"
    if not manifest_path.is_file():
        if not event_head:
            raise ValueError("Missing both manifest.json and merge_group head_sha.")
        desc = "Merge queue planner failed before producing a plan"
        api.status({"head": event_head}, "failure", _clip(desc), context=CONTEXT)
        _write_summary(env, ["### BFME II Merge Queue Boat", "", f"- **Result:** Failure — {desc}"])
        return 1

    manifest = read(manifest_path, 2 * 1024**2)
    base = manifest.get("base", "")
    head = manifest.get("head", "")
    tree = manifest.get("tree", "")
    status = manifest.get("status", "")
    if not HEX40.fullmatch(base) or not HEX40.fullmatch(head):
        raise ValueError("Malformed manifest base/head SHAs.")
    if (event_head and head != event_head) or (event_base and base != event_base):
        raise ValueError("Manifest SHAs do not match merge_group event.")

    def fail(desc):
        api.status({"head": head}, "failure", _clip(desc), context=CONTEXT)
        _write_summary(env, ["### BFME II Merge Queue Boat", "", f"- **Result:** Failure — {desc}"])
        return 1

    # Every artifact must come from this exact run attempt under the repository's current rollout.
    try:
        run = run_binding(env)
        rollout = check_rollout(manifest, drift_rollout(env))
        if manifest.get("run") != run:
            raise ValueError("The merge queue plan belongs to another run attempt.")
    except ValueError as error:
        return fail(f"Merge queue plan refused: {error}")

    def live_problem():
        try:
            return verify_live_manifest(api, manifest, rollout)
        except ValueError as error:
            return str(error)

    if status == "noop":
        # The constituents are rechecked live even when no translation unit (and so no shard) was measured.
        problem = live_problem()
        if problem:
            return fail(f"Merge group constituents changed: {problem}")
        desc = f"No translation units affected on main {base[:12]}"
        api.status({"head": head}, "success", _clip(desc), context=CONTEXT)
        _write_summary(env, [
            "### BFME II Merge Queue Boat",
            "",
            f"- **Base:** `{base[:12]}`",
            f"- **Head:** `{head[:12]}`",
            f"- **Result:** Pass — {desc}",
        ])
        return 0

    if status == "refused":
        reason = manifest.get("reason") or "Merge queue group refused"
        desc = _clip(f"Refused: {reason}")
        api.status({"head": head}, "failure", desc, context=CONTEXT)
        _write_summary(env, [
            "### BFME II Merge Queue Boat",
            "",
            f"- **Base:** `{base[:12]}`",
            f"- **Head:** `{head[:12]}`",
            f"- **Result:** Refused — {reason}",
        ])
        return 1

    if status != "planned":
        desc = _clip(f"Unexpected merge queue plan status: {status}")
        api.status({"head": head}, "failure", desc, context=CONTEXT)
        _write_summary(env, ["### BFME II Merge Queue Boat", "", f"- **Result:** Failure — {desc}"])
        return 1

    shards = manifest.get("shards")
    shard_plans = manifest.get("shard_plans")
    total_tus = manifest.get("total_tus", 0)
    if not isinstance(shards, list) or not shards or not isinstance(shard_plans, dict):
        desc = "Malformed planned manifest shards"
        api.status({"head": head}, "failure", desc, context=CONTEXT)
        _write_summary(env, ["### BFME II Merge Queue Boat", "", f"- **Result:** Failure — {desc}"])
        return 1
    try:
        witnesses = load_witnesses(plans_dir, manifest.get("select_any_witnesses"), base=base)
    except (OSError, ValueError, TypeError):
        return fail("The bound select-any witness artifact is missing or changed")
    try:
        check_manifest_policy(manifest)
    except ValueError as error:
        return fail(f"Merge queue plan refused: {error}")

    failures = []
    rows = {}
    reports, independent, owners, gains = {}, {}, {}, {}
    tables = {"base": {}, "head": {}}
    total_gained = 0
    total_judged = 0
    for shard in shards:
        expected_plan = shard_plans.get(str(shard))
        vpath = _artifact(verdicts_dir, "verdict", run, shard, "verdict.json")
        rpath = _artifact(receipts_dir, "receipt", run, shard, "receipt.json")
        if vpath is None or rpath is None:
            missing = "verdict" if vpath is None else "receipt"
            failures.append(f"Shard {shard}: missing {missing}")
            rows[shard] = f"| {shard} | Missing | {missing.capitalize()} artifact not found for this run attempt |"
            continue
        try:
            verdict = read(vpath, 256 * 1024)
            receipt = read(rpath, MAX_RECEIPT)
        except (OSError, ValueError):
            failures.append(f"Shard {shard}: unreadable verdict or receipt")
            rows[shard] = f"| {shard} | Error | Unreadable verdict or receipt JSON |"
            continue

        binding = {"repo": REPO_ID, "number": 1, "base": base, "head": head, "tree": tree, "plan": expected_plan}
        binding_ok = (
            isinstance(verdict, dict)
            and verdict.get("version") == 1
            and verdict.get("repo") == REPO_ID
            and verdict.get("base") == base
            and verdict.get("head") == head
            and verdict.get("tree") == tree
            and verdict.get("plan") == expected_plan
            and verdict.get("run") == run
            and {key: verdict.get(key) for key in rollout} == rollout
            and {key: verdict.get(key) for key in GROUP_POLICY} == GROUP_POLICY
        )
        if not binding_ok:
            failures.append(f"Shard {shard}: verdict binding mismatch")
            rows[shard] = f"| {shard} | Error | Binding, plan hash, run attempt or rollout mismatch |"
            continue
        try:
            check_group_receipt(receipt, run=run, binding=binding, rollout=rollout)
        except (ValueError, TypeError, KeyError, AttributeError):
            failures.append(f"Shard {shard}: receipt binding mismatch")
            rows[shard] = f"| {shard} | Error | Receipt binding, run attempt, rollout or facts mismatch |"
            continue
        overlap = set(receipt["tables"]["base"]) & set(owners)
        if overlap:
            failures.append(f"Shard {shard}: a translation unit is measured twice")
            rows[shard] = f"| {shard} | Error | Duplicate translation unit across shards |"
            continue
        for side in ("base", "head"):
            tables[side].update(receipt["tables"][side])
        owners.update(dict.fromkeys(receipt["tables"]["base"], shard))
        reports[shard] = verdict.get("report") if isinstance(verdict.get("report"), dict) else {}
        independent[shard] = set(receipt["independent_rules"])
        counts = verdict.get("counts") or {}
        judged, gained = reports[shard].get("judged", 0), counts.get("gained", 0)
        gains[shard] = gained
        total_judged += judged if isinstance(judged, int) else 0
        total_gained += gained if isinstance(gained, int) else 0

    per_unit, drift = {}, None
    if not failures:
        if len(owners) != total_tus:
            failures.append("The shard receipts do not cover the planned translation units")
        else:
            # One exact pass over each complete side, then the select-any dependent refusals are rebuilt, and object
            # drift resolves once over the complete group with its total gain (no shard decided it).
            try:
                resolved = {side: resolve_compact_extras(tables[side], witnesses) for side in ("base", "head")}
                _rules, per_unit = resolved_refusals(resolved["base"], resolved["head"])
                drift = evaluate_object_drift(
                    resolved["head"], total_gained=total_gained, **GROUP_POLICY,
                    identity_strict_tus=manifest["identity_strict_tus"],
                    trusted_attested_tus=manifest["trusted_attested_tus"], class_b_tus=manifest["class_b_tus"],
                    object_drift_mode=rollout["object_drift_mode"], base_tables=resolved["base"])
                for tu, kinds in drift["per_unit"].items():
                    per_unit[tu] = sorted(set(per_unit.get(tu, ())) | set(kinds))
            except (ValueError, TypeError, KeyError):
                failures.append("The complete select-any and object-drift resolution refused the shard receipts")
    for shard in shards:
        if shard in rows:
            continue
        refused = set(independent.get(shard, ()))
        for tu, kinds in per_unit.items():
            if owners.get(tu) == shard:
                refused.update(kinds)
        report = reports.get(shard, {})
        if refused:
            detail = (_failure_detail(report) if report.get("kind") == "regression" and independent.get(shard)
                      else "Refused by rules: " + ", ".join(sorted(refused)[:4]))
            failures.append(f"Shard {shard}: {detail}")
            rows[shard] = f"| {shard} | Fail | {detail} |"
        elif report.get("kind") not in {"ok", "regression"}:
            detail = _failure_detail(report)
            failures.append(f"Shard {shard}: {detail}")
            rows[shard] = f"| {shard} | Fail | {detail} |"
        else:
            rows[shard] = f"| {shard} | Pass | {report.get('judged', 0)} TUs judged (+{gains.get(shard, 0)} matched) |"

    if not failures:
        # The attested constituents are rechecked live before a success is published.
        problem = live_problem()
        if problem:
            failures.append(f"Merge group constituents changed: {problem}")

    drift_line = []
    if drift is not None and drift["violations"]:
        verb = "refused" if rollout["object_drift_mode"] == "enforce" else "would be refused (report mode)"
        drift_line = [f"- **Object drift:** {drift['violations']} translation unit(s) {verb}"]
    summary = [
        "### BFME II Merge Queue Boat",
        "",
        f"- **Base:** `{base[:12]}`",
        f"- **Head:** `{head[:12]}`",
        f"- **Shards:** {len(shards)} ({total_tus} TUs planned, {total_judged} judged, +{total_gained} matched)",
        *drift_line,
        "",
        "| Shard | Status | Details |",
        "| --- | --- | --- |",
        *(rows[shard] for shard in shards if shard in rows),
    ]
    _write_summary(env, summary)

    if not failures:
        desc = _clip(f"BFME II comparison passed: {total_tus} TUs across {len(shards)} shard(s) (main {base[:12]})")
        api.status({"head": head}, "success", desc, context=CONTEXT)
        return 0

    desc = _clip(f"{failures[0]} (main {base[:12]})")
    api.status({"head": head}, "failure", desc, context=CONTEXT)
    return 1


def main(plans_dir, verdicts_dir, receipts_dir=None):
    raise SystemExit(report_merge_group(plans_dir, verdicts_dir, receipts_dir))


if __name__ == "__main__":
    main(*sys.argv[1:4])
