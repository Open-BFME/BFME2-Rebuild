"""Maintainer two-tree check for a header change wider than the Boat cap (every authoritative unit, both sides).

  python3 -B tools/local_check/verify_full_tree_split.py pins    --base SHA --head SHA [--expect-units N]
  python3 -B tools/local_check/verify_full_tree_split.py capture --side base|head --sha SHA --out DIR
                                                                 [--baseline BASE_DIR] [--keep-objects]
  python3 -B tools/local_check/verify_full_tree_split.py verify  --base-dir DIR --head-dir DIR [--expect-units N]
  python3 -B tools/local_check/verify_full_tree_split.py run     --base SHA --head SHA --out DIR [--expect-units N]

A header that more than 512 units include (Common/GameType.h has about 1,800) cannot go through the hosted wide
lane, so a maintainer lands it on this check's evidence instead. It compiles and judges every unit of the
authoritative state roster on both commits with the sealed engine and refuses unless no unit loses anything.

What makes it different from running the nightly compile twice:

* Each side is pinned to the exact commit it names, and both sides to one checker: the checker inputs
  (tools/judge, tools/gates/cpp.py, ci/managed-check, ci/managed-nt2) must be the same trees on both commits, and
  the engine that judges must report the approved checker digest (common.PIN["checker"], which is
  checker_identity.verdict_digest of tools/judge).
* The roster is ci/managed-state/state_snapshot.authoritative_units on each commit: exactly the same keys on both
  sides, and by default exactly 3,241 of them. The nightly compile (ci/nightly/plan_shards.source_files) also
  compiles src/Code/Libraries/Source/WWVegas/WWLib/TARGA.CPP; the state roster leaves it out because its
  extension is upper case, so that unit is nightly-only and is not compared here. `pins` lists such units.
* A batch result is kept whole. ci/nightly/compile_main.py keeps only a projection of each result in
  judge.jsonl (a few fields per row, no rejected extras, no blockers), and compare.measure_batch resolves
  select-any extras inside its batch of 8 files, so a provider that lands in another batch looks missing. Here
  each batch is measured without that resolution (compare._measure_fast under compare._with_asm_allowance, the
  calls compare.measure_batch makes before it resolves), the unprojected results go to raw.jsonl, and the
  select-any extras are resolved once over the whole side (compare.resolve_extras, so the engine's
  emission_policy.resolve_batch_extras: one pass that fixes the provider set from the units verified at its
  start). The compiled objects stay on disk for that pass and for compare.attach_blockers, after which
  compare.index and compare.reduction compare the two complete sides key by key, exactly as the Boat check does
  for its own units.

The check fails on any refusal rule from compare.reduction, on any lost MATCH credit, lost proof, lost object
verification, new compiler error or new source gate, and on any difference in pins or rosters. `capture` needs
the sealed compiler image (the Boat runner: Linux with the compiler service); `pins` and `verify` run anywhere.
Every function used from ci/ is imported, never copied, and nothing under ci/ is changed.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CI_PATHS = (REPO_ROOT / "ci" / "managed-check", REPO_ROOT / "ci" / "managed-nt2",
            REPO_ROOT / "ci" / "managed-state", REPO_ROOT / "tools" / "judge")
EXPECTED_UNITS = 3241
BATCH = 8
CHECKER_TREES = ("tools/judge", "tools/gates/cpp.py", "ci/managed-check", "ci/managed-nt2")
FAILING_COUNTS = ("lost_credit", "lost_proof", "lost_verified", "new_compiler_errors", "new_source_gates")


class HarnessError(Exception):
    """A pin, roster or capture problem: the two sides cannot be compared."""


def ci_modules():
    for path in reversed(CI_PATHS):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    import compare
    import state_snapshot
    return compare, state_snapshot


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True).stdout.decode()


def full_commit(repo, name):
    try:
        sha = git(repo, "rev-parse", "--verify", name + "^{commit}").strip()
    except subprocess.CalledProcessError as error:
        raise HarnessError(f"{name} is not a commit") from error
    if len(sha) != 40:
        raise HarnessError(f"{name} did not resolve to a full commit")
    return sha


def checker_trees(repo, sha):
    trees = {}
    for path in CHECKER_TREES:
        try:
            trees[path] = git(repo, "rev-parse", "--verify", f"{sha}:{path}").strip()
        except subprocess.CalledProcessError as error:
            raise HarnessError(f"{sha} has no {path}") from error
    return trees


def roster_digest(units):
    return hashlib.sha256(("\n".join(units) + "\n").encode()).hexdigest()


def nightly_only(repo, sha, units):
    """Units the nightly compile takes (src/**/*.c, *.cpp in any case) that the state roster leaves out."""
    listed = git(repo, "ls-tree", "-r", "--name-only", sha, "--", "src").splitlines()
    return sorted(set(p for p in listed if p.lower().endswith((".cpp", ".c"))) - set(units))


def side_roster(repo, sha, expect, state_snapshot):
    units = state_snapshot.authoritative_units(repo, sha)
    if expect is not None and len(units) != expect:
        raise HarnessError(f"{sha[:12]} has {len(units)} authoritative units, expected {expect}")
    return units


def pins(repo, base, head, expect=EXPECTED_UNITS):
    """Pin both sides to full commits, one checker and the same complete roster."""
    _compare, state_snapshot = ci_modules()
    from common import PIN
    from checker_identity import verdict_digest
    base, head = full_commit(repo, base), full_commit(repo, head)
    trees = {side: checker_trees(repo, sha) for side, sha in (("base", base), ("head", head))}
    if trees["base"] != trees["head"]:
        changed = sorted(p for p in CHECKER_TREES if trees["base"][p] != trees["head"][p])
        raise HarnessError("the checker differs between the two sides: " + ", ".join(changed))
    checker = verdict_digest(REPO_ROOT / "tools" / "judge")
    if checker != PIN["checker"]:
        raise HarnessError(f"this checkout's checker {checker} is not the approved {PIN['checker']}")
    rosters = {side: side_roster(repo, sha, expect, state_snapshot) for side, sha in (("base", base), ("head", head))}
    if rosters["base"] != rosters["head"]:
        raise HarnessError("the two sides have different authoritative rosters: "
                           + ", ".join(sorted(set(rosters["base"]) ^ set(rosters["head"]))[:8]))
    return {"base": base, "head": head, "checker": checker, "checker_trees": trees["base"],
            "units": len(rosters["base"]), "roster_sha256": roster_digest(rosters["base"]),
            "nightly_only": nightly_only(repo, head, rosters["head"]), "roster": rosters["base"]}


# ---------------------------------------------------------------------------
# One complete side


def complete_side(batches, roster):
    """Join unprojected batch results into one table keyed exactly by `roster`, in roster order."""
    table = {}
    for number, results in batches:
        for tu, result in results.items():
            if tu in table:
                raise HarnessError(f"{tu} has a result in more than one batch (batch {number})")
            table[tu] = result
    missing, extra = set(roster) - set(table), set(table) - set(roster)
    if missing or extra:
        raise HarnessError(f"the batches cover {len(table)} units, not the roster's {len(roster)}: "
                           f"missing {sorted(missing)[:5]}, extra {sorted(extra)[:5]}")
    return {tu: table[tu] for tu in roster}


def resolve_side(judge, table):
    """Resolve select-any extras once over the complete side (no state providers: every unit is present)."""
    compare, _ = ci_modules()
    compare.resolve_extras(judge, {}, table)
    return table


def attach_side(judge, side_dir, table, baseline=None):
    """compare.main's calls: base without symbol labels, head with labels filtered against the base."""
    compare, _ = ci_modules()
    if baseline is None:
        compare.attach_blockers(judge, Path(side_dir), table, include_symbols=False)
    else:
        compare.attach_blockers(judge, Path(side_dir), table, baseline=baseline, include_symbols=True)
    return table


def compare_sides(base_table, head_table, roster=None):
    """compare.index and compare.reduction over two complete sides with identical keys."""
    compare, _ = ci_modules()
    if list(base_table) != list(head_table):
        raise HarnessError("the two sides do not have identical unit keys")
    if roster is not None and list(base_table) != list(roster):
        raise HarnessError("the sides' unit keys are not the pinned roster")
    old, new = compare.index(base_table), compare.index(head_table)
    counts, rules, hints = compare.reduction(old, new)
    base_errors = sorted(tu for tu, item in old.items() if item["error"])
    head_errors = sorted(tu for tu, item in new.items() if item["error"])
    failures = sorted(rules) + [f"{key}={counts[key]}" for key in FAILING_COUNTS if counts[key]]
    if base_errors:
        failures.append(f"base_compiler_errors={len(base_errors)}")
    if head_errors:
        failures.append(f"head_compiler_errors={len(head_errors)}")
    return {"ok": not failures, "failures": failures, "counts": counts, "rules": sorted(rules),
            "hints": hints[:200], "units": len(old), "base_errors": base_errors, "head_errors": head_errors,
            "verified": {"base": sum(item["verified"] for item in old.values()),
                         "head": sum(item["verified"] for item in new.values())}}


# ---------------------------------------------------------------------------
# Files


def _plain(value):
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (set, frozenset, tuple)):
        return sorted(value) if isinstance(value, (set, frozenset)) else list(value)
    raise TypeError(f"cannot record a {type(value).__name__} in a judge result")


def write_json(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, default=_plain) + "\n")


def read_side(directory, expect=None):
    directory = Path(directory)
    side = json.loads((directory / "side.json").read_text())
    table = json.loads((directory / "table.json").read_text())
    if list(table) != side["roster"] or roster_digest(side["roster"]) != side["roster_sha256"]:
        raise HarnessError(f"{directory}: the table does not cover its recorded roster")
    if expect is not None and len(table) != expect:
        raise HarnessError(f"{directory}: {len(table)} units, expected {expect}")
    return side, table


def verify(base_dir, head_dir, expect=EXPECTED_UNITS):
    ci_modules()
    from common import PIN
    base_side, base_table = read_side(base_dir, expect)
    head_side, head_table = read_side(head_dir, expect)
    for side in (base_side, head_side):
        if side["checker"] != PIN["checker"]:
            raise HarnessError(f"the {side['side']} side was judged by checker {side['checker']}, not {PIN['checker']}")
    if base_side["checker_trees"] != head_side["checker_trees"]:
        raise HarnessError("the two sides were judged with different checker trees")
    if base_side["roster"] != head_side["roster"]:
        raise HarnessError("the two sides have different authoritative rosters")
    if head_side.get("baseline_sha") != base_side["sha"]:
        raise HarnessError("the head side's symbol labels were not filtered against this base side")
    result = compare_sides(base_table, head_table, base_side["roster"])
    result.update(base=base_side["sha"], head=head_side["sha"], checker=PIN["checker"],
                  roster_sha256=base_side["roster_sha256"])
    return result


# ---------------------------------------------------------------------------
# Capture (sealed compiler image only)


def capture(repo, side, sha, out, *, baseline_dir=None, keep_objects=False, expect=EXPECTED_UNITS):
    """Compile and judge the complete roster of `sha` with the sealed engine; write raw.jsonl and table.json."""
    compare, state_snapshot = ci_modules()
    from common import PIN, shard_repository
    from gitrepo import Git
    import measure as measure_mod
    sys.path.insert(0, str(REPO_ROOT / "ci" / "nightly"))
    import compile_main
    if os.name != "posix" or not measure_mod.SEALED.is_dir():
        raise HarnessError("capture needs the sealed compiler image (run it on the Boat runner)")
    repo, out = Path(repo).resolve(), Path(out)
    sha = full_commit(repo, sha)
    roster = side_roster(repo, sha, expect, state_snapshot)
    baseline = None
    baseline_sha = None
    if baseline_dir is not None:
        base_side, baseline = read_side(baseline_dir, expect)
        if base_side["roster"] != roster:
            raise HarnessError("the baseline side has a different roster")
        baseline_sha = base_side["sha"]
    out.mkdir(parents=True, exist_ok=True)
    objects = out / "obj"
    objects.mkdir(exist_ok=True)
    tools = measure_mod.audit(PIN)
    retail = (repo / "baseline/game.dat").resolve(strict=True)
    measure_mod.pin(retail, PIN["baseline_sha256"])
    compile_main.memoize_projection(measure_mod, compare)
    batches = []
    with tempfile.TemporaryDirectory(prefix=f"bfme-split-{side}-") as name, open(out / "raw.jsonl", "w") as raw:
        work = Path(name)
        checkout = Git(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").strip())
        source = shard_repository(Git, work / "source.git", sha, measure_mod.CONFIG)
        (source.path / "objects/info/alternates").write_text(str((checkout.path / "objects").resolve(strict=True)) + "\n")
        source.run("update-ref", "refs/heads/main", sha)
        judge = compare.protected_judge(work / "home", tools, retail)
        judge.BARE = source.path
        compile_main.share_config(measure_mod, judge, work / "config-once", measure_mod.CONFIG)
        if judge.checker_hash() != PIN["checker"]:
            raise HarnessError("the engine does not report the approved checker")
        commands = compare.native_commands(source, judge, sha, roster, tools)
        for begin in range(0, len(commands), BATCH):
            batch = commands[begin:begin + BATCH]
            names = [command["tu"] for command in batch]
            plan = dict(PIN, historical_base=sha, historical_head=sha, request_paths=names,
                        compile={"head": batch}, changed_paths=[])
            job = work / f"batch-{begin}"
            with compare._with_asm_allowance(source, sha):
                results = compare._measure_fast(source, judge, "head", plan, tools, job)
            if list(results) != names:
                raise HarnessError(f"batch {begin // BATCH}: {len(results)} results for {len(names)} units")
            for tu in names:
                obj = job / "obj" / (tu.replace("/", "_") + ".obj")
                for suffix in (".obj", ".obj.compile.json", ".obj.includes.json"):
                    if obj.with_suffix(suffix).is_file():
                        shutil.copyfile(obj.with_suffix(suffix), objects / obj.with_suffix(suffix).name)
                raw.write(json.dumps({"batch": begin // BATCH, "tu": tu, "result": results[tu]},
                                     sort_keys=True, default=_plain) + "\n")
            batches.append((begin // BATCH, results))
            shutil.rmtree(job, ignore_errors=True)
            print(f"{side}: batch {begin // BATCH + 1} of {(len(commands) + BATCH - 1) // BATCH}", flush=True)
        table = complete_side(batches, roster)
        resolve_side(judge, table)
        attach_side(judge, out, table, baseline)
        checker = judge.checker_hash()
    write_json(out / "table.json", table)
    write_json(out / "side.json", {"side": side, "sha": sha, "checker": checker,
                                   "checker_trees": checker_trees(repo, sha), "roster": roster,
                                   "roster_sha256": roster_digest(roster), "baseline_sha": baseline_sha})
    if not keep_objects:
        shutil.rmtree(objects, ignore_errors=True)
    return out


def run(repo, base, head, out, expect=EXPECTED_UNITS):
    pinned = pins(repo, base, head, expect)
    out = Path(out)
    script = [sys.executable, "-B", str(Path(__file__).resolve())]
    for side, extra in (("base", []), ("head", ["--baseline", str(out / "base")])):
        subprocess.run(script + ["capture", "--side", side, "--sha", pinned[side], "--out", str(out / side),
                                 "--expect-units", str(expect), *extra], check=True, cwd=repo)
    return verify(out / "base", out / "head", expect)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("pins", "run"):
        command = sub.add_parser(name)
        command.add_argument("--base", required=True)
        command.add_argument("--head", required=True)
        if name == "run":
            command.add_argument("--out", required=True)
    command = sub.add_parser("capture")
    command.add_argument("--side", choices=("base", "head"), required=True)
    command.add_argument("--sha", required=True)
    command.add_argument("--out", required=True)
    command.add_argument("--baseline")
    command.add_argument("--keep-objects", action="store_true")
    command = sub.add_parser("verify")
    command.add_argument("--base-dir", required=True)
    command.add_argument("--head-dir", required=True)
    for command in sub.choices.values():
        command.add_argument("--expect-units", type=int, default=EXPECTED_UNITS)
    args = parser.parse_args(argv)
    try:
        if args.command == "pins":
            result = pins(REPO_ROOT, args.base, args.head, args.expect_units)
            result.pop("roster")
        elif args.command == "capture":
            if (args.side == "head") != (args.baseline is not None):
                raise HarnessError("capture the base side alone, then the head side with --baseline BASE_DIR")
            capture(REPO_ROOT, args.side, args.sha, args.out, baseline_dir=args.baseline,
                    keep_objects=args.keep_objects, expect=args.expect_units)
            result = {"ok": True, "side": args.side, "out": args.out}
        elif args.command == "verify":
            result = verify(args.base_dir, args.head_dir, args.expect_units)
        else:
            result = run(REPO_ROOT, args.base, args.head, args.out, args.expect_units)
    except HarnessError as error:
        print(json.dumps({"ok": False, "error": str(error)}), flush=True)
        return 2
    print(json.dumps(result, sort_keys=True, default=_plain), flush=True)
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
