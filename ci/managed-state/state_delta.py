"""Carry an exact main-line ancestor across fully tracked input changes."""

from subprocess import CalledProcessError

from state_snapshot import OID, authoritative_units, git, load, safe_tu
from state_evidence import LIMIT, cached_pairs, header

# Orchestration and publication paths whose edits do not alter compilation inputs.
REPORT_DIRS = ("docs/", "worklist/", "ci/state/", "ci/progress/", "ci/alarms/",
               "ci/nightly/", "ci/landing/", "ci/admission/", "ci/header/", "ci/public-text/",
               "ci/managed-check/tests/", "ci/queue/", ".github/workflows/")
STATE_FLOW = ".github/workflows/state.yml"
TRANSPORT = {"ci/managed-state/state_delta.py", "ci/managed-state/state_fetch.py",
             "ci/managed-state/state_workflow.py", "ci/managed-state/state_transport.py",
             "ci/managed-state/state_origin.py", "ci/managed-state/bundle.sha256",
             "ci/README.md"}
MAX_DIFF_BYTES = 4 * 1024**2
ANCESTOR_LIMIT = 128


def predecessors(root, main):
    return git(root, "rev-list", "--first-parent", "--skip=1", "--max-count",
               str(ANCESTOR_LIMIT), main).decode("ascii").splitlines()


def publication_path(root, parent, main, file, *, transition=None):
    if file == STATE_FLOW:
        return False
    return (file in TRANSPORT or file.startswith(REPORT_DIRS)
            or ("/" not in file and file.endswith(".md")))


def _direct_transition(root, parent, main):
    """Return (changed, old_tus, new_tus, bundle_pair) for one direct diff, or None."""
    data = git(root, "diff-tree", "-r", "--raw", "-z", "--no-commit-id", "--no-renames",
               "--no-ext-diff", parent, main, "--")
    if len(data) > MAX_DIFF_BYTES:
        return None
    parts = data.split(b"\0")
    if parts.pop() != b"" or len(parts) % 2:
        return None
    changed = set()
    for meta, name in zip(parts[::2], parts[1::2], strict=True):
        file = name.decode("utf-8", "strict")
        info = meta.split()
        regular = (len(info) == 5 and info[0] in {b":100644", b":000000"}
                   and info[1] in {b"100644", b"000000"} and info[4] in {b"A", b"D", b"M"})
        if regular and publication_path(root, parent, main, file):
            continue
        # New/deleted paths, configuration, ledgers, and name or mode changes
        # may alter symbolic lookup or introduce an earlier include candidate.
        if (not file.startswith(("src/", "include/")) or len(info) != 5
                or info[:2] != [b":100644", b"100644"] or info[4] != b"M"):
            return None
        changed.add(file.casefold())
    return changed, frozenset(), frozenset(), None


def compose_transition(root, parent, main):
    """Return (changed, old_tus, new_tus, bundle_pair), composing consecutive first-parent steps if needed."""
    direct = _direct_transition(root, parent, main)
    if direct is not None:
        return direct
    try:
        chain = git(root, "rev-list", "--first-parent", "--reverse", "--max-count",
                    str(ANCESTOR_LIMIT + 1), f"{parent}..{main}").decode("ascii").splitlines()
    except (OSError, ValueError, CalledProcessError):
        return None
    if len(chain) < 2 or len(chain) > ANCESTOR_LIMIT:
        return None
    try:
        first_parent = git(root, "rev-parse", chain[0] + "^1").decode("ascii").strip()
    except (OSError, ValueError, CalledProcessError):
        return None
    if first_parent != parent:
        return None
    changed = set()
    prev = parent
    for cur in chain:
        step = _direct_transition(root, prev, cur)
        if step is None:
            return None
        changed |= step[0]
        prev = cur
    return changed, frozenset(), frozenset(), None


def source_changes(root, parent, main):
    """Return the dirty source paths, or None if the transition needs a full rebuild."""
    res = compose_transition(root, parent, main)
    return res[0] if res is not None else None


def unaffected(evidence, changed):
    clean = {}
    for tu, entry in evidence.items():
        row = entry["compiler"]
        if tu.casefold() in changed or (changed and row["status"] != "compiled"):
            continue
        if any(path.casefold() in changed for path, _ in row.get("dependencies", ())):
            continue
        clean[tu] = entry
    return clean


def inherited(root, main, snapshot, *, warn=print):
    if not snapshot or not snapshot.is_file():
        return {}
    try:
        old = load(snapshot, LIMIT)
        parent = old.get("sha", "")
        if not isinstance(parent, str) or not OID.fullmatch(parent) or parent not in predecessors(root, main):
            return {}
        composed = compose_transition(root, parent, main)
        if composed is None:
            return {}
        changed, _, _, _ = composed
        tree = git(root, "rev-parse", parent + "^{tree}").decode().strip()
        units = authoritative_units(root, main)
        if set(old["evidence"]) != set(units):
            return {}
        keys = ("source", "contract")
        requests = [{"tu": name, **{key: old["evidence"][name]["compiler"][key] for key in keys}}
                    for name in units]
        if not all(safe_tu(item["tu"]) for item in requests):
            return {}
        identity = header(parent, tree)
        return unaffected(cached_pairs(old, identity, requests), changed)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, CalledProcessError):
        warn("Previous exact state cannot be reused. A full initial refresh is required.")
        return {}


def merge(required, measured, carried):
    if set(measured) & set(carried) or set(required) != set(measured) | set(carried):
        raise ValueError("The new protected state does not cover each translation unit exactly once.")
    return measured | carried
