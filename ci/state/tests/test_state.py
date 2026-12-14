"""Offline tests for the state branch publisher, the parity check, the resolver and the alarms.

Run from the repository root:  python3 -B -m unittest discover -s ci/state/tests -v
No network, no compiler: a local bare repository stands in for GitHub.
"""
import contextlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(ROOT / "ci/alarms"))

import alarm  # noqa: E402
import layout  # noqa: E402
import parity  # noqa: E402
import publish  # noqa: E402
import resolve  # noqa: E402
import store  # noqa: E402

CHECKER = "a" * 64
ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@users.noreply.github.com",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@users.noreply.github.com",
       "GIT_AUTHOR_DATE": "1700000000 +0000", "GIT_COMMITTER_DATE": "1700000000 +0000",
       "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}


def git(cwd, *args):
    done = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                          env=os.environ | ENV, check=True)
    return done.stdout.strip()


def unit(*rows, proven=(), verified=False, error=False):
    return {"rows": {rva: [v, p] for rva, v, p in rows}, "proven": list(proven),
            "verified": verified, "error": error, "gate_sha256": []}


class Repo:
    """A tiny main with two source files that have expected/ records."""

    def __init__(self, folder):
        self.path = Path(folder) / "main"
        self.path.mkdir()
        git(self.path, "init", "-q", "-b", "main")
        for name in ("a", "b"):
            self.write(f"src/{name}.cpp", f"int {name}() {{ return 1; }}\n")
            self.write(f"expected/{name}.cpp.json", "{}\n")
        self.commits = [self.commit("first")]

    def write(self, rel, text):
        target = self.path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def commit(self, message):
        git(self.path, "add", "-A")
        git(self.path, "commit", "-q", "-m", message)
        return git(self.path, "rev-parse", "HEAD")


def snapshot(sha, b_pct=50.0, a_proven=True):
    return {"schema": 1, "sha": sha, "checker": CHECKER, "tus": {
        "src/a.cpp": unit(("0x00401000", "MATCH", 100), proven=["0x00401000"] if a_proven else [], verified=True),
        "src/b.cpp": unit(("0x00402000", "PARTIAL", b_pct), ("0x00402100", "MISSING", 0)),
    }}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.repo = Repo(self.folder)
        self.remote = self.folder / "remote.git"
        git(self.folder, "init", "-q", "--bare", str(self.remote))
        self.lines = []

    def tearDown(self):
        self.tmp.cleanup()

    def save(self, doc, name="state.json"):
        path = self.folder / name
        path.write_text(json.dumps(doc))
        return path

    def publish(self, doc, sha, remote=None, **kw):
        return publish.publish(self.save(doc), sha, self.repo.path, str(remote or self.remote), "",
                               out=self.lines.append, **kw)


class LayoutTests(Base):
    def test_split_join_round_trip_and_same_bytes(self):
        sha = self.repo.commits[0]
        tree = git(self.repo.path, "rev-parse", sha + "^{tree}")
        first = layout.split(snapshot(sha), tree)
        second = layout.split(json.loads(json.dumps(snapshot(sha))), tree)
        self.assertEqual(first, second)
        self.assertEqual(layout.join(first.__getitem__), layout.normalized(snapshot(sha)))
        record = json.loads(first["files/src/a.cpp.json"])
        self.assertEqual(record["functions"], {"0x00401000": ["MATCH", 100, True]})
        self.assertNotIn(sha, first["files/src/a.cpp.json"].decode())

    def test_refusals_say_expected_and_found(self):
        sha = self.repo.commits[0]
        units = ["src/a.cpp", "src/b.cpp"]
        bad = snapshot(sha)
        del bad["tus"]["src/b.cpp"]
        with self.assertRaisesRegex(layout.Refused, r"expected 2 source files .* found 1 \(missing 1"):
            layout.check_snapshot(bad, sha, units)
        with self.assertRaisesRegex(layout.Refused, r"expected main commit"):
            layout.check_snapshot(snapshot("f" * 40), sha, units)
        broken = snapshot(sha)
        broken["tus"]["src/b.cpp"]["proven"] = ["0x00402000"]  # proof of a PARTIAL row
        with self.assertRaisesRegex(layout.Refused, r"expected a valid record for src/b.cpp"):
            layout.check_snapshot(broken, sha, units)


class PublishTests(Base):
    def test_publish_is_incremental_idempotent_and_ordered(self):
        first = self.repo.commits[0]
        commit, changed = self.publish(snapshot(first), first)
        self.assertTrue(commit)
        self.assertEqual(changed, 2)
        self.assertEqual(git(self.remote, "log", "-1", "--format=%s", "state"), "State for main " + first)
        again, _ = self.publish(snapshot(first), first)
        self.assertEqual(again, commit)
        self.assertIn("Already published", self.lines[-1])
        self.repo.write("src/b.cpp", "int b() { return 2; }\n")
        second = self.repo.commit("second")
        commit2, changed2 = self.publish(snapshot(second, b_pct=75.0), second)
        self.assertEqual(changed2, 1)
        blob = lambda c, p: git(self.remote, "rev-parse", f"{c}:{p}")  # noqa: E731
        self.assertEqual(blob(commit, "files/src/a.cpp.json"), blob(commit2, "files/src/a.cpp.json"))
        self.assertNotEqual(blob(commit, "files/src/b.cpp.json"), blob(commit2, "files/src/b.cpp.json"))
        late, _ = self.publish(snapshot(first), first)
        self.assertEqual(late, "")
        self.assertIn("newer than", self.lines[-1])
        self.assertEqual(git(self.remote, "rev-parse", "state"), commit2)

    def test_new_flag_starts_progress_only_once(self):
        sha = self.repo.commits[0]
        path = self.save(snapshot(sha))
        flags = []
        for _ in range(2):
            out = self.folder / "out.txt"
            out.write_text("")
            done = subprocess.run([sys.executable, "-B", str(HERE.parent / "publish.py"), "--snapshot", str(path),
                                   "--main", sha, "--checkout", str(self.repo.path), "--remote", str(self.remote)],
                                  capture_output=True, text=True, env=os.environ | ENV | {"GITHUB_OUTPUT": str(out)})
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            flags.append(re.search(r"^new=(\w+)$", out.read_text(), re.M).group(1))
        self.assertEqual(flags, ["true", "false"])

    def test_same_main_same_commit_bytes(self):
        sha = self.repo.commits[0]
        other = self.folder / "other.git"
        git(self.folder, "init", "-q", "--bare", str(other))
        one, _ = self.publish(snapshot(sha), sha)
        two, _ = self.publish(snapshot(sha), sha, remote=other)
        self.assertEqual(one, two)

    def test_same_main_with_different_verdicts_is_refused(self):
        sha = self.repo.commits[0]
        self.publish(snapshot(sha), sha)
        with self.assertRaisesRegex(layout.Refused, r"expected the published state .* found differences"):
            self.publish(snapshot(sha, b_pct=10.0), sha)

    def test_drill_breaks_the_input_and_is_refused(self):
        sha = self.repo.commits[0]
        with self.assertRaisesRegex(layout.Refused, r"missing 1"):
            self.publish(snapshot(sha), sha, drill=True)
        self.assertIn("DRILL", self.lines[0])
        self.assertEqual(subprocess.run(["git", "-C", str(self.remote), "rev-parse", "-q", "--verify", "state"],
                                        capture_output=True).returncode, 1)


class ParityTests(Base):
    def test_equal_differs_inconclusive(self):
        sha = self.repo.commits[0]
        tree = git(self.repo.path, "rev-parse", sha + "^{tree}")
        self.publish(snapshot(sha), sha)
        out = []
        result, _ = parity.compare(self.save(snapshot(sha), "full.json"), sha, tree, str(self.remote), "", out=out.append)
        self.assertEqual(result, "equal")
        result, lines = parity.compare(self.save(snapshot(sha, b_pct=51.0), "full.json"), sha, tree,
                                       str(self.remote), "", out=out.append)
        self.assertEqual(result, "differs")
        self.assertTrue(any("src/b.cpp: 0x00402000 expected ['PARTIAL', 51.0] found ['PARTIAL', 50.0]" in l
                            for l in lines), lines)
        self.repo.write("src/a.cpp", "int a() { return 3; }\n")
        later = self.repo.commit("later")
        result, _ = parity.compare(self.save(snapshot(later), "full.json"), later, tree, str(self.remote), "",
                                   out=out.append)
        self.assertEqual(result, "inconclusive")
        self.assertEqual(parity.target(str(self.remote), ""), sha)

    def test_sample_rotation_covers_every_file_once(self):
        units = [f"src/f{i:04d}.cpp" for i in range(3253)]
        seen = []
        for day in range(parity.SAMPLE_GROUPS):
            picked = parity.sample(units, (__import__("datetime").date(2001, 1, 1)
                                           + __import__("datetime").timedelta(days=day)).isoformat())
            self.assertTrue(31 <= len(picked) <= 32, len(picked))
            self.assertEqual(picked, sorted(picked))
            seen += picked
        self.assertEqual(sorted(seen), units)

    def test_sample_compare(self):
        sha = self.repo.commits[0]
        self.publish(snapshot(sha), sha)
        shard = {"schema": 1, "main": sha, "checker": CHECKER, "plan": "x", "batch": 0,
                 "units": {"src/b.cpp": snapshot(sha)["tus"]["src/b.cpp"]}}
        path = self.save(shard, "shard.json")
        out = []
        self.assertEqual(parity.compare_sample(path, sha, str(self.remote), "", out=out.append)[0], "equal")
        shard["units"]["src/b.cpp"]["rows"]["0x00402000"] = ["PARTIAL", 49.0]
        path = self.save(shard, "shard.json")
        result, lines = parity.compare_sample(path, sha, str(self.remote), "", out=out.append)
        self.assertEqual(result, "differs")
        self.assertIn("src/b.cpp: 0x00402000 expected ['PARTIAL', 49.0] found ['PARTIAL', 50.0]", lines[0])
        shard["checker"] = "b" * 64
        path = self.save(shard, "shard.json")
        self.assertEqual(parity.compare_sample(path, sha, str(self.remote), "", out=out.append)[0], "inconclusive")


def nightly_shards(folder, sha, snap, shards=2, detail=True, attempt=1, includes=None, checker=CHECKER, only=None,
                   legacy=False):
    """Compile shards as nightly.yml uploads them: shard.json, judge.jsonl and each object's compile receipt.
    `detail` is the explicit row_detail every shard states; `legacy` writes shards as they were before the nightly
    recorded row_detail and the checker."""
    detail = detail and not legacy
    folder = Path(folder)
    tus = sorted(snap["tus"])
    for index in range(shards) if only is None else only:
        home = folder / f"nightly-shard-{index}-a{attempt}"
        (home / "obj").mkdir(parents=True)
        info = {"sha": sha, "shard": index, "shards": shards, "files": len(tus[index::shards])}
        if not legacy:
            info.update(checker=checker, row_detail=detail)
        (home / "shard.json").write_text(json.dumps(info))
        lines = []
        for tu in tus[index::shards]:
            record, rows = snap["tus"][tu], []
            for rva, (verdict, pct) in record["rows"].items():
                row = {"rva": f"0x{int(rva, 16):x}", "status": verdict}
                if detail:
                    row["pct"] = pct
                    if verdict == "MATCH":
                        row.update(credited=True, proof="proven" if rva in record["proven"] else "unproven")
                rows.append(row)
            lines.append(json.dumps({"tu": tu, "rows": rows, "gates": [], "object_verified": record["verified"],
                                     "error": "does not compile" if record["error"] else None,
                                     "functions": len(rows), "function_match": 0}))
            if not record["error"]:
                headers = {f"/runner/_temp/bfme-nightly-x/batch-8/{path}": "0" * 64
                           for path in (includes or {}).get(tu, [])}
                headers["/opt/boat-compiler/tools/vc/Vc7/include/stdio.h"] = "1" * 64
                (home / "obj" / (tu.replace("/", "_") + ".obj.compile.json")).write_text(
                    json.dumps({"headers": headers}))
        (home / "judge.jsonl").write_text("\n".join(lines) + "\n")
    return folder


class NightlyParityTests(Base):
    """The nightly's fresh verdicts of every file against the state branch, with no compiler job."""

    def compare(self, shards, attempt=1, sha=None):
        """`sha` stands for the commit of the selected nightly run; by default the one the lowest shard records."""
        if sha is None:
            found = sorted(Path(shards).glob("nightly-shard-*/shard.json"))
            sha = json.loads(found[0].read_text())["sha"] if found else self.repo.commits[0]
        out = []
        result, lines, counts = parity.compare_nightly(shards, attempt, self.repo.path, str(self.remote), "",
                                                       out=out.append, sha=sha)
        return result, lines, counts, out

    def edit_shard(self, shards, index, **change):
        """Rewrite fields of one shard's shard.json; a value of KeyError removes the field."""
        path = Path(shards) / f"nightly-shard-{index}-a1/shard.json"
        info = json.loads(path.read_text())
        for key, value in change.items():
            if value is KeyError:
                info.pop(key, None)
            else:
                info[key] = value
        path.write_text(json.dumps(info))
        return shards

    def test_exact_commit_compares_every_file(self):
        sha = self.repo.commits[0]
        self.publish(snapshot(sha), sha)
        result, lines, counts, out = self.compare(nightly_shards(self.folder / "n1", sha, snapshot(sha)))
        self.assertEqual((result, lines), ("equal", []))
        self.assertEqual((counts["compared"], counts["files"], counts["left_out"], counts["exact"], counts["detail"]),
                         (2, 2, 0, True, True))
        self.assertIn("Equal: 2 of 2 files", out[-1])
        result, lines, _, _ = self.compare(nightly_shards(self.folder / "n2", sha, snapshot(sha, b_pct=51.0)))
        self.assertEqual(result, "differs")
        self.assertIn("src/b.cpp: 0x00402000 expected ['PARTIAL', 51.0] found ['PARTIAL', 50.0]", lines[0])
        result, lines, _, _ = self.compare(nightly_shards(self.folder / "n3", sha, snapshot(sha, a_proven=False)))
        self.assertEqual(result, "differs")
        self.assertIn("src/a.cpp: rows equal; also differs in ['proven']", lines[0])

    def test_shards_without_percent_and_proof_compare_verdicts_only(self):
        sha = self.repo.commits[0]
        self.publish(snapshot(sha), sha)
        old = nightly_shards(self.folder / "n1", sha, snapshot(sha, b_pct=51.0, a_proven=False), detail=False)
        result, _, counts, out = self.compare(old)
        self.assertEqual((result, counts["detail"], counts["compared"]), ("equal", False, 2))
        self.assertIn("carry no percent or proof", out[-1])
        changed = snapshot(sha)
        changed["tus"]["src/b.cpp"]["rows"]["0x00402100"] = ["PARTIAL", 5.0]
        result, lines, _, _ = self.compare(nightly_shards(self.folder / "n2", sha, changed, detail=False))
        self.assertEqual(result, "differs")
        self.assertIn("src/b.cpp: 0x00402100 expected ['PARTIAL', 0] found ['MISSING', 0]", lines[0])
        wrong = snapshot(sha)
        wrong["tus"]["src/a.cpp"]["verified"] = False
        result, lines, _, _ = self.compare(nightly_shards(self.folder / "n3", sha, wrong, detail=False))
        self.assertEqual(result, "differs")
        self.assertIn("src/a.cpp: rows equal; also differs in ['verified']", lines[0])

    def three_commits(self, second, third):
        """State for the first and third commit, none for the second (where the nightly ran)."""
        first = self.repo.commits[0]
        for rel, text in second.items():
            self.repo.write(rel, text)
        middle = self.repo.commit("second")
        for rel, text in third.items():
            self.repo.write(rel, text)
        last = self.repo.commit("third")
        return first, middle, last

    def test_between_two_states_each_file_uses_the_side_that_cannot_differ(self):
        first, middle, last = self.three_commits({"src/b.cpp": "int b() { return 2; }\n"},
                                                 {"src/a.cpp": "int a() { return 3; }\n"})
        self.publish(snapshot(first), first)
        self.publish(snapshot(last, b_pct=75.0, a_proven=False), last)
        truth = snapshot(middle, b_pct=75.0)           # a as at the first commit, b as at the third
        result, lines, counts, out = self.compare(nightly_shards(self.folder / "n1", middle, truth))
        self.assertEqual((result, lines), ("equal", []))
        self.assertEqual((counts["compared"], counts["files"], counts["left_out"], counts["exact"]), (2, 2, 0, False))
        self.assertRegex(out[-1], rf"1 with state [0-9a-f]{{40}} of main {last}; 1 with state [0-9a-f]{{40}} of main {first}")
        stale = snapshot(middle)                       # the state's old b: the carry would have missed the change
        result, lines, _, _ = self.compare(nightly_shards(self.folder / "n2", middle, stale))
        self.assertEqual(result, "differs")
        self.assertIn("src/b.cpp: 0x00402000 expected ['PARTIAL', 50.0] found ['PARTIAL', 75.0]", lines[0])

    def test_a_file_changed_on_both_sides_is_left_out_and_counted(self):
        first, middle, last = self.three_commits({"src/b.cpp": "int b() { return 2; }\n"},
                                                 {"src/b.cpp": "int b() { return 4; }\n"})
        self.publish(snapshot(first), first)
        self.publish(snapshot(last, b_pct=90.0), last)
        result, _, counts, out = self.compare(nightly_shards(self.folder / "n1", middle, snapshot(middle, b_pct=75.0)))
        self.assertEqual((result, counts["compared"], counts["files"], counts["left_out"]), ("equal", 1, 2, 1))
        self.assertIn("1 left out (changed on both sides)", out[-1])

    def test_an_included_header_and_the_ledger_count_as_the_file(self):
        first, middle, last = self.three_commits({"include/h.h": "#define H 1\n", "src/b.cpp": "int b() { return 2; }\n"},
                                                 {"include/h.h": "#define H 2\n"})
        self.publish(snapshot(first), first)
        self.publish(snapshot(last, b_pct=75.0, a_proven=False), last)
        shards = nightly_shards(self.folder / "n1", middle, snapshot(middle, b_pct=75.0),
                                includes={"src/a.cpp": ["include/h.h"]})
        # a includes the header changed on both sides (added, then modified): left out. b is settled by the third.
        result, _, counts, _ = self.compare(shards)
        self.assertEqual((result, counts["compared"], counts["left_out"]), ("equal", 1, 1))
        changes = [("M", "config/map.json")]
        self.assertTrue(parity.affected(changes, "src/b.cpp", set()))
        self.assertTrue(parity.affected([("M", "tools/judge/bin/judge.py")], "src/b.cpp", set()))
        self.assertFalse(parity.affected([("M", "docs/x.md"), ("M", "src/a.cpp"), ("M", "ci/state/parity.py")],
                                         "src/b.cpp", set()))
        self.assertTrue(parity.affected([("M", "expected/b.cpp.json")], "src/b.cpp", set()))
        self.assertTrue(parity.affected([("M", "include/x/h.h")], "src/b.cpp", {"include/x/h.h"}))
        self.assertFalse(parity.affected([("M", "include/y/h.h")], "src/b.cpp", {"include/x/h.h"}))
        self.assertTrue(parity.affected([("A", "include/y/H.h")], "src/b.cpp", {"include/x/h.h"}))
        self.assertTrue(parity.affected([("D", "include/y/h.h")], "src/b.cpp", {"include/x/h.h"}))
        self.assertTrue(parity.affected([("M", "include/y/h.h")], "src/b.cpp", None))
        self.assertFalse(parity.affected([], "src/b.cpp", None))

    def test_incomplete_or_mixed_nightly_and_missing_state_are_inconclusive(self):
        sha = self.repo.commits[0]
        with self.assertRaisesRegex(parity.Inconclusive, "expected a state branch"):
            self.compare(nightly_shards(self.folder / "n0", sha, snapshot(sha)))
        self.publish(snapshot(sha), sha)
        with self.assertRaisesRegex(parity.Inconclusive, "expected every shard of one nightly plan"):
            self.compare(nightly_shards(self.folder / "n1", sha, snapshot(sha), only=[0]))
        with self.assertRaisesRegex(parity.Inconclusive, "found none"):
            self.compare(self.folder / "absent")
        mixed = nightly_shards(self.folder / "n2", sha, snapshot(sha), only=[0])
        nightly_shards(mixed, "c" * 40, snapshot(sha), only=[1])
        with self.assertRaisesRegex(layout.Refused, "expected every shard to record the selected nightly run's commit"):
            self.compare(mixed)
        with self.assertRaisesRegex(parity.Inconclusive, "found none that can be compared"):
            self.compare(nightly_shards(self.folder / "n3", sha, snapshot(sha), checker="b" * 64))
        with self.assertRaisesRegex(parity.Inconclusive, "found none that can be compared"):
            self.compare(nightly_shards(self.folder / "n4", "d" * 40, snapshot(sha)))
        twice = nightly_shards(self.folder / "n5", sha, snapshot(sha), shards=1)
        log = twice / "nightly-shard-0-a1/judge.jsonl"
        log.write_text(log.read_text() + log.read_text().splitlines()[0] + "\n")
        with self.assertRaisesRegex(parity.Inconclusive, "again"):
            self.compare(twice)

    def test_the_newest_attempt_up_to_the_runs_own_is_read(self):
        sha = self.repo.commits[0]
        self.publish(snapshot(sha), sha)
        shards = nightly_shards(self.folder / "n1", sha, snapshot(sha, b_pct=51.0))
        nightly_shards(shards, sha, snapshot(sha), attempt=2, only=[1])     # shard 1 (src/b.cpp) rerun
        self.assertEqual(self.compare(shards, attempt=1)[0], "differs")
        self.assertEqual(self.compare(shards, attempt=2)[0], "equal")

    def test_a_file_that_did_not_compile_and_one_without_a_record(self):
        sha = self.repo.commits[0]
        broken = snapshot(sha)
        broken["tus"]["src/b.cpp"] = unit(("0x00402000", "MISSING", 0), ("0x00402100", "MISSING", 0), error=True)
        self.publish(broken, sha)
        extra = json.loads(json.dumps(broken))
        extra["tus"]["src/c.cpp"] = unit()             # a source file with no expected/ record: nothing to compare
        result, _, counts, _ = self.compare(nightly_shards(self.folder / "n1", sha, extra))
        self.assertEqual((result, counts["compared"], counts["nightly_only"]), ("equal", 2, 1))
        night = parity.read_nightly(self.folder / "n1", 1, sha)
        self.assertIsNone(night["includes"]["src/b.cpp"])
        self.assertEqual(night["includes"]["src/a.cpp"], set())
        gone = json.loads(json.dumps(broken))
        del gone["tus"]["src/a.cpp"]
        result, lines, _, _ = self.compare(nightly_shards(self.folder / "n2", sha, gone))
        self.assertEqual(result, "differs")
        self.assertIn("src/a.cpp: expected absent, found present", lines[0])

    def test_receipt_paths(self):
        path = self.folder / "r.json"
        h = "0" * 64
        path.write_text(json.dumps({"headers": {
            "/work/u/_temp/bfme-nightly-abc/batch-16/include/Common/AsciiString.h": h,
            "/work/u/_temp/bfme-nightly-abc/batch-0/src/Code/a.inl": h,
            "/opt/boat-compiler/tools/vc/Vc7/include/stdio.h": h,
            "/tmp/batch-x/include/y.h": h}}))
        self.assertEqual(parity.receipt_includes(path, "src/a.cpp"), {"include/Common/AsciiString.h", "src/Code/a.inl"})
        path.write_text("[]")
        self.assertIsNone(parity.receipt_includes(path, "src/a.cpp"))
        self.assertIsNone(parity.receipt_includes(self.folder / "none.json", "src/a.cpp"))

    def test_a_shard_that_drops_row_detail_or_names_another_commit_is_refused_not_equal(self):
        """One shard without row_detail used to switch the percent comparison off for every shard, so a real
        PARTIAL 1% against 50% compared equal and cleared the alarm; a shard of another commit was accepted too."""
        sha = self.repo.commits[0]
        self.publish(snapshot(sha), sha)
        wrong = snapshot(sha, b_pct=1.0)               # the state says 50%: a real difference
        self.assertEqual(self.compare(nightly_shards(self.folder / "p0", sha, wrong))[0], "differs")
        # the exact probe: shard 0 loses row_detail and names another commit
        probe = self.edit_shard(nightly_shards(self.folder / "p1", sha, wrong), 0, row_detail=KeyError, sha="c" * 40)
        with self.assertRaisesRegex(layout.Refused, "selected nightly run's commit"):
            self.compare(probe, sha=sha)
        # each half alone is refused as well
        only_detail = self.edit_shard(nightly_shards(self.folder / "p2", sha, wrong), 0, row_detail=KeyError)
        with self.assertRaisesRegex(layout.Refused, "expected an explicit boolean row_detail in every shard, found "
                                                    "none in shard 0"):
            self.compare(only_detail)
        only_sha = self.edit_shard(nightly_shards(self.folder / "p3", sha, wrong), 1, sha="c" * 40)
        with self.assertRaisesRegex(layout.Refused, f"expected every shard to record the selected nightly run's "
                                                    f"commit {sha}, found {'c' * 40} in shard 1"):
            self.compare(only_sha, sha=sha)
        # every shard agreeing on another commit than the selected run's is not that run either
        with self.assertRaisesRegex(layout.Refused, "selected nightly run's commit"):
            self.compare(nightly_shards(self.folder / "p4", sha, wrong), sha="c" * 40)
        for bad in ("", "main", None, sha[:39], sha.upper()):
            with self.assertRaisesRegex(layout.Refused, "expected the 40-hex commit of the selected nightly run"):
                self.compare(nightly_shards(self.folder / f"p5-{bad}", sha, wrong), sha=bad if bad is not None else 0)
        # the command: an error and no result at all, so the alarm job cannot read `equal`
        output = self.folder / "output.txt"
        for folder in (probe, only_detail, only_sha):
            output.write_text("")
            done = subprocess.run([sys.executable, "-B", str(HERE.parent / "parity.py"), "compare-nightly",
                                   "--shards", str(folder), "--attempt", "1", "--sha", sha,
                                   "--checkout", str(self.repo.path), "--remote", str(self.remote)],
                                  capture_output=True, text=True,
                                  env=os.environ | ENV | {"GITHUB_OUTPUT": str(output), "READ_TOKEN": ""})
            self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
            self.assertIn("::error::nightly parity: expected", done.stdout)
            self.assertEqual(output.read_text(), "")
        output.write_text("")
        done = subprocess.run([sys.executable, "-B", str(HERE.parent / "parity.py"), "compare-nightly",
                               "--shards", str(self.folder / "p0"), "--attempt", "1",
                               "--checkout", str(self.repo.path), "--remote", str(self.remote)],
                              capture_output=True, text=True,
                              env=os.environ | ENV | {"GITHUB_OUTPUT": str(output), "READ_TOKEN": ""})
        self.assertEqual((done.returncode, output.read_text()), (1, ""), done.stdout + done.stderr)   # no --sha

    def test_shard_metadata_must_be_explicit_and_the_same_in_every_shard(self):
        sha = self.repo.commits[0]
        self.publish(snapshot(sha), sha)
        wrong = snapshot(sha, b_pct=1.0)
        cases = (({"row_detail": 1}, "explicit boolean row_detail in every shard, found 1 in shard 1"),
                 ({"row_detail": 0}, "explicit boolean row_detail"), ({"row_detail": "true"}, "explicit boolean"),
                 ({"row_detail": None}, "explicit boolean"), ({"row_detail": [True]}, "explicit boolean"),
                 ({"row_detail": False}, r"one row_detail across the nightly's shards, found true in shards \[0\] "
                                         r"and false in shards \[1\]"),
                 ({"checker": KeyError}, "expected the checker's hash in every shard, found none in shard 1"),
                 ({"checker": "abc"}, "expected the checker's hash"), ({"checker": 7}, "expected the checker's hash"),
                 ({"checker": "b" * 64}, "expected one checker across the nightly's shards"),
                 ({"checker": KeyError, "row_detail": KeyError}, "explicit boolean row_detail in every shard, found "
                                                                 "none in shard 1"))
        for index, (change, message) in enumerate(cases):
            shards = self.edit_shard(nightly_shards(self.folder / f"m{index}", sha, wrong), 1, **change)
            with self.assertRaisesRegex(layout.Refused, message, msg=change):
                self.compare(shards)
        # shards that all predate both fields compare nothing: neither equal nor an alarm
        with self.assertRaisesRegex(parity.Inconclusive, "written before the nightly kept them"):
            self.compare(nightly_shards(self.folder / "old", sha, wrong, legacy=True))
        # an explicit false in every shard is the verdict-only comparison; an explicit true compares percent
        result, _, counts, _ = self.compare(nightly_shards(self.folder / "plain", sha, wrong, detail=False))
        self.assertEqual((result, counts["detail"]), ("equal", False))
        self.assertEqual(self.compare(nightly_shards(self.folder / "full", sha, wrong))[0], "differs")
        self.assertEqual(parity.shard_metadata({0: (True, CHECKER), 1: (True, CHECKER)}), (True, CHECKER))
        self.assertIs(parity.read_nightly(self.folder / "full", 1, sha)["detail"], True)
        self.assertEqual(parity.read_nightly(self.folder / "full", 1, sha)["checker"], CHECKER)

    def header_changed_on_both_sides(self):
        """a.cpp includes include/h.h from the first commit on; the header changes in the second commit (where
        the nightly ran) and again in the third; b.cpp, which includes nothing, changes in the second only."""
        self.repo.write("include/h.h", "#define H 1\n")
        self.repo.write("src/a.cpp", '#include "h.h"\nint a() { return H; }\n')
        first = self.repo.commit("a includes h")
        self.repo.write("include/h.h", "#define H 2\n")
        self.repo.write("src/b.cpp", "int b() { return 2; }\n")
        middle = self.repo.commit("second")
        self.repo.write("include/h.h", "#define H 3\n")
        last = self.repo.commit("third")
        self.publish(snapshot(first), first)
        self.publish(snapshot(last, b_pct=75.0, a_proven=False), last)
        return first, middle, last

    def test_an_empty_receipt_does_not_hide_a_changed_header(self):
        """A receipt replaced by {"headers": {}} used to let a file be compared across a header it includes."""
        first, middle, last = self.header_changed_on_both_sides()
        truth = snapshot(middle, b_pct=75.0)
        honest = nightly_shards(self.folder / "r0", middle, truth, includes={"src/a.cpp": ["include/h.h"]})
        result, _, counts, _ = self.compare(honest)
        self.assertEqual((result, counts["compared"], counts["left_out"]), ("equal", 1, 1))
        # the probe: a's receipt lists nothing although a.cpp has an #include. a stays out of the comparison.
        probe = nightly_shards(self.folder / "r1", middle, truth, includes={"src/a.cpp": ["include/h.h"]})
        receipt = probe / "nightly-shard-0-a1/obj/src_a.cpp.obj.compile.json"
        receipt.write_text(json.dumps({"headers": {}}))
        night = parity.read_nightly(probe, 1, middle, lambda tu: parity.MainHistory(self.repo.path).source(middle, tu))
        self.assertIsNone(night["includes"]["src/a.cpp"])
        result, _, counts, out = self.compare(probe)
        self.assertEqual((result, counts["compared"], counts["left_out"]), ("equal", 1, 1))
        self.assertIn(f"1 with state", out[-1])
        self.assertNotIn(f"of main {first}", out[-1])           # a was compared with neither neighbour
        # had a been compared, the third commit's state (a unproven) would have differed from the nightly's a
        self.assertEqual(snapshot(last, a_proven=False)["tus"]["src/a.cpp"]["proven"], [])
        # an empty receipt is still good for a file whose source includes nothing: b is compared, with the third
        both = nightly_shards(self.folder / "r2", middle, truth, includes={"src/a.cpp": ["include/h.h"]})
        (both / "nightly-shard-1-a1/obj/src_b.cpp.obj.compile.json").write_text(json.dumps({"headers": {}}))
        night = parity.read_nightly(both, 1, middle, lambda tu: parity.MainHistory(self.repo.path).source(middle, tu))
        self.assertEqual(night["includes"]["src/b.cpp"], set())
        result, _, counts, out = self.compare(both)
        self.assertEqual((result, counts["compared"], counts["left_out"]), ("equal", 1, 1))
        self.assertIn(f"1 with state", out[-1])
        self.assertIn(f"of main {last}", out[-1])
        # without the source (a checkout that does not hold the file) an empty receipt proves nothing
        self.assertIsNone(parity.read_nightly(both, 1, middle)["includes"]["src/b.cpp"])
        history = parity.MainHistory(self.repo.path)
        self.assertEqual(history.source(middle, "src/b.cpp"), b"int b() { return 2; }\n")
        self.assertIsNone(history.source(middle, "src/none.cpp"))
        self.assertIsNone(history.source("e" * 40, "src/b.cpp"))

    def test_receipt_form_is_strict(self):
        path = self.folder / "r.json"

        def read(headers, source=b"int f();\n"):
            path.write_text(json.dumps({"headers": headers}))
            return parity.receipt_includes(path, "src/a.cpp", lambda tu: source)
        inside = "/w/_temp/bfme-nightly-x/batch-2/include/x.h"
        self.assertEqual(read({inside: "0" * 64}), {"include/x.h"})
        self.assertEqual(read([inside, "/opt/vc/include/stdio.h"]), {"include/x.h"})
        self.assertEqual(read({"/opt/vc/include/stdio.h": "0" * 64}), set())
        for headers in ("text", 7, None, True, {inside: 1}, {inside: ""}, {inside: None}, {"": "0" * 64},
                        {"junk": "junk"}, {"junk": "0" * 64}, {inside: "not-a-sha256"}, [" "], ["junk"],
                        ["/x/batch-1/include/./h.h"], ["/x/batch-1/include/../h.h"], ["/x/batch-1//include/h.h"],
                        ["C:\\x\\batch-1\\include\\h.h"], ["/x/batch-1/include/h\u0085.h"],
                        ["/x/batch-1/include"], ["/x/batch-1/src"], ["/x/batch-1"], ["/x/batch-1/Include/h.h"],
                        ["/x/Batch-1/include/h.h"], ["/x/batch-1/foo.h"], ["/x/batch-1/include/a/batch-2/include/h.h"],
                        ["/x/batch-1/batch-2/include/other.h"], ["/batch-1/batch-2/include/h.h"],
                        [inside, 3], [""], [[inside]], {inside: {"sha256": "0"}}):
            self.assertIsNone(read(headers), headers)
        # duplicate JSON keys in receipt objects must fail closed
        for raw in ('{"headers":["/x/batch-1/include/h.h"],"headers":["/opt/vc/include/stdio.h"]}',
                    '{"headers":{"/x/batch-1/include/h.h":"' + "0" * 64 + '","/x/batch-1/include/h.h":"' + "1" * 64 + '"}}'):
            path.write_text(raw)
            self.assertIsNone(parity.receipt_includes(path, "src/a.cpp", lambda tu: b"int f();\n"), raw)
        # empty: trusted only when the source is known to hold no preprocessor directive at all
        for headers in ({}, []):
            self.assertEqual(read(headers), set())
            self.assertEqual(read(headers, b"int f();  // would include nothing\n"), set())
            self.assertIsNone(read(headers, None))
            self.assertIsNone(read(headers, "int f();\n"))          # not the file's bytes
            for text in (b'#include "h.h"\n', b"  #  include <x>\n", b"%:include <x>\n", b"??=include <x>\n",
                         b'#import "x.tlb"\n', b"#define X 1\n", b"#inc\\\nlude <x>\n", b"%:inc\\\r\nlude <x>\n",
                         b"??=pragma once\n"):
                self.assertIsNone(read(headers, text), text)
            path.write_text(json.dumps({"headers": headers}))
            self.assertIsNone(parity.receipt_includes(path, "src/a.cpp"))
        path.write_text(json.dumps({"other": {}}))
        self.assertIsNone(parity.receipt_includes(path, "src/a.cpp", lambda tu: b""))

    def test_nightly_run_is_the_newest_that_keeps_compile_shards(self):
        def run(run_id, sha, attempt=1, branch="main", event="schedule"):
            return {"id": run_id, "head_sha": sha, "run_attempt": attempt, "head_branch": branch, "event": event}

        def artifact(name, expired=False):
            return {"name": name, "expired": expired}

        runs = [run(9, "9" * 40), run(8, "8" * 40), run(7, "7" * 40, branch="other"), run(6, "6" * 40, attempt=2),
                run(5, "5" * 40)]
        artifacts = {9: [artifact("nightly-result-a1")],                          # the fold-in run: no shards
                     8: [artifact("nightly-shard-0-a1", expired=True), artifact("nightly-shard-summary-0-a1")],
                     7: [artifact("nightly-shard-0-a1")],
                     6: [artifact("other")] * 100 + [artifact("nightly-shard-3-a2")],
                     5: [artifact("nightly-shard-0-a1")]}
        asked = []

        def get(path):
            asked.append(path)
            if path.startswith("actions/workflows/nightly.yml/runs?branch=main&status=completed"):
                return {"workflow_runs": runs}
            match = re.fullmatch(r"actions/runs/(\d+)/artifacts\?per_page=100&page=(\d+)", path)
            found = artifacts[int(match.group(1))]
            page = int(match.group(2))
            return {"artifacts": found[(page - 1) * 100:page * 100]}

        self.assertEqual(parity.nightly_run(get), {"run_id": 6, "attempt": 2, "sha": "6" * 40})
        self.assertIn("actions/runs/6/artifacts?per_page=100&page=2", asked)
        self.assertFalse(any(path.startswith("actions/runs/7/") for path in asked))
        runs[3]["run_attempt"] = 1                     # the shard is of a later attempt than the run names
        self.assertEqual(parity.nightly_run(get)["run_id"], 5)
        del runs[3:]
        self.assertIsNone(parity.nightly_run(get))

    def test_command_writes_the_result_and_the_coverage(self):
        sha = self.repo.commits[0]
        self.publish(snapshot(sha), sha)
        shards = nightly_shards(self.folder / "n1", sha, snapshot(sha))

        def run(folder):
            out = self.folder / "output.txt"
            out.write_text("")
            done = subprocess.run([sys.executable, "-B", str(HERE.parent / "parity.py"), "compare-nightly",
                                   "--shards", str(folder), "--attempt", "1", "--sha", sha,
                                   "--checkout", str(self.repo.path),
                                   "--remote", str(self.remote), "--report", str(self.folder / "report.txt")],
                                  capture_output=True, text=True,
                                  env=os.environ | ENV | {"GITHUB_OUTPUT": str(out), "READ_TOKEN": ""})
            return done, out.read_text()

        done, written = run(shards)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(written, "result=equal\ncompared=2\nfiles=2\n")
        done, written = run(nightly_shards(self.folder / "n2", sha, snapshot(sha, b_pct=1.0)))
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("result=differs\n", written)
        self.assertIn("src/b.cpp", (self.folder / "report.txt").read_text())
        done, written = run(nightly_shards(self.folder / "n3", sha, snapshot(sha), only=[1]))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(written, "result=inconclusive\n")
        self.assertIn("Inconclusive: expected every shard", done.stdout)


class FakeIssues:
    def __init__(self):
        self.issues, self.comments, self.labels = {}, [], set()

    def call(self, method, path, body=None):
        if method == "GET" and path.startswith("issues?"):
            return [dict(i) for _, i in sorted(self.issues.items())] if "page=1" in path else []
        if method == "GET" and path.startswith("labels/"):
            if path[7:] not in self.labels:
                import urllib.error
                raise urllib.error.HTTPError(path, 404, "nf", {}, None)
            return {}
        if method == "POST" and path == "labels":
            self.labels.add(body["name"])
            return {}
        if method == "POST" and path == "issues":
            number = len(self.issues) + 1
            self.issues[number] = {"number": number, "state": "open", "title": body["title"], "body": body["body"]}
            return self.issues[number]
        if method == "POST" and path.endswith("/comments"):
            self.comments.append((int(path.split("/")[1]), body["body"]))
            return {}
        if method == "PATCH":
            self.issues[int(path.split("/")[1])].update(body)
            return {}
        raise AssertionError((method, path))


class AlarmTests(unittest.TestCase):
    def run_alarm(self, api, *argv):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(alarm.main(list(argv), api=api), 0)
        return out.getvalue()

    def test_one_issue_per_kind_open_update_close_reopen(self):
        api = FakeIssues()
        self.assertIn("opened issue #1", self.run_alarm(api, "raise", "state-publish", "--detail", "expected a, found b"))
        self.assertIn("alarm", api.labels)
        self.assertIn("updated", self.run_alarm(api, "raise", "state-publish", "--detail", "expected a, found c"))
        self.assertEqual(len(api.issues), 1)
        self.assertIn("found c", api.issues[1]["body"])
        self.assertIn("opened issue #2", self.run_alarm(api, "raise", "state-parity"))
        self.assertIn("closed issue #1", self.run_alarm(api, "clear", "state-publish"))
        self.assertEqual(api.issues[1]["state"], "closed")
        self.assertIn("nothing open", self.run_alarm(api, "clear", "state-publish"))
        self.assertIn("reopened issue #1", self.run_alarm(api, "set", "state-publish", "--failed", "true"))
        self.assertEqual(api.issues[1]["state"], "open")
        self.assertEqual(len(api.issues), 2)

    def test_no_word_gate_in_issue_text(self):
        for kind in alarm.KINDS:
            text = alarm.body(kind, "x", "") + alarm.KINDS[kind][0]
            self.assertNotRegex(text.lower(), r"\bgate\b")


class FakeRuns:
    def __init__(self, runs, artifacts=()):
        self.runs = runs
        self.artifacts = list(artifacts)

    def get(self, path):
        if "/artifacts?" in path:
            return {"artifacts": self.artifacts}
        return {"workflow_runs": self.runs}


def run(i, status="completed", conclusion="success", sha="1" * 40, created="2001-01-03T10:00:00Z"):
    return {"id": i, "run_attempt": 1, "status": status, "conclusion": conclusion, "head_sha": sha,
            "head_branch": "main", "event": "push", "path": resolve.WORKFLOW, "created_at": created}


class ResolveTests(unittest.TestCase):
    def test_workflow_run_event(self):
        env = {"RUN_SHA": "1" * 40, "RUN_CONCLUSION": "success", "RUN_BRANCH": "main", "RUN_EVENT": "push",
               "RUN_PATH": resolve.WORKFLOW, "RUN_ID": "5", "RUN_ATTEMPT": "2"}
        self.assertEqual(resolve.from_workflow_run(env)["action"], "publish")
        self.assertEqual(resolve.from_workflow_run(env | {"RUN_CONCLUSION": "failure"})["action"], "measure-failed")
        self.assertEqual(resolve.from_workflow_run(env | {"RUN_CONCLUSION": "cancelled"})["action"], "wait")
        self.assertEqual(resolve.from_workflow_run(env | {"RUN_BRANCH": "other"})["action"], "ignore")
        self.assertEqual(resolve.from_workflow_run(env | {"RUN_EVENT": "repository_dispatch"})["action"], "publish")
        self.assertEqual(resolve.from_workflow_run(env | {"RUN_EVENT": "pull_request"})["action"], "ignore")

    def test_schedule_fallback(self):
        main = "1" * 40
        self.assertEqual(resolve.from_main(FakeRuns([run(1)]), main, 60)["run_id"], "1")
        newest_failed = [run(1), run(2, conclusion="failure", created="2001-01-03T11:00:00Z")]
        self.assertEqual(resolve.from_main(FakeRuns(newest_failed), main, 60)["action"], "measure-failed")
        self.assertEqual(resolve.from_main(FakeRuns([run(3, status="in_progress")]), main, 60)["action"], "wait")
        self.assertEqual(resolve.from_main(FakeRuns([]), main, 60)["action"], "wait")
        self.assertEqual(resolve.from_main(FakeRuns([]), main, 4 * 3600)["action"], "stale")
        found = resolve.from_main(FakeRuns([run(1)]), main, 60)
        with_artifact = FakeRuns([], [{"name": "bfme-numeric-main-state-1", "expired": False}])
        self.assertEqual(resolve.require_artifact(with_artifact, found)["action"], "publish")
        skipped = resolve.require_artifact(FakeRuns([], []), found)
        self.assertEqual(skipped["action"], "wait")
        self.assertIn("without artifact", skipped["why"])
        cancelled_then_ok = [run(1), run(2, conclusion="cancelled", created="2001-01-03T11:00:00Z")]
        self.assertEqual(resolve.from_main(FakeRuns(cancelled_then_ok), main, 60)["run_id"], "1")


class ResolveStalenessTests(unittest.TestCase):
    def test_recent_no_artifact_stays_wait(self):
        main = "1" * 40
        found = resolve.from_main(FakeRuns([run(1)]), main, 60)
        self.assertEqual(found["action"], "publish")
        no_artifact = resolve.require_artifact(FakeRuns([], []), found, age_seconds=60)
        self.assertEqual(no_artifact["action"], "wait")
        self.assertIn("without artifact", no_artifact["why"])

    def test_old_no_artifact_raises_stale(self):
        main = "1" * 40
        found = resolve.from_main(FakeRuns([run(1)]), main, 60)
        self.assertEqual(found["action"], "publish")
        stale = resolve.require_artifact(FakeRuns([], []), found, age_seconds=4 * 3600)
        self.assertEqual(stale["action"], "stale")
        self.assertIn("no published measurement", stale["why"])

    def test_old_with_artifact_publishes(self):
        main = "1" * 40
        found = resolve.from_main(FakeRuns([run(1)]), main, 4 * 3600)
        self.assertEqual(found["action"], "publish")
        with_artifact = FakeRuns([], [{"name": "bfme-numeric-main-state-1", "expired": False}])
        result = resolve.require_artifact(with_artifact, found, age_seconds=4 * 3600)
        self.assertEqual(result["action"], "publish")


class Interface(unittest.TestCase):
    def test_measuring_workflow_name_and_artifact(self):
        """The publisher follows the measuring workflow by name and reads its artifact by name."""
        text = (ROOT / ".github/workflows/state.yml").read_text()
        self.assertIn("name: Measure protected main state", text)
        self.assertIn("bfme-numeric-main-state-${{ github.run_attempt }}", text)
        self.assertIn("state.json", text)
        mine = (ROOT / ".github/workflows/state-publish.yml").read_text()
        self.assertIn('workflows: ["Measure protected main state"]', mine)
        self.assertIn("bfme-numeric-main-state-${{ steps.resolve.outputs.attempt }}", mine)


class WriteJobs:
    def assert_main_only(self, text, name):
        """Every job that holds a write permission runs only on refs/heads/main; every checkout can read."""
        jobs = re.split(r"(?m)^  (?=[a-z-]+:\n)", text.split("\njobs:\n", 1)[1])
        for job in filter(None, jobs):
            if re.search(r": write", job):
                self.assertIn("github.ref == 'refs/heads/main'", job, f"{name}: {job.splitlines()[0]}")
            if "actions/checkout" in job:
                self.assertRegex(job, r"contents: (read|write)", f"{name}: {job.splitlines()[0]}")


class WorkflowRules(unittest.TestCase, WriteJobs):
    FILES = [ROOT / ".github/workflows/state-publish.yml", ROOT / ".github/workflows/state-parity.yml"]

    def test_rules(self):
        for path in self.FILES:
            text = path.read_text()
            self.assertRegex(text, r"(?m)^permissions: \{\}$", path.name)
            for line in re.findall(r"uses: (\S+)", text):
                if line.startswith("./.github/workflows/"):
                    continue
                self.assertRegex(line, r"@[0-9a-f]{40}$", f"{path.name}: action not pinned: {line}")
            self.assertNotIn("secrets.", text, path.name)
            self.assertNotIn("pull_request", text, path.name)
            self.assert_main_only(text, path.name)
            self.assertNotRegex(text.lower(), r"\bgate\b")
            for block in re.findall(r"persist-credentials: (\S+)", text):
                self.assertEqual(block, "false")

    def test_only_the_measuring_job_uses_the_compiler_image(self):
        expected = {"state-publish.yml": 0, "state-parity.yml": 1, "progress.yml": 0}
        for name, boat in expected.items():
            text = (ROOT / ".github/workflows" / name).read_text()
            labels = re.findall(r"runs-on: (.+)", text)
            self.assertEqual(sum(label.startswith("boat") for label in labels), boat, f"{name}: {labels}")
            standard = "'${{ vars.BFME_STATE_PUBLISH_RUNNER || ''ubuntu-24.04'' }}'"
            self.assertEqual(sum(label == standard for label in labels), len(labels) - boat, f"{name}: {labels}")

    def test_measuring_workflow_can_call_the_publisher(self):
        text = (ROOT / ".github/workflows/state-publish.yml").read_text()
        for item in ("  workflow_call:\n", "measured_run_id:", "measured_attempt:", "measured_conclusion:",
                     "RUN_ID: '${{ github.event.workflow_run.id || inputs.measured_run_id }}'",
                     "RUN_CONCLUSION: '${{ github.event.workflow_run.conclusion || inputs.measured_conclusion }}'",
                     "EVENT: '${{ inputs.measured_run_id && ''workflow_run'' || github.event_name }}'"):
            self.assertIn(item, text)

    def test_state_parity_full_mode_uses_seed_budget(self):
        text = (ROOT / ".github/workflows/state-parity.yml").read_text()
        self.assertIn("STATE_SEED_BUDGET:", text)
        self.assertIn("BFME_STATE_SEED=true", text)

    def test_state_parity_reads_the_nightly_every_night_and_measures_only_by_hand(self):
        import yaml
        text = (ROOT / ".github/workflows/state-parity.yml").read_text()
        jobs = yaml.safe_load(text)["jobs"]
        self.assertEqual(list(jobs), ["target", "nightly", "measure", "compare", "alarms"])
        standard = "${{ vars.BFME_STATE_PUBLISH_RUNNER || 'ubuntu-24.04' }}"
        self.assertEqual(jobs["nightly"]["runs-on"], standard)
        self.assertEqual(jobs["nightly"]["if"], "needs.target.outputs.mode == 'nightly'")
        self.assertEqual(jobs["nightly"]["permissions"], {"contents": "read", "actions": "read"})
        self.assertEqual(jobs["measure"]["if"], "needs.target.outputs.mode != 'nightly'")
        self.assertTrue(jobs["measure"]["runs-on"].startswith("boat"))
        self.assertEqual(jobs["compare"]["needs"], ["target", "measure"])
        self.assertEqual(jobs["alarms"]["needs"], ["target", "nightly", "measure", "compare"])
        # the scheduled run and a plain manual run read the nightly; only a ticked input measures on the compiler image
        mode = jobs["target"]["steps"][0]
        self.assertEqual(mode["id"], "mode")
        self.assertEqual(mode["env"], {"FULL": "${{ inputs.full }}", "SAMPLE": "${{ inputs.sample }}"})
        self.assertIn('if [ "$FULL" = "true" ]; then mode=full; elif [ "$SAMPLE" = "true" ]; then mode=sample; '
                      "else mode=nightly; fi", mode["run"])
        for step in jobs["target"]["steps"][1:]:
            self.assertEqual(step.get("if"), "steps.mode.outputs.mode != 'nightly'", step.get("name"))
        inputs = yaml.safe_load(text)[True]["workflow_dispatch"]["inputs"]
        self.assertEqual({name: value["default"] for name, value in inputs.items()}, {"sample": False, "full": False})
        steps = jobs["nightly"]["steps"]
        checkout = steps[0]["with"]
        self.assertEqual((checkout["fetch-depth"], checkout["filter"], checkout["persist-credentials"]),
                         (0, "blob:none", False))
        uses = [step.get("uses", "") for step in steps]
        self.assertEqual(sum(u.startswith("actions/download-artifact@") for u in uses), 1)
        download = next(step for step in steps if step.get("uses", "").startswith("actions/download-artifact@"))
        self.assertEqual(download["with"]["run-id"], "${{ steps.run.outputs.run_id }}")
        self.assertEqual(download["with"]["pattern"], "nightly-shard-[0-9]*-a*")
        joined = "\n".join(step.get("run", "") for step in steps)
        self.assertIn("ci/state/parity.py nightly-run", joined)
        self.assertIn("ci/state/parity.py compare-nightly", joined)
        # the shards are checked against the commit of the run that was selected, not against each other only
        compare = next(step for step in steps if step.get("id") == "compare")
        self.assertEqual(compare["env"]["NIGHTLY_SHA"], "${{ steps.run.outputs.sha }}")
        self.assertIn('--attempt "$ATTEMPT" --sha "$NIGHTLY_SHA" --checkout .', compare["run"])
        self.assertIn("sha256sum -c --quiet bundle.sha256", joined)
        self.assertNotIn("compare_main.py", joined)
        self.assertIn("needs.compare.outputs.result || needs.nightly.outputs.result", text)

    def test_require_artifact_checks_published_state_age_even_when_main_is_fresh(self):
        class StubApi:
            def __init__(self, state_date):
                self.state_date = state_date
            def get(self, path):
                if path.startswith("actions/runs/"):
                    return {"artifacts": []}
                if path == "commits/state":
                    return {"commit": {"committer": {"date": self.state_date}}}
                raise KeyError(path)
        result = {"action": "publish", "run_id": "99", "attempt": "1", "sha": "a" * 40}
        import datetime as _dt
        now_ts = int(_dt.datetime(2027, 1, 15, 8, 0, 0, tzinfo=_dt.timezone.utc).timestamp())
        out_stale = resolve.require_artifact(StubApi("2027-01-15T00:00:00Z"), result, age_seconds=60, now=now_ts)
        self.assertEqual(out_stale["action"], "stale")
        out_fresh = resolve.require_artifact(StubApi("2027-01-15T07:30:00Z"), result, age_seconds=60, now=now_ts)
        self.assertEqual(out_fresh["action"], "wait")

    def test_all_workflows_enforce_sha_pins_and_permission_boundaries(self):
        actions_write_allowed = {"state.yml", "state-seed-refresh.yml"}
        for path in sorted((ROOT / ".github/workflows").glob("*.yml")):
            text = path.read_text(encoding="utf-8")
            self.assertRegex(text, r"(?m)^permissions: \{\}$", path.name)
            self.assertNotIn("id-token:", text, path.name)
            for ref in re.findall(r"(?m)^\s*(?:-\s*)?uses:\s*(\S+)", text):
                if not ref.startswith("./.github/workflows/"):
                    self.assertRegex(ref, r"@[0-9a-f]{40}$", f"{path.name}: unpinned action {ref}")
            if "actions: write" in text:
                self.assertIn(path.name, actions_write_allowed, f"unexpected actions: write in {path.name}")


if __name__ == "__main__":
    unittest.main()
