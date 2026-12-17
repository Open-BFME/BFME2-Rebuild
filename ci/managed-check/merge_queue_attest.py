"""Credentialed merge-queue pre-step: attest a merge group's constituent pull requests from GitHub.

merge-queue-boat.yml runs this in its plan job with a step-scoped read token (contents, actions, pull-requests and
statuses: read), before the credential-free planner. It discovers the candidate constituents of base..head (each
first-parent commit's `(#N)` title suffix and GitHub's commit-to-pull-request association) and reads, for each
candidate, its live pull request, the newest protected BFME II / Boat status on its exact head and, when that status
is a success, that run's bounded source-free PR policy receipt (bfme-report-<attempt>/policy-receipt.json). It writes
one bounded attestation without any source. Nothing here attributes a commit: merge_queue_plan.py does that offline,
only by exact 3-way tree reproduction.

The planner and the report import the validators below. Imports stay within the standard library, common.py,
fork_admission.py and github_status.py: merge_queue_report.py runs from a sparse ci/managed-check checkout.
"""
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from zipfile import BadZipFile, ZipFile

from common import CONTEXT, HEX40, HEX64, REPO, REPO_ID, check_rollout, digest, drift_rollout, encoded
from fork_admission import (BOT_ID, CLEANUP_CLASSES, check_policy, has_label, parse_cleanup_trailer,
                            trusted_batch_pr)
from github_status import NoRedirect

ATTESTATION_SCHEMA = 1
ATTESTATION_ENV = "BFME_MQ_ATTESTATION"
MAX_ATTESTATION_BYTES = 512 * 1024
MAX_CONSTITUENTS = 64
MAX_GROUP_COMMITS = 64
MAX_STATUS_PAGES = 3
# The PR route's receipt (github_io.py writes it beside verdict.json and summary.md).
POLICY_RECEIPT = "policy-receipt.json"
POLICY_RECEIPT_SCHEMA = 1
RECEIPT_KEYS = ("schema", "pr", "head", "measured_base", "measured_tree", "plan_hash", "drift_policy",
                "cleanup_class", "object_drift_mode", "object_drift_generation", "all_objects_identical",
                "trusted_drift_used")
MAX_RECEIPT_BYTES = 64 * 1024
MAX_REPORT_ZIP = 2 * 1024**2
MANAGED_WORKFLOW = ".github/workflows/managed-pr.yml"
RUN_URL = re.compile(rf"https://github\.com/{re.escape(REPO)}/actions/runs/([1-9][0-9]{{0,19}})\Z")
TITLE_NUMBER = re.compile(r"\(#([1-9][0-9]{0,8})\)\s*\Z")
LIVE_CLASSES = tuple(name for name in CLEANUP_CLASSES if name != "merge-group")
ROLE = re.compile(r"[A-Z][A-Z_]{0,31}\Z")
STATES = ("success", "failure", "error", "pending")
STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z\Z")
CONSTITUENT_KEYS = ("pr", "head", "head_repo_id", "author_association", "trusted_batch", "boat_ok_label",
                    "cleanup_class", "status", "receipt", "receipt_sha256")
PROOF_KEYS = ("pr", "head", "commit", "status_id", "status_state", "receipt_sha256", "cleanup_class",
              "drift_policy", "all_objects_identical", "trusted_batch", "boat_ok_label", "author_association")
MAX_NOTES = 16
STORAGE_SUFFIXES = (".blob.core.windows.net", ".actions.githubusercontent.com")


def _number(value):
    return type(value) is int and 0 < value < 10**9


def _sha(value, pattern=HEX40):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


# ------------------------------------------------------------------------------------------- PR policy receipts
def check_policy_receipt(receipt, *, pr=None, head=None):
    """A PR policy receipt with exactly its bounded fields, bound to PR and HEAD when given."""
    if (not isinstance(receipt, dict) or set(receipt) != set(RECEIPT_KEYS)
            or receipt["schema"] != POLICY_RECEIPT_SCHEMA or not _number(receipt["pr"])
            or not all(_sha(receipt[key]) for key in ("head", "measured_base", "measured_tree"))
            or not _sha(receipt["plan_hash"], HEX64)
            or any(type(receipt[key]) is not bool for key in ("all_objects_identical", "trusted_drift_used"))):
        raise ValueError("A PR policy receipt is malformed.")
    if check_policy(receipt)["drift_policy"] == "merge-group":
        raise ValueError("A PR policy receipt cannot carry the merge-group drift policy.")
    check_rollout(receipt)
    if (pr is not None and receipt["pr"] != pr) or (head is not None and receipt["head"] != head):
        raise ValueError("A PR policy receipt belongs to another pull request or head.")
    return receipt


def receipt_from_zip(data):
    """The one policy-receipt.json member of a bfme-report ZIP, bounded before and after decompression."""
    with ZipFile(BytesIO(data)) as archive:
        members = [item for item in archive.infolist() if item.filename == POLICY_RECEIPT]
        if len(members) != 1:
            raise ValueError("The Boat report has no unique policy receipt.")
        item = members[0]
        if (item.is_dir() or item.file_size > MAX_RECEIPT_BYTES
                or ((item.external_attr >> 16) & 0o170000) not in (0, 0o100000)):
            raise ValueError("The Boat report's policy receipt is oversized or not a file.")
        with archive.open(item) as stream:
            raw = stream.read(MAX_RECEIPT_BYTES + 1)
    if len(raw) > MAX_RECEIPT_BYTES:
        raise ValueError("The Boat report's policy receipt exceeded its allowance.")
    return json.loads(raw)


# ------------------------------------------------------------------------------------------------ Boat statuses
def boat_statuses(fetch, sha):
    """Every commit status on SHA (newest first, at most MAX_STATUS_PAGES pages); FETCH reads one API path."""
    found = []
    for page in range(1, MAX_STATUS_PAGES + 1):
        rows = fetch(f"commits/{sha}/statuses?per_page=100&page={page}")
        if not isinstance(rows, list):
            raise ValueError("GitHub returned malformed commit statuses.")
        found.extend(rows)
        if len(rows) < 100:
            break
    return found


def newest_boat_status(statuses):
    """The newest protected BFME II / Boat status (posted by the Actions bot), whatever its state: a newer failure,
    error or pending status is never skipped for an older success."""
    eligible = [item for item in statuses if isinstance(item, dict) and item.get("context") == CONTEXT
                and isinstance(item.get("creator"), dict) and item["creator"].get("id") == BOT_ID
                and type(item.get("id")) is int and isinstance(item.get("created_at"), str)]
    return max(eligible, key=lambda item: (item["created_at"], item["id"]), default=None)


def status_record(item):
    if item is None:
        return None
    return {"id": item["id"], "state": item.get("state"), "created_at": item["created_at"],
            "target_url": item.get("target_url")}


def _check_status(status):
    if status is None:
        return
    if not isinstance(status, dict) or set(status) != {"id", "state", "created_at", "target_url"}:
        raise ValueError("An attested Boat status is malformed.")
    url = status["target_url"]
    if (type(status["id"]) is not int or not 0 < status["id"] < 2**63 or status["state"] not in STATES
            or not isinstance(status["created_at"], str) or not STAMP.fullmatch(status["created_at"])
            or not (url is None or (isinstance(url, str) and len(url) <= 512 and url.isascii()
                                    and url.isprintable()))):
        raise ValueError("An attested Boat status is malformed.")


# ---------------------------------------------------------------------------------------- live pull request facts
def live_facts(pr, number):
    """The live, source-free facts of one pull request into main, or None when it is not one."""
    if (not isinstance(pr, dict) or pr.get("number") != number
            or (pr.get("base") or {}).get("ref") != "main"
            or ((pr.get("base") or {}).get("repo") or {}).get("id") != REPO_ID):
        return None
    head = (pr.get("head") or {}).get("sha")
    role = pr.get("author_association")
    repo_id = ((pr.get("head") or {}).get("repo") or {}).get("id")
    if not _sha(head) or not isinstance(role, str) or not ROLE.fullmatch(role):
        return None
    return {"pr": number, "head": head, "head_repo_id": repo_id if type(repo_id) is int else None,
            "author_association": role, "trusted_batch": trusted_batch_pr(pr), "boat_ok_label": has_label(pr, "boat-ok"),
            "cleanup_class": parse_cleanup_trailer(pr.get("body") or "") or "none"}


# ------------------------------------------------------------------------------------------------ attestations
def check_constituent(item):
    if not isinstance(item, dict) or set(item) != set(CONSTITUENT_KEYS):
        raise ValueError("An attested constituent is malformed.")
    if (not _number(item["pr"]) or not _sha(item["head"])
            or not (item["head_repo_id"] is None or type(item["head_repo_id"]) is int)
            or not isinstance(item["author_association"], str) or not ROLE.fullmatch(item["author_association"])
            or type(item["trusted_batch"]) is not bool or type(item["boat_ok_label"]) is not bool
            or item["cleanup_class"] not in LIVE_CLASSES):
        raise ValueError("An attested constituent is malformed.")
    _check_status(item["status"])
    receipt = item["receipt"]
    if receipt is None:
        if item["receipt_sha256"] is not None:
            raise ValueError("An attested constituent names a receipt it does not carry.")
        return item
    check_policy_receipt(receipt, pr=item["pr"], head=item["head"])
    if (item["status"] is None or item["status"]["state"] != "success"
            or item["receipt_sha256"] != digest(encoded(receipt))):
        raise ValueError("An attested receipt is not bound to a successful Boat status.")
    return item


class NotFoundError(ValueError):
    """GitHub returned HTTP 404 (a genuinely absent PR/resource, not a transient API outage)."""


def _note(text):
    clean = " ".join(str(text).split())
    clean = "".join(ch if 32 <= ord(ch) < 127 else "?" for ch in clean)
    return (clean or "metadata unavailable")[:240]


def check_attestation(document, *, base, head, rollout):
    """One bounded attestation for exactly this group base, head and rollout; constituents sorted by number."""
    if (not isinstance(document, dict)
            or set(document) != {"schema", "base", "head", "object_drift_mode", "object_drift_generation",
                                 "constituents", "metadata_errors"}
            or document["schema"] != ATTESTATION_SCHEMA or document["base"] != base or document["head"] != head):
        raise ValueError("The constituent attestation belongs to another merge group.")
    check_rollout(document, rollout)
    constituents = document["constituents"]
    errors = document["metadata_errors"]
    if (not isinstance(constituents, list) or len(constituents) > MAX_CONSTITUENTS
            or not isinstance(errors, list) or len(errors) > MAX_NOTES
            or not all(isinstance(e, str) and 0 < len(e) <= 240 and e.isascii() and e.isprintable() for e in errors)):
        raise ValueError("The constituent attestation is malformed.")
    for item in constituents:
        check_constituent(item)
    numbers = [item["pr"] for item in constituents]
    if numbers != sorted(set(numbers)):
        raise ValueError("The constituent attestation repeats or misorders a pull request.")
    return document


def load_attestation(path, *, base, head, rollout):
    path = Path(path)
    if not str(path) or path.is_symlink() or not path.is_file():
        raise ValueError("The constituent attestation is missing.")
    with path.open("rb") as stream:
        raw = stream.read(MAX_ATTESTATION_BYTES + 1)
    if len(raw) > MAX_ATTESTATION_BYTES:
        raise ValueError("The constituent attestation exceeded its allowance.")
    document = json.loads(raw)
    if encoded(document) != raw:
        raise ValueError("The constituent attestation is not in its canonical form.")
    return check_attestation(document, base=base, head=head, rollout=rollout)


def check_attestation_proof(proof):
    """The bounded proof manifest.json binds: every attributed constituent's identity, its newest Boat status, its
    receipt digest and policy, and its live class, role and labels, plus notes on unverified claims."""
    if not isinstance(proof, dict) or set(proof) != {"constituents", "unattributed_commits", "notes"}:
        raise ValueError("The merge queue plan has a malformed attestation proof.")
    rows, notes = proof["constituents"], proof["notes"]
    if (not isinstance(rows, list) or len(rows) > MAX_CONSTITUENTS
            or type(proof["unattributed_commits"]) is not int
            or not 0 <= proof["unattributed_commits"] <= MAX_GROUP_COMMITS
            or not isinstance(notes, list) or len(notes) > MAX_NOTES
            or not all(isinstance(note, str) and 0 < len(note) <= 240 and note.isprintable() for note in notes)):
        raise ValueError("The merge queue plan has a malformed attestation proof.")
    for row in rows:
        if (not isinstance(row, dict) or set(row) != set(PROOF_KEYS) or not _number(row["pr"])
                or not _sha(row["head"]) or not _sha(row["commit"])
                or not (row["status_id"] is None or (type(row["status_id"]) is int and row["status_id"] > 0))
                or not (row["status_state"] is None or row["status_state"] in STATES)
                or (row["status_id"] is None) != (row["status_state"] is None)
                or not (row["receipt_sha256"] is None or _sha(row["receipt_sha256"], HEX64))
                or row["cleanup_class"] not in LIVE_CLASSES
                or not (row["drift_policy"] is None or row["drift_policy"] in ("ordinary", "attested", "class-A",
                                                                               "class-C"))
                or not (row["all_objects_identical"] is None or type(row["all_objects_identical"]) is bool)
                or (row["receipt_sha256"] is None) != (row["drift_policy"] is None)
                or (row["receipt_sha256"] is None) != (row["all_objects_identical"] is None)
                or type(row["trusted_batch"]) is not bool or type(row["boat_ok_label"]) is not bool
                or not isinstance(row["author_association"], str) or not ROLE.fullmatch(row["author_association"])):
            raise ValueError("The merge queue plan has a malformed attested constituent.")
    numbers = [row["pr"] for row in rows]
    commits = [row["commit"] for row in rows]
    if numbers != sorted(set(numbers)) or len(set(commits)) != len(commits):
        raise ValueError("The merge queue plan attributes a commit or pull request twice.")
    return proof


# ----------------------------------------------------------------------------------------------------- the API
class Api:
    """Read-only GitHub REST access with the step-scoped token; artifact ZIPs follow one signed-storage redirect
    without forwarding the token (as recovery_artifacts.Actions.download does)."""

    def __init__(self, token=None):
        self.token = token if token is not None else os.environ.pop("BFME_READ_TOKEN", "")
        if not isinstance(self.token, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{15,2048}", self.token):
            raise ValueError("The constituent attestation requires its read-only repository token.")
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def _request(self, path):
        return urllib.request.Request("https://api.github.com/repos/" + REPO + "/" + path, headers={
            "Authorization": "Bearer " + self.token, "Accept": "application/vnd.github+json"})

    @staticmethod
    def _bounded(response, limit):
        with response:
            value = response.read(limit + 1)
        if len(value) > limit:
            raise ValueError("A GitHub response exceeded its allowance.")
        return value

    def get(self, path):
        try:
            return json.loads(self._bounded(self.opener.open(self._request(path), timeout=25), 2 * 1024**2))
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise NotFoundError(f"The GitHub API returned HTTP 404.") from None
            raise ValueError(f"The GitHub API returned HTTP {error.code}.") from None
        except (urllib.error.URLError, TimeoutError):
            raise ValueError("The GitHub API is unavailable.") from None

    def artifact_zip(self, ident, checksum):
        try:
            response = self.opener.open(self._request(f"actions/artifacts/{int(ident)}/zip"), timeout=25)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise NotFoundError("The artifact ZIP returned HTTP 404.") from None
            if error.code != 302:
                raise ValueError(f"The artifact ZIP returned HTTP {error.code}.") from None
            location = error.headers.get("Location") or ""
            error.close()
            url = urllib.parse.urlsplit(location)
            if (url.scheme != "https" or not url.hostname or url.username or url.password
                    or url.port not in (443, None) or not url.hostname.endswith(STORAGE_SUFFIXES)):
                raise ValueError("Unexpected artifact storage origin.") from None
            try:
                response = self.opener.open(urllib.request.Request(location), timeout=25)
            except urllib.error.HTTPError as dl_err:
                if dl_err.code == 404:
                    raise NotFoundError("The signed artifact storage returned HTTP 404.") from None
                raise ValueError(f"The signed artifact storage returned HTTP {dl_err.code}.") from None
            except (urllib.error.URLError, TimeoutError):
                raise ValueError("The signed artifact storage is unavailable.") from None
        except (urllib.error.URLError, TimeoutError):
            raise ValueError("The artifact ZIP is unavailable.") from None
        data = self._bounded(response, MAX_REPORT_ZIP)
        if digest(data) != checksum:
            raise ValueError("The artifact ZIP differs from its GitHub digest.")
        return data


# -------------------------------------------------------------------------------------------------- discovery
def first_parent_commits(api, base, head):
    """The first-parent commit rows of base..head, oldest first (GitHub listing; attribution stays offline)."""
    listed, page = {}, 1
    while page <= 4:
        rows = api.get(f"commits?sha={head}&per_page=100&page={page}")
        if not isinstance(rows, list):
            raise ValueError("GitHub returned a malformed commit listing.")
        listed.update((row["sha"], row) for row in rows if isinstance(row, dict) and _sha(row.get("sha")))
        chain, sha = [], head
        while sha != base and sha in listed and len(chain) <= MAX_GROUP_COMMITS:
            row = listed[sha]
            chain.append(row)
            parents = row.get("parents") or []
            sha = parents[0].get("sha") if parents and isinstance(parents[0], dict) else None
        if sha == base:
            return list(reversed(chain))
        if len(chain) > MAX_GROUP_COMMITS or len(rows) < 100:
            break
        page += 1
    raise ValueError("The merge group's first-parent history does not reach its base within the commit limit.")


def candidate_numbers(api, commits, errors=None):
    """Pull request numbers the group's commits name: a `(#N)` title suffix or GitHub's association."""
    numbers = set()
    for row in commits:
        title = str(((row.get("commit") or {}).get("message") or "")).split("\n", 1)[0]
        found = TITLE_NUMBER.search(title)
        if found:
            numbers.add(int(found.group(1)))
        try:
            associated = api.get(f"commits/{row['sha']}/pulls")
        except NotFoundError:
            associated = []
        except ValueError as err:
            msg = f"commit {row['sha'][:12]} pull-request lookup failed ({err})"
            print(f"Commit {row['sha'][:12]}: GitHub did not list its pull requests ({err}); recording incomplete coverage.")
            if errors is not None and len(errors) < MAX_NOTES:
                errors.append(_note(msg))
            associated = []
        for pr in associated if isinstance(associated, list) else ():
            if (isinstance(pr, dict) and _number(pr.get("number"))
                    and ((pr.get("base") or {}).get("repo") or {}).get("id") == REPO_ID):
                numbers.add(pr["number"])
    if len(numbers) > MAX_CONSTITUENTS:
        raise ValueError("The merge group names too many pull requests.")
    return sorted(numbers)


def read_receipt(api, number, head, status, *, errors=None):
    """(receipt, None) for the bounded PR policy receipt of the run behind STATUS, or (None, reason).
    Transient API or storage outages on run, artifact-list or ZIP lookup append to ERRORS so enforce mode
    fails closed instead of erasing evidence of a prior class; 404/absent/malformed receipts stay ordinary."""
    found = RUN_URL.fullmatch(status.get("target_url") or "")
    if not found:
        return None, "its Boat status names no protected run"
    run_id = found.group(1)
    try:
        run = api.get(f"actions/runs/{run_id}")
    except NotFoundError:
        return None, "its Boat status names an absent workflow run"
    except ValueError as err:
        if errors is not None and len(errors) < MAX_NOTES:
            errors.append(_note(f"#{number} run {run_id} lookup failed ({err})"))
        return None, f"its workflow run lookup failed ({err})"
    if not isinstance(run, dict):
        return None, "its workflow run metadata is malformed"
    run_status, conclusion = run.get("status"), run.get("conclusion")
    run_ok = run_status == "in_progress" or (run_status == "completed" and conclusion == "success")
    if (str(run.get("id")) != run_id or (run.get("repository") or {}).get("id") != REPO_ID
            or run.get("path") != MANAGED_WORKFLOW or not run_ok or type(run.get("run_attempt")) is not int
            or not 0 < run["run_attempt"] < 10**6):
        return None, "its Boat status names another or unsuccessful workflow"
    name = f"bfme-report-{run['run_attempt']}"
    try:
        rows = api.get(f"actions/runs/{run_id}/artifacts?name={name}&per_page=5")
    except NotFoundError:
        return None, "its run has no readable artifact listing"
    except ValueError as err:
        if errors is not None and len(errors) < MAX_NOTES:
            errors.append(_note(f"#{number} run {run_id} artifacts lookup failed ({err})"))
        return None, f"its artifact listing failed ({err})"
    if not isinstance(rows, dict):
        return None, "its artifact listing is malformed"
    artifacts = [row for row in (rows.get("artifacts") or ()) if isinstance(row, dict) and row.get("name") == name]
    if len(artifacts) != 1:
        return None, "its run has no unique report artifact"
    row = artifacts[0]
    checksum = str(row.get("digest") or "").removeprefix("sha256:")
    if (row.get("expired") is not False or type(row.get("id")) is not int or not _sha(checksum, HEX64)
            or type(row.get("size_in_bytes")) is not int or not 0 < row["size_in_bytes"] <= MAX_REPORT_ZIP
            or str((row.get("workflow_run") or {}).get("id")) != run_id):
        return None, "its report artifact has unexpected provenance"
    try:
        zip_bytes = api.artifact_zip(row["id"], checksum)
    except NotFoundError:
        return None, "its report artifact is absent"
    except ValueError as err:
        if errors is not None and len(errors) < MAX_NOTES:
            errors.append(_note(f"#{number} artifact {row['id']} download failed ({err})"))
        return None, f"its report artifact download failed ({err})"
    try:
        receipt = check_policy_receipt(receipt_from_zip(zip_bytes), pr=number, head=head)
    except (ValueError, KeyError, TypeError, AttributeError, BadZipFile):
        return None, "its policy receipt is unavailable or malformed"
    expected_desc = f"BFME II comparison passed (main {receipt['measured_base'][:12]})"
    if status.get("description") != expected_desc:
        return None, "its Boat status does not match the receipt's measured base"
    expected = {"pull_request_target": head, "repository_dispatch": receipt["measured_base"]}.get(run.get("event"))
    if expected is None or run.get("head_sha") != expected:
        return None, "its run did not measure this exact head"
    return receipt, None


def attest(api, base, head, rollout):
    """The bounded attestation of every candidate constituent of base..head."""
    constituents, metadata_errors = [], []
    for number in candidate_numbers(api, first_parent_commits(api, base, head), metadata_errors):
        try:
            facts = live_facts(api.get(f"pulls/{number}"), number)
        except NotFoundError:
            facts = None
        except ValueError as err:
            msg = f"#{number} metadata lookup failed ({err})"
            print(f"Pull request #{number}: metadata unavailable ({err}); recording incomplete coverage.")
            if len(metadata_errors) < MAX_NOTES:
                metadata_errors.append(_note(msg))
            continue
        if facts is None:
            print(f"#{number} is not a readable pull request into main; it is not a constituent.")
            continue
        try:
            newest = newest_boat_status(boat_statuses(api.get, facts["head"]))
        except ValueError as err:
            msg = f"#{number} Boat status lookup failed ({err})"
            print(f"Pull request #{number}: its Boat statuses could not be read ({err}); recording incomplete coverage.")
            if len(metadata_errors) < MAX_NOTES:
                metadata_errors.append(_note(msg))
            newest = None
        receipt = None
        if newest is not None and newest.get("state") == "success":
            receipt, reason = read_receipt(api, number, facts["head"], newest, errors=metadata_errors)
            if reason:
                print(f"Pull request #{number}: no verified policy receipt ({reason}).")
        constituents.append(facts | {"status": status_record(newest), "receipt": receipt,
                                     "receipt_sha256": digest(encoded(receipt)) if receipt is not None else None})
    document = {"schema": ATTESTATION_SCHEMA, "base": base, "head": head, **rollout,
                "constituents": constituents, "metadata_errors": metadata_errors}
    return check_attestation(document, base=base, head=head, rollout=rollout)


def main(out_path):
    from merge_queue_plan import parse_event

    os.umask(0o077)
    env = os.environ
    target = Path(out_path)
    if "\n" in str(target) or "\r" in str(target):
        raise ValueError("The attestation path is malformed.")
    rollout = drift_rollout(env)
    base, head, _ref = parse_event(env)
    document = attest(Api(), base, head, rollout)
    payload = encoded(document)
    if len(payload) > MAX_ATTESTATION_BYTES:
        raise ValueError("The constituent attestation exceeded its allowance.")
    target.write_bytes(payload)
    with Path(env["GITHUB_ENV"]).open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(f"{ATTESTATION_ENV}={target}\n")
    print(f"Attested {len(document['constituents'])} candidate constituent pull request(s) of {head[:12]}.")


if __name__ == "__main__":
    main(*sys.argv[1:2])
