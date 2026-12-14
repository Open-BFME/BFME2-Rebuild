"""Prove that the state kept commit by commit equals a fresh measurement.

    python3 -B ci/state/parity.py target
        -> GITHUB_OUTPUT sha=<main commit the state branch describes>
    python3 -B ci/state/parity.py sample-plan --checkout DIR --main SHA --day YYYY-MM-DD --out plan.json
        -> a one-batch measurement plan holding the night's sample of source files
    python3 -B ci/state/parity.py compare --snapshot full.json --main SHA --tree TREE
    python3 -B ci/state/parity.py compare-sample --shard state-shard-0.json --main SHA
        -> GITHUB_OUTPUT result=equal|differs|inconclusive
    python3 -B ci/state/parity.py nightly-run
        -> GITHUB_OUTPUT found=true|false run_id=<id> attempt=<n> sha=<main commit>
    python3 -B ci/state/parity.py compare-nightly --shards DIR --attempt N --sha SHA --checkout DIR
        -> GITHUB_OUTPUT result=equal|differs|inconclusive compared=<n> files=<n>

Every night (no compiler runner): the nightly build (`.github/workflows/nightly.yml`) compiles and judges every
source file of one main commit from nothing. `nightly-run` names the newest such run whose compile shards are still
kept; `compare-nightly` reads their verdicts (each shard's judge.jsonl) and requires each file's verdict to equal
the state branch's record. When the state branch has a state for exactly that commit, every file is compared.
Otherwise the nearest state before and after it are used, and a file is compared with a neighbour only when
nothing that can change its verdict differs between the two commits: its own source, its expected/ record, a file
it includes (the nightly's compile receipt lists them), a file added or removed under src/ or include/ with the
name of one it includes, or anything under GLOBAL_PATHS. A file with a change on both sides is left out that night
and counted. A file whose receipt cannot be trusted to list what it includes (unreadable, not in the receipt's
form, or empty unless the source is read and holds no preprocessor directive at all) counts as changed by any
change under src/ or include/.

Every shard must describe the commit `nightly-run` selected (--sha) and state the same checker and the same
explicit boolean `row_detail` (true: its rows carry percent and proof; false: verdict, error, verified object and
gate diagnostics only). Shards that disagree, name another commit or carry malformed metadata are refused with an
error, never compared in a weaker way. Shards written before the nightly recorded `row_detail` compare nothing
(inconclusive).

Sample (started by hand): the source files of SHA, sorted, are dealt into SAMPLE_GROUPS groups by
position (file i goes to group i mod SAMPLE_GROUPS); the day's group is the day number
modulo SAMPLE_GROUPS, so the sample spreads over the whole tree. One compiler job measures it (one runner start);
each file's fresh result must equal its record on the state branch.
The full check measures every file with nothing carried over (about 51 runner starts) and is
started by hand. Both use the same tools as every push (`ci/managed-state/`).
The token (READ_TOKEN, contents: read) is removed from the environment at once.
"""
import argparse
from datetime import date
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layout import PREFIX, Refused, differences, join, normalized, split, unit_from  # noqa: E402
from state_snapshot import OID, SHA, authoritative_units, compact, unit_status  # noqa: E402
import store  # noqa: E402

SAMPLE_GROUPS = 102  # 3,253 files -> 31 or 32 a sample, one compiler job of at most 32
NIGHTLY_WORKFLOW = "nightly.yml"
SHARD_NAME = re.compile(r"nightly-shard-(0|[1-9][0-9]*)-a([1-9][0-9]*)")
MAX_SHARDS = 256
MAX_JUDGE_LOG = 64 * 1024**2
MAX_RECEIPT = 4 * 1024**2
# Paths that can change every file's verdict: the ledgers, the judge, the compare engine and the original program.
GLOBAL_PATHS = ("config/", "tools/judge/", "ci/managed-check/", "ci/managed-nt2/", "baseline/")
RECEIPT_PATH = re.compile(r"/batch-[0-9]+/((?:src|include)/[^\\]+)\Z")
BATCH_SEGMENT = re.compile(r"batch-[0-9]+\Z", re.IGNORECASE)
STATE_HISTORY = 2000


def _no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _strict_json_loads(raw):
    return json.loads(raw, object_pairs_hook=_no_duplicate_keys)


def open_state(folder, remote, token):
    git = store.Git(Path(folder) / "state.git", remote, token)
    tip = store.remote_tip(git)
    store.fetch(git, tip)
    return git, tip


def target(remote, token):
    with tempfile.TemporaryDirectory() as folder:
        git, tip = open_state(folder, remote, token)
        if not tip:
            raise Refused("parity target: expected a state branch, found none; publish one state first")
        return store.published_main(git, tip)


def sample(units, day):
    group = date.fromisoformat(day).toordinal() % SAMPLE_GROUPS
    return units[group::SAMPLE_GROUPS]


def sample_plan(checkout, main, day, checker):
    if not OID.fullmatch(main):
        raise Refused(f"sample plan: expected a 40-hex main commit, found {main!r}")
    units = authoritative_units(Path(checkout), main)
    picked = sample(units, day)
    if not picked:
        raise Refused(f"sample plan: expected source files on {main}, found none")
    return {"schema": 1, "main": main, "checker": checker, "batches": [picked]}


def compare(snapshot_path, main, tree, remote, token, out=print):
    full = normalized(json.loads(Path(snapshot_path).read_bytes()))
    if full["sha"] != main:
        raise Refused(f"parity: expected a full measurement of {main}, found one of {full['sha']}")
    with tempfile.TemporaryDirectory() as folder:
        git, _ = open_state(folder, remote, token)
        commit = store.find_state(git, main)
        if not commit:
            out(f"Inconclusive: the state branch has no state for main {main} to compare with.")
            return "inconclusive", []
        incremental = normalized(join(store.reader(git, commit)))
        lines = differences(full, incremental)
        # Byte check of the published files themselves, not only the parsed values.
        expected_files = split(full, tree)
        read = store.reader(git, commit)
        for path in ("index.json",) + tuple(sorted(p for p in expected_files if p.startswith("files/"))):
            if read(path) != expected_files[path]:
                lines.append(f"{path}: expected the full-recompute bytes, found different bytes on state {commit}")
                if len(lines) > 25:
                    break
        if lines:
            out(f"DIFFERS: full recompute of {main} vs state {commit}:")
            for line in lines:
                out("  " + line)
            return "differs", lines
        out(f"Equal: full recompute of {main} equals state {commit} byte for byte "
            f"({len(full['tus'])} files).")
        return "equal", []


def compare_sample(shard_path, main, remote, token, out=print):
    shard = json.loads(Path(shard_path).read_bytes())
    if shard.get("main") != main or not isinstance(shard.get("units"), dict) or not shard["units"]:
        raise Refused(f"sample: expected a measurement of {main} with source files, "
                      f"found main {shard.get('main')!r} with {len(shard.get('units') or {})} files")
    fresh = {tu: unit_status(unit) for tu, unit in shard["units"].items()}
    with tempfile.TemporaryDirectory() as folder:
        git, _ = open_state(folder, remote, token)
        commit = store.find_state(git, main)
        if not commit:
            out(f"Inconclusive: the state branch has no state for main {main} to compare with.")
            return "inconclusive", []
        read = store.reader(git, commit)
        index = json.loads(read("index.json"))
        if index.get("checker") != shard.get("checker"):
            out(f"Inconclusive: the state of {main} was measured with checker {index.get('checker')}, "
                f"this sample with {shard.get('checker')}.")
            return "inconclusive", []
        kept = {}
        for tu in fresh:
            if tu not in index["files"]:
                kept[tu] = None
                continue
            kept[tu] = unit_from(json.loads(read(PREFIX + tu + ".json")))
        wanted = {"schema": 1, "sha": main, "checker": shard["checker"], "tus": fresh}
        found = {"schema": 1, "sha": main, "checker": shard["checker"],
                 "tus": {tu: unit for tu, unit in kept.items() if unit is not None}}
        lines = differences(wanted, found)
        if lines:
            out(f"DIFFERS: fresh measurement of {len(fresh)} sampled files of {main} vs state {commit}:")
            for line in lines:
                out("  " + line)
            return "differs", lines
        out(f"Equal: {len(fresh)} sampled files of {main} measured afresh equal their records on state {commit}.")
        return "equal", []


# What every preprocessor directive starts with: #, its digraph and its trigraph. A source without any of them
# includes nothing, however a directive's name is spelled or split over lines.
DIRECTIVE_MARKS = (b"#", b"%:", b"??=")


class Inconclusive(Exception):
    """Nothing can be compared tonight; the published state is neither confirmed nor contradicted."""


def api_get(repository, path, token):
    request = urllib.request.Request(f"https://api.github.com/repos/{repository}/{path}", headers={
        "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "bfme2-state-parity", **({"Authorization": "Bearer " + token} if token else {})})
    with urllib.request.urlopen(request, timeout=60) as reply:
        return json.loads(reply.read(8 * 1024**2))


def nightly_run(get):
    """The newest completed nightly run on main that still keeps compile shards: {run_id, attempt, sha}, or None.
    `get(path)` returns the parsed GitHub API reply for a repository path."""
    runs = get(f"actions/workflows/{NIGHTLY_WORKFLOW}/runs?branch=main&status=completed&per_page=30")
    for run in runs.get("workflow_runs") or []:
        sha, run_id, attempt = run.get("head_sha"), run.get("id"), run.get("run_attempt")
        if (type(run_id) is not int or type(attempt) is not int or not isinstance(sha, str) or not OID.fullmatch(sha)
                or run.get("head_branch") != "main" or run.get("event") not in ("schedule", "workflow_dispatch")):
            continue
        for page in range(1, 11):
            found = get(f"actions/runs/{run_id}/artifacts?per_page=100&page={page}").get("artifacts") or []
            for artifact in found:
                match = SHARD_NAME.fullmatch(str(artifact.get("name")))
                if match and artifact.get("expired") is False and int(match.group(2)) <= attempt:
                    return {"run_id": run_id, "attempt": attempt, "sha": sha}
            if len(found) < 100:
                break
    return None


def read_nightly(folder, attempt, expected, source=None):
    """The verdicts of one nightly compile from its downloaded shards (folders nightly-shard-<i>-a<attempt>, the
    newest attempt of each up to `attempt`): {"sha", "checker", "detail", "results": {tu: judge record},
    "includes": {tu: set of src/ and include/ paths, or None when they are not known}}.
    `expected` is the commit the selected nightly run compiled; `source(tu)` returns that commit's bytes of a
    source file, or None (see receipt_includes).
    Raises Inconclusive unless every shard of one plan is there, and Refused when a shard names another commit
    than `expected` or the shards do not all state one checker and one explicit boolean row_detail."""
    if not isinstance(expected, str) or not OID.fullmatch(expected):
        raise Refused(f"nightly parity: expected the 40-hex commit of the selected nightly run, found {expected!r}")
    chosen = {}
    for entry in sorted(Path(folder).iterdir()) if Path(folder).is_dir() else []:
        match = SHARD_NAME.fullmatch(entry.name)
        if not match or entry.is_symlink() or not entry.is_dir():
            continue
        shard, tried = int(match.group(1)), int(match.group(2))
        if tried <= attempt and (shard not in chosen or tried > chosen[shard][0]):
            chosen[shard] = (tried, entry)
    if not chosen:
        raise Inconclusive("expected the nightly's compile shards, found none")
    night = {"sha": expected, "checker": None, "detail": None, "results": {}, "includes": {}}
    plans, metadata = set(), {}
    for shard, (_, entry) in sorted(chosen.items()):
        try:
            info = _strict_json_loads((entry / "shard.json").read_bytes())
            sha, plan = info["sha"], info["shards"]
            if info["shard"] != shard or type(plan) is not int or not 0 < plan <= MAX_SHARDS or not OID.fullmatch(sha):
                raise ValueError("fields")
            log = entry / "judge.jsonl"
            if log.is_symlink() or log.stat().st_size > MAX_JUDGE_LOG:
                raise ValueError("judge log")
            lines = [_strict_json_loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise Inconclusive(f"expected a readable record of nightly shard {shard}, found "
                               f"{type(error).__name__}: {error}") from None
        if sha != expected:
            raise Refused(f"nightly parity: expected every shard to record the selected nightly run's commit "
                          f"{expected}, found {sha} in shard {shard}")
        plans.add(plan)
        metadata[shard] = (info.get("row_detail", MISSING), info.get("checker", MISSING))
        for result in lines:
            tu = result.get("tu") if isinstance(result, dict) else None
            if not isinstance(tu, str) or tu in night["results"]:
                raise Inconclusive(f"expected each source file once in the nightly's verdicts, found {tu!r} again")
            night["results"][tu] = result
            night["includes"][tu] = receipt_includes(entry / "obj" / (tu.replace("/", "_") + ".obj.compile.json"), tu,
                                                     source)
    if len(plans) != 1 or sorted(chosen) != list(range(next(iter(plans)))):
        raise Inconclusive(f"expected every shard of one nightly plan, found shards {sorted(chosen)} of plans "
                           f"{sorted(plans)}")
    night["detail"], night["checker"] = shard_metadata(metadata)
    return night


MISSING = object()


def shard_metadata(metadata):
    """(row_detail, checker) that every shard states, from {shard: (row_detail, checker)} as read (MISSING for an
    absent key). The comparison is only as strong as these two values, so they are never guessed and never taken
    from some of the shards: anything but one explicit boolean and one checker hash across all shards is Refused.
    Shards that all predate both keys compare nothing (Inconclusive)."""
    if all(detail is MISSING and checker is MISSING for detail, checker in metadata.values()):
        raise Inconclusive("expected shards that record row_detail and the checker, found shards written before "
                           "the nightly kept them")
    for shard, (detail, checker) in sorted(metadata.items()):
        if type(detail) is not bool:
            found = "none" if detail is MISSING else repr(detail)[:40]
            raise Refused(f"nightly parity: expected an explicit boolean row_detail in every shard, found {found} "
                          f"in shard {shard}")
        if not isinstance(checker, str) or not SHA.fullmatch(checker):
            found = "none" if checker is MISSING else repr(checker)[:80]
            raise Refused(f"nightly parity: expected the checker's hash in every shard, found {found} in shard "
                          f"{shard}")
    details = {detail for detail, _ in metadata.values()}
    checkers = {checker for _, checker in metadata.values()}
    if len(details) != 1:
        raise Refused("nightly parity: expected one row_detail across the nightly's shards, found true in shards "
                      f"{sorted(s for s, (d, _) in metadata.items() if d)} and false in shards "
                      f"{sorted(s for s, (d, _) in metadata.items() if not d)}")
    if len(checkers) != 1:
        raise Refused(f"nightly parity: expected one checker across the nightly's shards, found {sorted(checkers)}")
    return details.pop(), checkers.pop()


def receipt_includes(path, tu, source=None):
    """The src/ and include/ files the compile receipt of `tu` lists (the compiler's own include list), or None
    when they are not known; a file with None counts as changed by any change under src/ or include/ (affected).

    Not known: no readable receipt (the case for a file that did not compile); "headers" that is not a mapping of
    file name to hash, or a list of file names, with every name and hash a non-empty string; and an empty
    "headers" unless the source of `tu` is shown to include nothing: it holds no preprocessor directive at all
    (DIRECTIVE_MARKS). `source(tu)` returns the bytes of that source at the nightly's commit, or None when they
    cannot be read; without them an empty list proves nothing."""
    try:
        if path.is_symlink() or path.stat().st_size > MAX_RECEIPT:
            return None
        payload = _strict_json_loads(path.read_bytes())
        if not isinstance(payload, dict):
            return None
        headers = payload["headers"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if isinstance(headers, dict):
        names, hashes = list(headers), list(headers.values())
    elif isinstance(headers, list):
        names, hashes = headers, []
    else:
        return None
    def _valid_posix_path(item):
        if not isinstance(item, str) or not item or item != item.strip() or not item.startswith("/"):
            return False
        if "\\" in item or "//" in item or item.endswith("/"):
            return False
        if not all(0x20 <= ord(ch) <= 0x7E for ch in item):
            return False
        return not any(part in ("", ".", "..") for part in item.split("/")[1:])

    if not all(_valid_posix_path(item) for item in names):
        return None
    if not all(isinstance(h, str) and SHA.fullmatch(h) for h in hashes):
        return None
    if not names:
        text = source(tu) if source else None
        if not isinstance(text, bytes) or any(mark in text for mark in DIRECTIVE_MARKS):
            return None
        return set()
    found = set()
    for name in names:
        parts = name.split("/")[1:]
        batches = [i for i, part in enumerate(parts) if BATCH_SEGMENT.fullmatch(part)]
        if batches:
            if len(batches) != 1:
                return None
            match = RECEIPT_PATH.search(name)
            if not match:
                return None
            found.add(match.group(1))
    return found


class MainHistory:
    """Read-only questions to a checkout of main that has the commits (file contents are not needed)."""

    def __init__(self, checkout):
        self.checkout = str(Path(checkout))
        self.env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C", "LC_ALL": "C",
                    "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                    "GIT_NO_LAZY_FETCH": "1"}

    def run(self, *args):
        return subprocess.run(["git", "-C", self.checkout, *args], capture_output=True, timeout=300, env=self.env,
                              check=False)

    def has(self, commit):
        return self.run("cat-file", "-e", commit + "^{commit}").returncode == 0

    def is_ancestor(self, older, newer):
        """True or False when both commits are here, None when the question cannot be answered."""
        code = self.run("merge-base", "--is-ancestor", older, newer).returncode
        return {0: True, 1: False}.get(code)

    def source(self, commit, path):
        """The bytes of `path` at `commit`, or None when this checkout does not hold them (it never fetches)."""
        done = self.run("cat-file", "blob", f"{commit}:{path}")
        return None if done.returncode else done.stdout

    def changes(self, a, b):
        """[(status letter, path)] between two commits, renames shown as a removal and an addition; None when
        the trees cannot be read."""
        done = self.run("diff", "--name-status", "--no-renames", "-z", a, b, "--")
        if done.returncode:
            return None
        parts = done.stdout.decode("utf-8", "surrogateescape").split("\0")
        return [(parts[i][:1], parts[i + 1]) for i in range(0, len(parts) - 1, 2)]


def neighbours(states, main, history):
    """The state commits to compare a nightly of `main` with: (after, before), each (state commit, its main) or
    None. `states` is the state branch newest first. An exact state is both. Otherwise `after` is the oldest
    state of a commit that contains `main`, `before` the newest state of a commit `main` contains."""
    after = None
    for commit, described in states:
        if described == main:
            return (commit, described), (commit, described)
        if not OID.fullmatch(described):
            continue
        if history.is_ancestor(main, described):
            after = (commit, described)
        elif history.is_ancestor(described, main):
            return after, (commit, described)
    return after, None


def affected(changes, tu, includes):
    """Whether a list of changed paths can change the verdict of `tu`, whose compile read `includes`."""
    own = {tu, "expected/" + tu[len("src/"):] + ".json"} | (includes or set())
    names = {PurePosixPath(path).name.casefold() for path in own}
    for status, path in changes:
        if path.startswith(GLOBAL_PATHS) or path in own:
            return True
        if path.startswith(("src/", "include/")):
            if includes is None:
                return True     # what this file includes is not known (it did not compile, or no trusted receipt)
            if status != "M" and PurePosixPath(path).name.casefold() in names:
                return True     # an added or removed file of that name can change which file an #include finds
    return False


def reduced(unit, detail):
    """A unit as the nightly's shards can state it: all of it, or without percent and proof."""
    if detail:
        return unit
    return {"rows": {rva: [value[0], 0] for rva, value in unit["rows"].items()}, "proven": [],
            "verified": unit["verified"], "error": unit["error"], "gate_sha256": unit["gate_sha256"]}


def compare_nightly(folder, attempt, checkout, remote, token, out=print, *, sha):
    """Returns (result, lines, counts). `sha` is the commit the selected nightly run compiled. Raises Inconclusive
    when nothing can be compared and Refused when the shards are not that run's or disagree on what they carry."""
    history = MainHistory(checkout)
    night = read_nightly(folder, attempt, sha, lambda tu: history.source(sha, tu))
    main, detail = night["sha"], night["detail"]
    with tempfile.TemporaryDirectory() as work:
        git, tip = open_state(work, remote, token)
        if not tip:
            raise Inconclusive("expected a state branch to compare with, found none")
        listed = git.value("log", f"--max-count={STATE_HISTORY}", "--format=%H %s", store.BRANCH).splitlines()
        states = [(commit, subject[len(store.SUBJECT):]) for commit, _, subject in
                  (line.partition(" ") for line in listed) if subject.startswith(store.SUBJECT)]
        exact = [state for state in states if state[1] == main]
        if exact:
            after = before = exact[0]
        elif history.has(main):
            after, before = neighbours(states, main, history)
        else:
            after = before = None
        sides = []
        for side in dict.fromkeys(x for x in (after, before) if x):
            commit, described = side
            changes = [] if described == main else history.changes(main, described)
            if changes is None:
                continue
            snapshot = join(store.reader(git, commit))
            if snapshot["checker"] != night["checker"]:
                out(f"State {commit} (main {described}) was measured with checker {snapshot['checker']}, the "
                    f"nightly with {night['checker']}: not compared with it.")
                continue
            sides.append((commit, described, changes, snapshot["tus"]))
    if not sides:
        raise Inconclusive(f"expected a state of main {main} or of a neighbouring commit to compare the nightly "
                           "with, found none that can be compared")
    units = sorted(night["results"])
    fresh = compact({"binding": {}, "results": [night["results"][tu] for tu in units]}, units)
    wanted, found, used = {}, {}, {commit: 0 for commit, _, _, _ in sides}
    left_out = nightly_only = 0
    for tu in sorted(set(units).union(*(tus for _, _, _, tus in sides))):
        side = next((s for s in sides if not affected(s[2], tu, night["includes"].get(tu))), None)
        if side is None:
            left_out += 1
            continue
        commit, _, _, tus = side
        if tu not in tus:
            nightly_only += tu in fresh     # a source file without an expected/ record has no state
            continue
        used[commit] += 1
        found[tu] = reduced(tus[tu], detail)
        if tu in fresh:
            wanted[tu] = reduced(fresh[tu], detail)
    counts = {"compared": len(found), "files": len(found) + left_out, "left_out": left_out,
              "nightly_only": nightly_only, "exact": len(sides) == 1 and sides[0][1] == main, "detail": detail}
    if not found:
        raise Inconclusive(f"expected at least one file of nightly {main} comparable with the state branch, found "
                           f"none ({left_out} changed on both sides)")
    frame = {"schema": 1, "sha": main, "checker": ""}
    lines = differences(dict(frame, tus=wanted), dict(frame, tus=found))
    against = "; ".join(f"{used[commit]} with state {commit} of main {described}"
                        for commit, described, _, _ in sides if used[commit])
    scope = ("verdict, percent, proof, verified object, error and gate diagnostics" if detail
             else "verdict, verified object, error and gate diagnostics (these shards carry no percent or proof)")
    if lines:
        out(f"DIFFERS: the nightly's fresh verdicts of main {main} vs the state branch ({against}):")
        for line in lines:
            out("  " + line)
        return "differs", lines, counts
    out(f"Equal: {counts['compared']} of {counts['files']} files of nightly {main}, judged from nothing, equal "
        f"their state records in {scope}: {against}. {left_out} left out (changed on both sides), "
        f"{nightly_only} source files have no state record.")
    return "equal", [], counts


def pin_checker(checkout):
    sys.path.insert(0, str(Path(checkout).resolve() / "ci/managed-check"))
    from common import PIN  # noqa: E402  (the checked-out commit's own comparison tools)
    return PIN["checker"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["target", "sample-plan", "compare", "compare-sample", "nightly-run",
                                         "compare-nightly"])
    parser.add_argument("--shards")
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--sha", default="", help="compare-nightly: the commit the selected nightly run compiled")
    parser.add_argument("--snapshot")
    parser.add_argument("--shard")
    parser.add_argument("--main")
    parser.add_argument("--tree")
    parser.add_argument("--checkout", default=".")
    parser.add_argument("--day")
    parser.add_argument("--out")
    parser.add_argument("--remote")
    parser.add_argument("--report", default="")
    args = parser.parse_args()
    token = os.environ.pop("READ_TOKEN", "")
    remote = args.remote or f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', '')}.git"
    output = os.environ.get("GITHUB_OUTPUT", os.devnull)
    try:
        if args.mode == "target":
            sha = target(remote, token)
            print(f"Parity target: main {sha}, the commit the state branch describes now.")
            with open(output, "a") as stream:
                stream.write(f"sha={sha}\n")
            return 0
        if args.mode == "sample-plan":
            plan = sample_plan(args.checkout, args.main, args.day, pin_checker(args.checkout))
            Path(args.out).write_text(json.dumps(plan, sort_keys=True, separators=(",", ":")) + "\n")
            print(f"Sample for {args.day}: {len(plan['batches'][0])} source files of {args.main}, "
                  f"group {date.fromisoformat(args.day).toordinal() % SAMPLE_GROUPS} of {SAMPLE_GROUPS}.")
            return 0
        if args.mode == "nightly-run":
            repository = os.environ.get("GITHUB_REPOSITORY", "")
            run = nightly_run(lambda path: api_get(repository, path, token))
            with open(output, "a") as stream:
                stream.write("found=true\n" if run else "found=false\n")
                for key, value in (run or {}).items():
                    stream.write(f"{key}={value}\n")
            print(f"Nightly run {run['run_id']} (attempt {run['attempt']}) compiled main {run['sha']} from nothing."
                  if run else "No completed nightly run on main still keeps its compile shards.")
            return 0
        extra = {}
        if args.mode == "compare":
            result, lines = compare(args.snapshot, args.main, args.tree, remote, token)
        elif args.mode == "compare-nightly":
            try:
                result, lines, extra = compare_nightly(args.shards, args.attempt, args.checkout, remote, token,
                                                       sha=args.sha)
            except Inconclusive as reason:
                print(f"Inconclusive: {reason}.")
                result, lines = "inconclusive", []
        else:
            result, lines = compare_sample(args.shard, args.main, remote, token)
    except (Refused, ValueError, OSError) as error:
        print(f"::error::{error}")
        return 1
    with open(output, "a") as stream:
        stream.write(f"result={result}\n")
        for key in ("compared", "files"):
            if key in extra:
                stream.write(f"{key}={extra[key]}\n")
    if args.report:
        Path(args.report).write_text("\n".join(lines) + "\n")
    return 1 if result == "differs" else 0


if __name__ == "__main__":
    sys.exit(main())
