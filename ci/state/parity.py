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
    python3 -B ci/state/parity.py compare-nightly --shards DIR --attempt N --checkout DIR
        -> GITHUB_OUTPUT result=equal|differs|inconclusive compared=<n> files=<n>

Every night (no compiler runner): the nightly build (`.github/workflows/nightly.yml`) compiles and judges every
source file of one main commit from nothing. `nightly-run` names the newest such run whose compile shards are still
kept; `compare-nightly` reads their verdicts (each shard's judge.jsonl) and requires each file's verdict to equal
the state branch's record. When the state branch has a state for exactly that commit, every file is compared.
Otherwise the nearest state before and after it are used, and a file is compared with a neighbour only when
nothing that can change its verdict differs between the two commits: its own source, its expected/ record, a file
it includes (the nightly's compile receipt lists them), a file added or removed under src/ or include/ with the
name of one it includes, or anything under GLOBAL_PATHS. A file with a change on both sides is left out that night
and counted. Shards written before the nightly kept percent and proof are compared on verdict, error, verified
object and gate diagnostics only.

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
STATE_HISTORY = 2000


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


def read_nightly(folder, attempt):
    """The verdicts of one nightly compile from its downloaded shards (folders nightly-shard-<i>-a<attempt>, the
    newest attempt of each up to `attempt`): {"sha", "checker", "detail", "results": {tu: judge record},
    "includes": {tu: set of src/ and include/ paths, or None when the file did not compile}}.
    Raises Inconclusive unless every shard of one plan of one commit is there."""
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
    night = {"sha": None, "checker": None, "detail": True, "results": {}, "includes": {}}
    plans, checkers = set(), set()
    for shard, (_, entry) in sorted(chosen.items()):
        try:
            info = json.loads((entry / "shard.json").read_bytes())
            sha, plan = info["sha"], info["shards"]
            if info["shard"] != shard or type(plan) is not int or not 0 < plan <= MAX_SHARDS or not OID.fullmatch(sha):
                raise ValueError("fields")
            log = entry / "judge.jsonl"
            if log.is_symlink() or log.stat().st_size > MAX_JUDGE_LOG:
                raise ValueError("judge log")
            lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise Inconclusive(f"expected a readable record of nightly shard {shard}, found "
                               f"{type(error).__name__}: {error}") from None
        if night["sha"] not in (None, sha):
            raise Inconclusive(f"expected the shards of one commit, found {night['sha']} and {sha}")
        night["sha"] = sha
        plans.add(plan)
        checkers.add(info.get("checker") if isinstance(info.get("checker"), str) else None)
        night["detail"] = night["detail"] and info.get("row_detail") == 1
        for result in lines:
            tu = result.get("tu") if isinstance(result, dict) else None
            if not isinstance(tu, str) or tu in night["results"]:
                raise Inconclusive(f"expected each source file once in the nightly's verdicts, found {tu!r} again")
            night["results"][tu] = result
            night["includes"][tu] = receipt_includes(entry / "obj" / (tu.replace("/", "_") + ".obj.compile.json"), tu)
    if len(plans) != 1 or sorted(chosen) != list(range(next(iter(plans)))):
        raise Inconclusive(f"expected every shard of one nightly plan, found shards {sorted(chosen)} of plans "
                           f"{sorted(plans)}")
    if len(checkers) != 1:
        raise Inconclusive("expected one checker across the nightly's shards, found several")
    checker = checkers.pop()
    night["checker"] = checker if checker and SHA.fullmatch(checker) else None
    return night


def receipt_includes(path, tu):
    """The src/ and include/ files the compile receipt of `tu` lists (the compiler's own include list), or None
    when there is no readable receipt, which is the case for a file that did not compile."""
    try:
        if path.is_symlink() or path.stat().st_size > MAX_RECEIPT:
            return None
        headers = json.loads(path.read_bytes())["headers"]
        if not isinstance(headers, dict):
            return None
    except (OSError, ValueError, KeyError, TypeError):
        return None
    found = set()
    for name in headers:
        match = RECEIPT_PATH.search(name) if isinstance(name, str) else None
        if match:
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
                return True     # this file did not compile: what it would include is unknown
            if status != "M" and PurePosixPath(path).name.casefold() in names:
                return True     # an added or removed file of that name can change which file an #include finds
    return False


def reduced(unit, detail):
    """A unit as the nightly's shards can state it: all of it, or without percent and proof."""
    if detail:
        return unit
    return {"rows": {rva: [value[0], 0] for rva, value in unit["rows"].items()}, "proven": [],
            "verified": unit["verified"], "error": unit["error"], "gate_sha256": unit["gate_sha256"]}


def compare_nightly(folder, attempt, checkout, remote, token, out=print):
    """Returns (result, lines, counts). Raises Inconclusive when nothing can be compared."""
    night = read_nightly(folder, attempt)
    main, detail = night["sha"], night["detail"]
    history = MainHistory(checkout)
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
            if night["checker"] and snapshot["checker"] != night["checker"]:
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
                result, lines, extra = compare_nightly(args.shards, args.attempt, args.checkout, remote, token)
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
