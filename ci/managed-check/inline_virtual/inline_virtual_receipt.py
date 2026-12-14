"""Exact-parent inline-virtual ratchet and receipt for CI's admitted projection."""
from collections import Counter
from hashlib import sha256
import json
import os
import subprocess

from inline_virtual_shadow import HASH, PIN, fingerprint, mark_parent


def encoded(doc):
    return (json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")


def verified_report(report, pin):
    if not PIN.fullmatch(pin) or report["pin"] != pin:
        raise ValueError("inline-virtual receipt is for the wrong pin")
    required, taken = report["required_tus"], report["authenticated_tus"]
    if type(required) is not int or type(taken) is not int or not 0 <= taken <= required:
        raise ValueError("invalid inline-virtual authentication counts")
    if any(row["fingerprint"] != fingerprint(row) for row in report["findings"]):
        raise ValueError("inline-virtual fingerprint differs from reported effect")
    return required == taken and not report["coverage_holes"]


def evaluate(head, parent, *, expected_head, expected_parent, scope_complete):
    """Report exact debt, proved new findings and findings needing more evidence."""
    head_complete, parent_complete = verified_report(head, expected_head), verified_report(parent, expected_parent)
    if head["requested_owners"] != parent["requested_owners"]:
        raise ValueError("candidate and parent inline-virtual scopes differ")
    typed_scope = head.get("typed_scope")
    if typed_scope != parent.get("typed_scope"):
        raise ValueError("Candidate and parent carry different protected table selections.")
    if type(scope_complete) is not bool:
        raise ValueError("inline-virtual scope must be validated by the caller")
    candidate = {"findings": [dict(row) for row in head["findings"]]}
    mark_parent(candidate, parent)
    counts = Counter(item["comparison_to_parent"] for item in candidate["findings"])
    complete = head_complete and parent_complete and scope_complete
    if complete and counts["changed-from-comparable-parent"]:
        status = "fail"
    elif not complete or counts["prior-unresolved"]:
        status = "needs-evidence"
    else:
        status = "pass"
    return {
        "format": 1, "head": expected_head, "parent": expected_parent,
        "status": status, "accepted": status == "pass", "complete_input_scope": complete,
        "requested_owners": head["requested_owners"],
        **({"typed_scope": typed_scope} if typed_scope is not None else {}),
        "findings": candidate["findings"], "counts": dict(sorted(counts.items())),
        "coverage": {
            side: {key: report[key] for key in ("required_tus", "authenticated_tus", "coverage_holes")}
                  | ({"context_table_holes": report["context_table_holes"]} if "context_table_holes" in report else {})
            for side, report in (("head", head), ("parent", parent))
        },
    }


def validate_binding(repo, binding, candidate_pin, *, direct_parent=False):
    if set(binding) != {"head", "base", "tree"} or not all(
        isinstance(value, str) and PIN.fullmatch(value) for value in (*binding.values(), candidate_pin)
    ):
        raise ValueError("virtual receipt needs full head, base, tree and candidate pins")
    root = ["git", "--git-dir", os.fspath(repo)]
    if direct_parent:
        result = subprocess.run([*root, "cat-file", "commit", candidate_pin], capture_output=True)
        if result.returncode:
            raise ValueError("virtual receipt cannot read the admitted candidate commit")
        headers = result.stdout.split(b"\n\n", 1)[0].split(b"\n")
        if [line for line in headers if line.startswith(b"parent ")] != [b"parent " + binding["base"].encode("ascii")]:
            raise ValueError("virtual receipt candidate has a different protected parent")
        tree = headers[0].removeprefix(b"tree ").decode("ascii")
    else:
        subprocess.run([*root, "merge-base", "--is-ancestor", binding["base"], candidate_pin],
                       check=True, stdout=subprocess.DEVNULL)
        tree = subprocess.check_output([*root, "rev-parse", f"{candidate_pin}^{{tree}}"], text=True).strip()
    if tree != binding["tree"]:
        raise ValueError("virtual receipt tree differs from the admitted compiler projection")


def make_receipt(repo, binding, candidate_pin, policy_sha256, head_report, base_report, *,
                 scope_complete, direct_parent=False):
    """The trusted planner supplies the admitted binding and recomputed closure."""
    validate_binding(repo, binding, candidate_pin, direct_parent=direct_parent)
    if not isinstance(policy_sha256, str) or not HASH.fullmatch(policy_sha256):
        raise ValueError("virtual receipt policy is unpinned")
    evidence = evaluate(head_report, base_report, expected_head=candidate_pin,
                        expected_parent=binding["base"], scope_complete=scope_complete)
    state = "pending" if evidence["status"] == "needs-evidence" else evidence["status"]
    return {
        "binding": dict(binding), "policy_sha256": policy_sha256,
        "verdict": state, "state": state, "evidence_sha256": sha256(encoded(evidence)).hexdigest(),
    }, evidence
