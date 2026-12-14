"""Admission ledger: durable, single-use reservations via compare-and-set on admission-ledger."""
import base64, datetime, json, random, time

LEDGER_BRANCH = "admission-ledger"
LEDGER_FILE = "ledger.json"
ATTEMPTS = 12
MAX_REISSUES = 4
_sleep = time.sleep
VALID_KINDS = ("narrow", "wide", "trusted-narrow", "trusted-wide", "trusted-batch")
BUDGET_FREE_KINDS = ("trusted-narrow", "trusted-wide", "trusted-batch")


class LedgerError(Exception):
    pass


def days(clock=None):
    now = clock() if clock else datetime.datetime.now(datetime.timezone.utc)
    return [now.strftime("%Y-%m-%d"), (now - datetime.timedelta(days=1)).strftime("%Y-%m-%d")]


def _get(api, path):
    code, payload = api._send("GET", path, None)
    if code not in (200, 403, 404):
        raise LedgerError(f"Expected HTTP 200, 403 or 404 from the ledger. Found HTTP {code}.")
    return code, payload


def _backoff(api, idx):
    if idx + 1 < ATTEMPTS and getattr(api, "live", False) and hasattr(api, "opener"):
        _sleep(0.15 * (idx + 1) + random.uniform(0, 0.15))


def ensure(api):
    if _get(api, f"git/ref/heads/{LEDGER_BRANCH}")[0] == 200:
        return
    note = "Admission reservations written by this repository's workflows (ledger.json).\n"
    code, tree = api.write("POST", "git/trees", {"tree": [{"path": "README.md", "mode": "100644", "type": "blob", "content": note}]})
    if code != 201:
        raise LedgerError(f"Expected HTTP 201 creating the ledger tree. Found HTTP {code}.")
    code, commit = api.write("POST", "git/commits", {"message": "Start the admission ledger", "tree": tree["sha"], "parents": []})
    if code != 201:
        raise LedgerError(f"Expected HTTP 201 creating the ledger commit. Found HTTP {code}.")
    code, _ = api.write("POST", "git/refs", {"ref": f"refs/heads/{LEDGER_BRANCH}", "sha": commit["sha"]})
    if code not in (201, 422):
        raise LedgerError(f"Expected HTTP 201 creating the ledger branch. Found HTTP {code}.")


def _blob(api, sha):
    code, payload = _get(api, f"git/blobs/{sha}")
    if code != 200:
        raise LedgerError(f"Expected HTTP 200 from the blob API. Found HTTP {code}.")
    return base64.b64decode(payload["content"])


def _tree_blob_sha(api):
    code, payload = _get(api, f"git/trees/{LEDGER_BRANCH}")
    if code != 200:
        return None
    return next((e.get("sha") for e in payload.get("tree", []) if e.get("path") == LEDGER_FILE and e.get("type") == "blob"), None)


def _read(api):
    code, payload = _get(api, f"contents/{LEDGER_FILE}?ref={LEDGER_BRANCH}")
    if code == 404:
        return {"version": 2, "days": {}, "reservations": []}, None
    try:
        if code == 403:
            sha = _tree_blob_sha(api)
            if not sha: raise ValueError
            raw = _blob(api, sha)
        else:
            content, encoding, sha = payload.get("content") or "", payload.get("encoding", "base64"), payload.get("sha")
            raw = base64.b64decode(content) if (content and encoding == "base64") else (_blob(api, sha) if sha else None)
            if raw is None: raise ValueError
        data = json.loads(raw)
        if data.get("version") != 2 or not isinstance(data.get("days"), dict) or not isinstance(data.get("reservations"), list):
            raise ValueError
        return data, sha
    except (KeyError, TypeError, ValueError):
        raise LedgerError("Expected a readable ledger.json. Found an unreadable one.") from None


def _write(api, data, sha, message):
    body = {"message": message, "branch": LEDGER_BRANCH,
            "content": base64.b64encode((json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()).decode()}
    if sha: body["sha"] = sha
    code, _ = api.write("PUT", f"contents/{LEDGER_FILE}", body)
    if code in (200, 201): return True
    if code in (409, 422): return False
    raise LedgerError(f"Expected HTTP 200 or 201 for the ledger update. Found HTTP {code}.")


def _match(data, number, head, base):
    return next((i for i in data["reservations"] if i.get("number") == number and i.get("head") == head and i.get("base") == base), None)


def _prune(data, yesterday, base):
    data["days"] = {d: c for d, c in data["days"].items() if d >= yesterday}
    data["reservations"] = [i for i in data["reservations"] if i.get("day", "") >= yesterday or i.get("base") == base]


def reserve(api, limits, author, number, head, base, run, attempt, clock=None, tree=None, kind="narrow"):
    if kind not in VALID_KINDS:
        raise LedgerError(f"Expected kind narrow, wide, trusted-narrow, trusted-wide or trusted-batch. Found {kind!r}.")
    total_key, authors_key = ("total", "authors") if kind == "narrow" else ("wide_total", "wide_authors")
    ensure(api)
    today, yesterday = days(clock)
    for idx in range(ATTEMPTS):
        data, sha = _read(api)
        item = _match(data, number, head, base)
        if item:
            return "already" if (item.get("tree") == tree and item.get("kind") == kind and item.get("author") == author) else "binding-mismatch"
        paid = (any(r.get("day") == today and r.get("number") == number and r.get("head") == head and r.get("kind") == kind and r.get("author") == author for r in data["reservations"])
                or [number, head, kind, author] in data["days"].get(today, {}).get("paid", []))
        if kind not in BUDGET_FREE_KINDS and not paid:
            counts = data["days"].setdefault(today, {"total": 0, "authors": {}, "wide_total": 0, "wide_authors": {}})
            key = str(author)
            if counts[total_key] >= limits["daily_total"] or counts[authors_key].get(key, 0) >= limits["daily_per_author"]:
                return "over-budget"
            counts[total_key] += 1
            counts[authors_key][key] = counts[authors_key].get(key, 0) + 1
        data["reservations"].append({"day": today, "number": number, "author": author, "head": head, "base": base,
                                     "tree": tree, "kind": kind, "admitted_by": {"run": str(run), "attempt": str(attempt)}, "claimed_by": None})
        _prune(data, yesterday, base)
        if _write(api, data, sha, f"Reserve #{number} {head[:12]} on {base[:12]}"):
            return "reserved"
        _backoff(api, idx)
    raise LedgerError(f"Expected a ledger update within {ATTEMPTS} attempts. Found repeated concurrent changes.")


def find(api, number, head, base, clock=None):
    return _match(_read(api)[0], number, head, base)


def claim(api, number, head, base, run, attempt, clock=None, tree=None, *, kind=None, admitted_by=None):
    mine = {"run": str(run), "attempt": str(attempt)}
    for idx in range(ATTEMPTS):
        data, sha = _read(api)
        item = _match(data, number, head, base)
        if not item: return "missing"
        if tree is not None and item.get("tree") != tree: return "tree-mismatch"
        if kind is not None and item.get("kind") != kind: return "kind-mismatch"
        if admitted_by is not None and item.get("admitted_by") != admitted_by: return "issuer-mismatch"
        if item.get("claimed_by") == mine: return "already-claimed-by-this-run"
        if item.get("claimed_by"): return "claimed-by-other"
        item["claimed_by"] = mine
        if _write(api, data, sha, f"Claim #{number} {head[:12]} by run {run}/{attempt}"):
            return "claimed"
        _backoff(api, idx)
    raise LedgerError(f"Expected a ledger claim within {ATTEMPTS} attempts. Found repeated concurrent changes.")


def refresh_issuer(api, number, head, base, run, attempt):
    mine = {"run": str(run), "attempt": str(attempt)}
    for idx in range(ATTEMPTS):
        data, sha = _read(api)
        item = _match(data, number, head, base)
        if not item: return "missing"
        if item.get("claimed_by"): return "claimed"
        if item.get("admitted_by") == mine: return "refreshed"
        item["admitted_by"] = mine
        if _write(api, data, sha, f"Re-issue #{number} {head[:12]} to run {run}/{attempt}"):
            return "refreshed"
        _backoff(api, idx)
    raise LedgerError(f"Expected a ledger update within {ATTEMPTS} attempts. Found repeated concurrent changes.")


def reissue_unmeasured(api, limits, number, head, base, claimed_by, run, attempt, clock=None):
    mine = {"run": str(run), "attempt": str(attempt)}
    for idx in range(ATTEMPTS):
        data, sha = _read(api)
        item = _match(data, number, head, base)
        if not item: return "missing"
        if not isinstance(claimed_by, dict) or not claimed_by or item.get("claimed_by") != claimed_by: return "changed"
        used = item.get("reissues", 0)
        if type(used) is not int or not 0 <= used < MAX_REISSUES: return "exhausted"
        kind = item.get("kind")
        if kind not in VALID_KINDS:
            raise LedgerError(f"Expected kind narrow, wide, trusted-narrow, trusted-wide or trusted-batch. Found {kind!r}.")
        if kind not in BUDGET_FREE_KINDS and not limits: return "over-budget"
        item["reissues"], item["claimed_by"], item["admitted_by"] = used + 1, None, mine
        if _write(api, data, sha, f"Re-issue #{number} {head[:12]} after an unmeasured run ({used + 1} of {MAX_REISSUES})"):
            return "reissued"
        _backoff(api, idx)
    raise LedgerError(f"Expected a ledger update within {ATTEMPTS} attempts. Found repeated concurrent changes.")
