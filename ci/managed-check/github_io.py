"""Fetch exact source objects and publish the managed check report."""
import os
from pathlib import Path
import sys

from common import REPO, REPO_ID, check_rollout, drift_rollout, read, write
from github_status import GitHub, Superseded, event
from fork_admission import (authority, bot_dispatch, check_policy, enabled, policy_current, reservation_kind,
                            trusted_batch_pr, wide_enabled)
from gitrepo import Git, GitFailure
from merge_queue_attest import POLICY_RECEIPT, POLICY_RECEIPT_SCHEMA, check_policy_receipt

_STATUS_EVENT = event
# Both the step summary and bfme-report-<attempt>/summary.md, final newline included, in UTF-8 bytes.
SUMMARY_LIMIT = 7900
STALE_POLICY = ("The pull request's Cleanup: class or its approval changed after measurement. Re-run all jobs, or "
                "re-apply boat-ok, to measure the current policy.")


def policy_receipt(binding, decision, verdict):
    """The bounded, source-free PR policy receipt (policy-receipt.json, beside verdict.json and summary.md in
    bfme-report-<attempt>) one Boat verdict binds: the exact head, measured base, tree and plan, the drift policy and
    rollout of its decision, and the object-identity facts of its verdict. The merge queue reads it through the
    newest protected Boat status of the exact head (merge_queue_attest.py)."""
    facts = {name: verdict.get(name) for name in ("all_objects_identical", "trusted_drift_used")}
    receipt = ({"schema": POLICY_RECEIPT_SCHEMA, "pr": binding["number"], "head": binding["head"],
                "measured_base": decision["base"], "measured_tree": decision["tree"], "plan_hash": decision["plan"]}
               | check_policy(decision) | check_rollout(decision) | facts)
    return check_policy_receipt(receipt, pr=binding["number"], head=binding["head"])


def require_current_policy(pr, decision):
    """Superseded unless the live pull request still has the policy measured (fork_admission.policy_current)."""
    if not policy_current(pr, decision, os.environ):
        print(STALE_POLICY)
        raise Superseded()


def bounded_summary(text, limit=SUMMARY_LIMIT):
    """The published report plus its final newline, at most LIMIT UTF-8 bytes (cut at a line boundary)."""
    lines = text.split("\n")
    while lines and len(("\n".join(lines) + "\n").encode("utf-8")) > limit:
        lines.pop()
    return "\n".join(lines) + "\n"


def _event_for_publish(api, *, allow_moved_main=False):
    if allow_moved_main and event is _STATUS_EVENT:
        return event(api, allow_moved_main=True)
    return event(api)


def _check_current(api, binding, *, allow_disjoint=False):
    if allow_disjoint and hasattr(api, "current_or_disjoint"):
        return api.current_or_disjoint(binding)
    return api.current(binding)


def _allow_disjoint_publish(decision, record):
    return (isinstance(decision, dict)
            and decision.get("kind") == "compile"
            and decision.get("automatic_kind") not in {"wide", "trusted-batch"}
            and isinstance(record, dict)
            and record.get("kind") in {"ok", "regression"})


def bind(work):
    api = GitHub()
    # The head must be exact. Main may have moved only on paths disjoint from a narrow change (current_or_disjoint);
    # the check still measures the bound main, and the final report repeats this check before it publishes.
    binding = _event_for_publish(api, allow_moved_main=True)
    pr = _check_current(api, binding, allow_disjoint=True)
    binding.update(authority(pr, binding, os.environ))
    work.mkdir(mode=0o700)
    base = Git(Path.cwd() / ".git")
    if base.rev("HEAD") != binding["base"]:
        raise ValueError("The trusted checkout differs from the protected workflow revision.")
    write(work / "event.json", binding)
    if binding.get("automatic_pending") and os.environ.get("GITHUB_EVENT_NAME") == "repository_dispatch":
        with Path(os.environ["GITHUB_OUTPUT"]).open("a") as stream:
            stream.write("automatic_external=yes\n")


def fetch(work):
    binding = read(work / "event.json", 4096)
    git = Git(work / "source.git", initialize=True)
    receive_refs(git, f"https://github.com/{REPO}.git", binding)


def receive_refs(git, remote, binding):
    # Fetch into an empty bare repo. A depth-one checkout's alternate store
    # does not carry the checkout's shallow boundary into the receiving repo.
    number = binding["number"]
    result = git.run("fetch", "-q", "--no-tags", "--no-write-fetch-head", "--depth=128", "--", remote,
                     "+refs/heads/main:refs/ci/actual-main", f"+refs/pull/{number}/head:refs/ci/head",
                     timeout=120, check=False)
    if result.returncode:
        # Git diagnostics are transport data. Publish only a fixed reason.
        code = result.stderr.lower()
        reasons = (
            (b"remote ref", "one exact repository ref is unavailable"),
            (b"authenti", "GitHub denied the read credential"),
            (b"permission denied", "GitHub denied repository read access"),
            (b"object", "the received Git object pack could not be verified"),
            (b"size limit", "the transfer exceeded the Git input allowance"),
            (b"unable to access", "the GitHub transfer could not connect"),
        )
        reason = next((reason for fragment, reason in reasons if fragment in code),
                      "the Git transfer did not complete")
        raise GitFailure(f"Protected Git intake failed ({result.returncode}): {reason}.")
    if git.rev("refs/ci/head") != binding["head"]:
        raise Superseded()
    # Main may only have moved ahead of the bound main since bind checked it; the report re-checks disjointness.
    actual_main = git.rev("refs/ci/actual-main")
    if (actual_main != binding["base"]
            and git.run("merge-base", "--is-ancestor", binding["base"], actual_main, check=False).returncode):
        raise Superseded()


def wide_notes(matrix, units):
    if (not isinstance(matrix, dict) or set(matrix) != {"runners", "paired_results"}
            or type(matrix["runners"]) is not int or not 1 <= matrix["runners"] <= 32
            or type(matrix["paired_results"]) is not int or matrix["paired_results"] != 2 * units):
        raise ValueError("Expected the full bounded paired matrix. Found missing or incompatible measurements.")
    yield f"{matrix['runners']} primary Boat assignments returned {matrix['paired_results']} paired TU results."


def publish(phase, admission=None, result=None):
    from quality_format import quality_report
    api = GitHub()
    if phase == "start":
        binding = _event_for_publish(api, allow_moved_main=True)
        pr = _check_current(api, binding, allow_disjoint=True)
        if enabled(os.environ) and authority(pr, binding, os.environ).get("automatic_pending"):
            return
        # Only the Boat status starts pending: the landing workflow reads it as "measuring" and does not dispatch the
        # same head twice. Inline virtual is report-only, and its report step writes the final status.
        api.status(binding, "pending", "Waiting for protected intake and Boat comparison")
        return
    binding = _event_for_publish(api, allow_moved_main=True)
    decision_path = admission / "decision.json"
    final_path = result / "verdict.json"
    record = {"kind": "infrastructure", "messages": [
        "Protected source intake did not produce a verified receipt. Re-run all jobs."]}
    decision = read(decision_path, 4096) if decision_path.is_file() else None
    verdict_payload = receipt = None
    if decision:
        identity = {"version": 1, "repo": REPO_ID} | {k: binding[k] for k in ("base", "head", "number")}
        if any(decision.get(key) != value for key, value in identity.items()):
            raise ValueError("The admission receipt came from a different pull request.")
        if decision["kind"] == "gate":
            record = {"kind": "gate", "rules": decision["rules"], "location": decision.get("location")}
        elif decision["kind"] == "awaiting-automatic":
            record = {"kind": "pending", "messages": [
                "Waiting for automatic admission. See the Admission status for any hold."]}
        elif decision["kind"] == "awaiting-approval":
            record = {"kind": "pending", "messages": ["A maintainer can approve Boat comparison by adding the boat-ok label."]}
        elif decision["kind"] in {"compile", "wide"}:
            record = {"kind": "infrastructure", "messages": [
                "Boat compiler or native comparison did not produce a verified receipt. Re-run all jobs."]}
        if "automatic_author" in decision and os.environ.get("BFME_AUTOMATIC_CLAIM") != "yes":
            record = {"kind": "pending", "messages": [
                "This run has no automatic reservation. See the Admission status."]}
        if (decision["kind"] in {"compile", "wide"} and final_path.is_file()
                and ("automatic_author" not in decision or os.environ.get("BFME_AUTOMATIC_CLAIM") == "yes")):
            verdict = read(final_path, 256 * 1024)
            identity |= {k: decision[k] for k in ("tree", "plan")}
            if any(verdict.get(key) != value for key, value in identity.items()):
                raise ValueError("The compiler receipt did not match the admission.")
            # Every compile and wide decision binds all four policy fields; the verdict repeats them. A missing or
            # stale field refuses publication.
            drift_fields, expected_rollout = check_policy(decision), check_rollout(decision)
            check_rollout(decision, drift_rollout(os.environ))
            check_rollout(verdict, expected_rollout)
            check_policy(verdict, drift_fields)
            receipt = policy_receipt(binding, decision, verdict)
            record = verdict["report"]
            metadata = {"counts": verdict["counts"], "functions": verdict["functions"], "kind": record["kind"]}
            if "emitted_data" in record:
                metadata["emitted_data"] = record["emitted_data"]
            if decision["kind"] == "wide":
                matrix = verdict["matrix"]
                record["messages"].extend(wide_notes(matrix, record["judged"]))
                metadata["matrix"] = matrix
            verdict_payload = identity | metadata
    allow_disjoint = _allow_disjoint_publish(decision, record)
    current = _check_current(api, binding, allow_disjoint=allow_disjoint)
    if receipt is not None and record.get("kind") == "ok":
        # A same-head body edit, label removal or role change since measurement needs a fresh evaluation.
        require_current_policy(current, decision)
    out = Path(os.environ["MANAGED_PUBLIC_REPORT"])
    out.mkdir(mode=0o700, exist_ok=True)
    if verdict_payload is not None:
        write(out / "verdict.json", verdict_payload)
    report = bounded_summary(quality_report(binding["base"], binding["head"], record))
    (out / "summary.md").write_text(report, encoding="utf-8", newline="\n")
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(report)
    states = {"ok": "success", "pending": "pending", "gate": "failure", "regression": "failure",
              "infrastructure": "error"}
    status = states[record["kind"]]
    message = {"success": "BFME II comparison passed", "failure": "BFME II check refused this patch",
               "pending": "Waiting for required approval",
               "error": ("Boat comparison unavailable. Re-run all jobs." if decision else
                         "Protected Git intake unavailable. Re-run all jobs.")}[status]
    # Keep the status pending if the event was superseded while preparing the report.
    latest = _check_current(api, binding, allow_disjoint=allow_disjoint)
    if decision and (decision["kind"] == "awaiting-automatic"
                     or ("automatic_author" in decision and os.environ.get("BFME_AUTOMATIC_CLAIM") != "yes")):
        return
    if status == "success":
        if receipt is not None:
            require_current_policy(latest, decision)
        if "automatic_author" in (decision or {}):
            auto_ok = wide_enabled(os.environ) if decision.get("automatic_kind") == "wide" else enabled(os.environ)
            if (not auto_ok or not bot_dispatch(os.environ)
                    or os.environ.get("BFME_AUTOMATIC_CLAIM") != "yes" or reservation_kind(latest) is None
                    or (latest.get("user") or {}).get("id") != decision["automatic_author"]
                    or (decision.get("automatic_kind") == "trusted-batch" and not trusted_batch_pr(latest))):
                raise Superseded()
        elif not authority(latest, binding, os.environ)["approved"]:
            raise Superseded()
        if receipt is not None:
            write(out / POLICY_RECEIPT, receipt)
    api.status(binding, status, f"{message} (main {binding['base'][:12]})")
    if phase == "finish" and status == "success" and os.environ.get("GITHUB_OUTPUT"):
        # Only a passing verdict, written for the current main or a verified disjoint ancestor, is announced.
        # GitHub starts no workflow_run for a run started with the Actions token, so the dispatch-started check
        # wakes the landing workflow itself.
        with Path(os.environ["GITHUB_OUTPUT"]).open("a") as stream:
            stream.write("verdict=success\n")
    if phase == "finish" and status == "error" and decision and os.environ.get("GITHUB_OUTPUT"):
        # Measured nothing (a machine or receipt fault, not a verdict): the run asks admission to look again once it
        # has completed; admission re-issues a claimed reservation at most twice (ledger.reissue_unmeasured).
        with Path(os.environ["GITHUB_OUTPUT"]).open("a") as stream:
            stream.write("verdict=unavailable\n")
    if status in {"failure", "error"}:
        raise SystemExit(1)


if __name__ == "__main__":
    os.umask(0o077)
    mode, *args = sys.argv[1:]
    try:
        if mode == "bind":
            bind(Path(args[0]))
        elif mode == "fetch":
            fetch(Path(args[0]))
        elif mode == "start":
            publish(mode)
        elif mode == "finish":
            publish(mode, *map(Path, args))
        else:
            raise ValueError("Unknown protected GitHub operation.")
    except Superseded:
        print("This event was superseded by a change to the pull request or main.")
        raise SystemExit(2) from None

