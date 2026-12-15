"""Offline tests for the progress card, the worklist inputs and the progress branch.

Run from the repository root:  python3 -B -m unittest discover -s ci/progress/tests -v
"""
import csv
import filecmp
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))

import branch  # noqa: E402
import card  # noqa: E402
import worklists  # noqa: E402
sys.path.insert(0, str(ROOT / "ci/state/tests"))
from test_state import WriteJobs  # noqa: E402
from layout import Refused, split  # noqa: E402

ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@users.noreply.github.com",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@users.noreply.github.com",
       "GIT_AUTHOR_DATE": "1763600000 +0000", "GIT_COMMITTER_DATE": "1763600000 +0000",
       "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
TU = "src/Code/GameEngine/Source/Common/Foo.cpp"


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                          env=os.environ | ENV, check=True).stdout.strip()


class Tiny(unittest.TestCase):
    """One source file owning two functions of class Foo, declared in a real header."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "main"
        files = {
            "config/map.json": json.dumps({"objects": [{"object_id": "O1", "tu": TU}], "rows": [
                {"rva": "0x00401000", "size": 100, "role": "owned", "object": "O1", "name": "?f@Foo@@QAEXXZ"},
                {"rva": "0x00401100", "size": 50, "role": "owned", "object": "O1", "name": "?g@Foo@@QAEXXZ"}]}),
            "include/Foo.h": "class Foo {\npublic:\n  void f();\n  void g();\n};\n",
            TU: '#include "Foo.h"\nvoid Foo::f() {}\n',
            "expected/Code/GameEngine/Source/Common/Foo.cpp.json": "{}\n",
        }
        for rel, text in files.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text(text)
        git(self.root.parent, "init", "-q", "-b", "main", str(self.root))
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "tiny")
        self.main = git(self.root, "rev-parse", "HEAD")
        tree = git(self.root, "rev-parse", "HEAD^{tree}")
        snap = {"schema": 1, "sha": self.main, "checker": "a" * 64, "tus": {TU: {
            "rows": {"0x00401000": ["MATCH", 100], "0x00401100": ["PARTIAL", 40.0]},
            "proven": ["0x00401000"], "verified": False, "error": False, "gate_sha256": []}}}
        self.state = split(snap, tree)

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, nightly=None, history=(), game=None):
        return card.build(self.root, self.state.__getitem__, nightly, list(history), game)


class CardTests(Tiny):
    def test_figures_follow_the_definitions(self):
        files, down = self.build()
        point = json.loads(files["card.json"])
        self.assertEqual(point["matched"], [100, 150])
        self.assertEqual(point["proven"], [100, 150])
        self.assertEqual(point["finished"], [1, 2])
        self.assertIsNone(point["linking"])
        self.assertEqual(point["subsystems"], {"GameEngine / Common": [100, 150]})
        self.assertEqual(down, [])
        text = files["README.md"].decode()
        self.assertIn("66.7% (100 of 150 bytes)", text)
        self.assertIn("- Starts: not run yet", text)
        self.assertIn("Linking**: `░░░░░░░░░░░░░░░░░░░░` not measured yet", text)
        for key, label, meaning in card.BARS:
            self.assertIn(meaning, text)
        self.assertNotRegex(text.lower(), r"\bgate\b")


    def test_nightly_and_linking(self):
        nightly = {"sha": "c" * 40, "date": "2001-01-04", "starts": True, "menu": True, "skirmish": False,
                   "simulation_equal": True, "equal_frames": 9000, "save_load": None, "control_caught": True,
                   "provided_required_symbols": [900, 1000]}
        files, _ = self.build(nightly)
        text = files["README.md"].decode()
        self.assertIn("- Starts: passed", text)
        self.assertIn("- Plays a skirmish: failed", text)
        self.assertIn("- Equals the original game for 9,000 frames: passed", text)
        self.assertIn("- Saves and loads: not run yet", text)
        self.assertIn("90.0% (900 of 1,000 names)", text)


    def test_headline_order_date_and_picture(self):
        files = self.build({"sha": "e" * 40, "date": "2030-01-09", "result": "partial",
                            "provided_required_symbols": [7, 10]})[0]
        text = files["README.md"].decode()
        self.assertLess(text.index("**Byte match**"), text.index("**Linking**"))
        self.assertLess(text.index("**Linking**"), text.index("**Code proven**"))
        self.assertIn("Measured **9 January 2030**.", text)  # the nightly is newer than the commit
        self.assertIn("70.0% (7 of 10 names)", text)
        svg = files["detail.svg"].decode()
        self.assertIn("Measured 9 January 2030", svg)
        self.assertLess(svg.index(">Byte match<"), svg.index(">Linking<"))
        self.assertIn('font-size="24" font-weight="600">Byte match<', svg)
        self.assertIn('font-size="19" font-weight="600">Code proven<', svg)
        self.assertIn("prefers-color-scheme: dark", svg)
        self.assertIn('<rect class="bg"', svg)
        plain = self.build()[0]
        self.assertIn("Not measured yet: the daily build will report this figure.\n", plain["README.md"].decode())
        self.assertNotIn("links the game", plain["README.md"].decode())
        # The nightly measured another commit: its Linking value is attributed to that build.
        self.assertIn(f"Measured by the daily build of commit [`{'e' * 12}`]", text)
        self.assertIn("(9 January 2030), which can be newer or older", text)
        self.assertIn("| 70.00% (build `eeeeeee`) |", text)
        self.assertIn("7 of 10 names · daily build of 9 January 2030", svg)
        point = json.loads(files["card.json"])
        self.assertEqual(point["linking_main"], "e" * 40)
        # Same commit: no build label in the history table.
        same = self.build({"sha": self.main, "date": "2030-01-09", "result": "partial",
                           "provided_required_symbols": [7, 10]})[0]["README.md"].decode()
        self.assertNotIn("(build `", same)
        self.assertIn(">not measured yet<", plain["detail.svg"].decode())


    def test_front_picture_from_measurements(self):
        files = self.build()[0]
        svg = files["progress.svg"].decode()
        self.assertIn(">BYTE MATCH<", svg)
        self.assertIn(">66.7%<", svg)
        self.assertIn("not measured yet; the daily build will report it", svg)
        self.assertIn("inside the original game (not run yet)", svg)
        self.assertIn(">1<", svg)  # functions finished
        self.assertIn("· measured by machine, daily at noon ET", svg)
        self.assertIn("prefers-color-scheme: light", svg)
        self.assertIn("Byte match", files["detail.svg"].decode())
        # No nightly: the state's file count is never shown as files compiled.
        self.assertIn('x="592" y="286" font-size="24" font-weight="700">—</text>', svg)
        self.assertIn("compared with the game every day (not run yet)", svg)
        night = {"sha": "f" * 40, "date": "2030-01-09", "result": "pass", "simulation_equal": True,
                 "files_substituted": 366, "compile": {"compiled": 3253, "files": 3253, "fully_matching": 407},
                 "provided_required_symbols": [5137, 8267]}
        # The nightly's own game fields are not the source of the identical-files figure any more.
        svg = self.build(night)[0]["progress.svg"].decode()
        self.assertIn(">62.1%<", svg)
        self.assertIn("of the names a full game needs: 5,137 of 8,267", svg)
        self.assertIn("inside the original game (not run yet)", svg)
        self.assertIn('font-weight="700">3,253</text>', svg)
        self.assertIn("9 Jan 2030 · measured by machine", svg)
        game = self.game(date="2030-01-08")
        svg = self.build(night, game=game)[0]["progress.svg"].decode()
        self.assertIn('font-weight="700">366</text>', svg)
        self.assertIn("in the game, run privately 8 Jan 2030", svg)

    def game(self, **change):
        # The shape the nightly's result.py game_record() writes (schema bfme2-nightly-game/1).
        record = {"schema": "bfme2-nightly-game/1", "sha": self.main, "date": "2030-01-08", "public_run_id": 123,
                  "run_url": "https://github.com/Open-BFME/BFME2-Rebuild/actions/runs/123",
                  "files_substituted": 366, "functions": 6187, "starts": True, "menu": True, "skirmish": True,
                  "simulation_equal": True, "equal_frames": 9000, "save_load": True, "control_caught": True,
                  "result": "pass", "headline": "plays", "image_sha256": "0" * 64,
                  "tests": {"skirmish": {"status": "pass", "frames_compared": 9000, "frames_equal": 9000,
                                         "first_divergent_frame": None}}}
        record.update(change)
        return record


    def test_corrupt_state_is_refused(self):
        path = "files/" + TU + ".json"
        self.state[path] = self.state[path] + b" "
        with self.assertRaisesRegex(Refused, r"expected .* to hash to"):
            self.build()


class BranchTests(Tiny):

    def test_fetch_refuses_a_different_tip(self):
        git(self.root, "branch", "progress", self.main)
        repo = branch.store.Git(Path(self.tmp.name) / "scratch.git", str(self.root))
        with self.assertRaisesRegex(Refused, "fetch refs/heads/progress: expected"):
            branch.store.fetch(repo, "a" * 40, branch.PROGRESS)


    def test_write_is_deterministic_and_idempotent(self):
        out = Path(self.tmp.name) / "out"
        out.mkdir()
        (out / "README.md").write_text("x\n")
        commits = []
        for name in ("r1.git", "r2.git"):
            remote = Path(self.tmp.name) / name
            git(self.tmp.name, "init", "-q", "--bare", str(remote))
            commits.append(branch.write(out, self.main, self.root, str(remote), "", out=lambda *_: None))
        self.assertEqual(commits[0], commits[1])
        lines = []
        again = branch.write(out, self.main, self.root, str(Path(self.tmp.name) / "r1.git"), "", out=lines.append)
        self.assertEqual(again, commits[0])
        self.assertIn("Unchanged", lines[0])


class ForcerExportTests(unittest.TestCase):
    """branch.export_nightly hands the card only the emission-forcers file latest.json names, for its own commit."""

    def nightly(self, folder, files):
        remote = Path(folder) / "n.git"
        git(folder, "init", "-q", "--bare", str(remote))
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(folder) / "idx"), **ENV)
        for path, data in files.items():
            blob = subprocess.run(["git", "--git-dir", str(remote), "hash-object", "-w", "--stdin"], input=data,
                                  capture_output=True, check=True).stdout.decode().strip()
            subprocess.run(["git", "--git-dir", str(remote), "update-index", "--add", "--cacheinfo",
                            f"100644,{blob},{path}"], env=env, check=True)
        tree = subprocess.run(["git", "--git-dir", str(remote), "write-tree"], env=env, capture_output=True,
                              check=True).stdout.decode().strip()
        tip = subprocess.run(["git", "--git-dir", str(remote), "commit-tree", tree], input=b"n\n", env=env,
                             capture_output=True, check=True).stdout.decode().strip()
        return branch.store.Git(remote, str(remote)), tip

    def test_only_the_named_file_for_its_commit_is_exported(self):
        import hashlib
        sha = "a" * 40
        forcers = json.dumps({"schema": "bfme2-emission-forcers/1", "revision": sha}).encode()
        named = {"schema": "bfme2-emission-forcers/1", "revision": sha,
                 "file_sha256": hashlib.sha256(forcers).hexdigest()}
        latest = {"sha": sha, "provided_required_symbols": [1, 2], "link_census": {"emission_forcers": named}}
        cases = ((latest, forcers, True),
                 (latest, forcers + b"\n", False),                                   # a different file
                 (dict(latest, sha="b" * 40), forcers, False),                        # another night's record
                 (dict(latest, link_census={"emission_forcers": named, "refused": "x"}), forcers, False),
                 (dict(latest, link_census={}), forcers, False))                      # a night without the audit
        for i, (record, data, expect) in enumerate(cases):
            with tempfile.TemporaryDirectory() as folder:
                git_, tip = self.nightly(folder, {"latest.json": json.dumps(record).encode(),
                                                  "emission-forcers.json": data})
                target = Path(folder) / "in"
                target.mkdir()
                branch.export_nightly(git_, tip, target)
                self.assertEqual((target / "emission-forcers.json").is_file(), expect, i)
                self.assertTrue((target / "nightly.json").is_file())
                self.assertFalse((target / "linking.json").exists())


class WorklistTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "main"
        self.root.mkdir()
        (self.root / "worklist").mkdir()
        (self.root / "worklist/generate.py").write_bytes((ROOT / "worklist/generate.py").read_bytes())

    def tearDown(self):
        self.tmp.cleanup()

    def _init_repo(self, files):
        for rel, text in files.items():
            target = self.root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
        git(self.root.parent, "init", "-q", "-b", "main", str(self.root))
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "fixture")
        return git(self.root, "rev-parse", "HEAD"), git(self.root, "rev-parse", "HEAD^{tree}")

    def _read_tsv(self, path):
        lines = Path(path).read_text(encoding="utf-8").splitlines()
        return lines[0], list(csv.DictReader(lines[1:], delimiter="\t"))

    def test_regenerate_writes_all_views_and_ranks_high_bytes_and_unk(self):
        alpha = "src/Code/GameEngine/Source/Common/Alpha.cpp"
        beta = "src/Code/GameEngine/Source/Common/Beta.cpp"
        gamma = "src/Code/GameEngine/Source/Common/Gamma.cpp"
        done = "src/Code/GameEngine/Source/Common/Done.cpp"
        unk1 = "src/unk/O00001000.cpp"
        unk2 = "src/unk/O00002000.cpp"
        unk3 = "src/unk/O00003000.cpp"
        donor_alpha = "reference/CnC_Generals_Zero_Hour/GeneralsMD/Code/GameEngine/Source/Common/Alpha.cpp"
        donor_gamma = "reference/CnC_Generals_Zero_Hour/GeneralsMD/Code/GameEngine/Source/Common/GammaOld.cpp"
        ledger = {
            "objects": [
                {"object_id": "OA", "tu": alpha},
                {"object_id": "OB", "tu": beta},
                {"object_id": "OG", "tu": gamma},
                {"object_id": "OD", "tu": done},
                {"object_id": "O1", "tu": unk1},
                {"object_id": "O2", "tu": unk2},
                {"object_id": "O3", "tu": unk3},
            ],
            "rows": [
                {"rva": "0x00401000", "size": 100, "role": "owned", "object": "OA", "name": "?m@Alpha@@QAEXXZ"},
                {"rva": "0x00401100", "size": 150, "role": "owned", "object": "OA", "name": "?u@Alpha@@QAEXXZ"},
                {"rva": "0x00401200", "size": 50, "role": "owned", "object": "OA", "name": "?p@Alpha@@QAEXXZ"},
                {"rva": "0x00402000", "size": 100, "role": "owned", "object": "OB", "name": "?m@Beta@@QAEXXZ"},
                {"rva": "0x00402100", "size": 200, "role": "owned", "object": "OB", "name": "?u@Beta@@QAEXXZ"},
                {"rva": "0x00403000", "size": 100, "role": "owned", "object": "OG", "name": "?u@Gamma@@QAEXXZ"},
                {"rva": "0x00404000", "size": 100, "role": "owned", "object": "OD", "name": "?m@Done@@QAEXXZ"},
                {"rva": "0x00501000", "size": 300, "role": "owned", "object": "O1",
                 "name": "?Get@GeneralAllocator@Allocator@EA@@QAEHXZ"},
                {"rva": "0x00501200", "size": 200, "role": "owned", "object": "O1",
                 "name": "?Alloc@GeneralAllocator@Allocator@EA@@QAEPAXI@Z"},
                {"rva": "0x00502000", "size": 200, "role": "owned", "object": "O2",
                 "name": "?rva00502000@Rva00502000@@QAEXXZ"},
                {"rva": "0x00503000", "size": 120, "role": "owned", "object": "O3", "name": "_VP6_DecodeFrame"},
                {"rva": "0x00503100", "size": 30, "role": "owned", "object": "O3",
                 "name": "?clear@?$BitFlags@$0CEP@W4ModelConditionFlagType@@@@QAEXI@Z"},
            ],
        }
        files = {
            "config/map.json": json.dumps(ledger),
            "include/Alpha.h": "class Alpha {\npublic:\n  void m();\n  void u();\n  void p();\n};\n",
            alpha: '#include "Alpha.h"\nvoid Alpha::m() {}\n',
            beta: "void beta_stub() {}\n",
            gamma: "// empty\n",
            done: "void done_ok() {}\n",
            unk1: "// unk1\n",
            unk2: "// unk2\n",
            unk3: "// unk3\n",
            donor_alpha: "void Alpha::u() {}\n",
            donor_gamma: "void Gamma::u() {}\n",
            "worklist/unwritten_with_zero_hour_counterpart.tsv": (
                "# measured_utc=2026-11-21T08:51:16Z revision=3c9a31dc20\n"
                "rva\tfunction\towner_file\tsize_bytes\tzero_hour_file\tzero_hour_line\t"
                "zero_hour_function\treference_kind\tlink_referrers\tready_at_snapshot\tbody_check\n"
                f"0x00403000\tGamma::u\t{gamma}\t100\t{donor_gamma}\t1\tGamma::u\tdef\t0\tyes\tnone-found\n"
            ),
            "worklist/link_ranked.tsv": (
                "# measured_utc=2026-11-21T08:43:27Z revision=b3c2c33092\n"
                "referrers\tstate\trva\tfile\tsymbol\tfirst_referrer\tbody_check\n"
                f"7\towned:MISSING\t0x00501000\t{unk1}\t?Get@GeneralAllocator@Allocator@EA@@QAEHXZ\t{alpha}\tnone-found\n"
            ),
        }
        main_sha, tree = self._init_repo(files)
        snap = {
            "schema": 1, "sha": main_sha, "checker": "a" * 64,
            "tus": {
                alpha: {"rows": {"0x00401000": ["MATCH", 100], "0x00401100": ["MISSING", 0],
                                 "0x00401200": ["PARTIAL", 50.0]},
                        "proven": ["0x00401000"], "verified": False, "error": False, "gate_sha256": []},
                beta: {"rows": {"0x00402000": ["MATCH", 100], "0x00402100": ["MISSING", 0]},
                       "proven": [], "verified": False, "error": False, "gate_sha256": []},
                gamma: {"rows": {"0x00403000": ["MISSING", 0]},
                        "proven": [], "verified": False, "error": False, "gate_sha256": []},
                done: {"rows": {"0x00404000": ["MATCH", 100]},
                       "proven": ["0x00404000"], "verified": True, "error": False, "gate_sha256": []},
                unk1: {"rows": {"0x00501000": ["MISSING", 0], "0x00501200": ["MISSING", 0]},
                       "proven": [], "verified": False, "error": False, "gate_sha256": []},
                unk2: {"rows": {"0x00502000": ["MISSING", 0]},
                       "proven": [], "verified": False, "error": False, "gate_sha256": []},
                unk3: {"rows": {"0x00503000": ["MISSING", 0], "0x00503100": ["MISSING", 0]},
                       "proven": [], "verified": False, "error": False, "gate_sha256": []},
            },
        }
        state = split(snap, tree)
        out = Path(self.tmp.name) / "out"
        worklists.regenerate(self.root, main_sha, state.__getitem__, out, report=lambda *_: None)
        self.assertEqual(sorted(p.name for p in out.iterdir() if p.is_file()), sorted(worklists.OUTPUTS))

        hdr_top, top_rows = self._read_tsv(out / "top250_high_bytes.tsv")
        self.assertIn("total_unmatched_tus=6", hdr_top)
        self.assertIn("top_unmatched_bytes=1350", hdr_top)
        self.assertEqual(list(top_rows[0].keys()), [
            "rank", "tu", "unmatched_bytes", "total_bytes", "matched_pct",
            "unwritten_funcs", "largest_func_bytes", "has_zh_counterpart", "category",
        ])
        # Tie-break verification at 200 B: Beta (proven_gap=300) > Alpha (proven_gap=200, named) > unk2 (proven_gap=200, unk)
        self.assertEqual([r["tu"] for r in top_rows], [unk1, beta, alpha, unk2, unk3, gamma])
        self.assertEqual([r["rank"] for r in top_rows], ["1", "2", "3", "4", "5", "6"])
        by_tu = {r["tu"]: r for r in top_rows}
        self.assertEqual(by_tu[alpha]["matched_pct"], "33.3")
        self.assertEqual(by_tu[alpha]["unwritten_funcs"], "1")
        self.assertEqual(by_tu[alpha]["largest_func_bytes"], "150")
        self.assertEqual(by_tu[alpha]["has_zh_counterpart"], "yes")
        self.assertEqual(by_tu[alpha]["category"], "named")
        self.assertEqual(by_tu[beta]["has_zh_counterpart"], "no")
        self.assertEqual(by_tu[gamma]["has_zh_counterpart"], "yes")
        self.assertEqual(by_tu[unk1]["category"], "unk")

        hdr_unk, unk_rows = self._read_tsv(out / "bfme2_unk_top.tsv")
        self.assertIn("total_unk_unmatched_tus=3", hdr_unk)
        self.assertIn("top_unk_unmatched_bytes=850", hdr_unk)
        self.assertEqual(list(unk_rows[0].keys()), [
            "rank", "tu", "inferred_class", "unmatched_bytes", "total_bytes", "matched_pct",
            "unwritten_funcs", "largest_func_bytes", "link_referrers_waiting", "has_zh_counterpart",
        ])
        self.assertEqual([r["tu"] for r in unk_rows], [unk1, unk2, unk3])
        self.assertEqual([r["inferred_class"] for r in unk_rows],
                         ["EA::Allocator::GeneralAllocator", "unidentified", "VP6_*"])
        self.assertEqual([r["link_referrers_waiting"] for r in unk_rows], ["7", "0", "0"])

        hdr_files, file_rows = self._read_tsv(out / "files.tsv")
        self.assertIn("finished_files=1", hdr_files)
        self.assertEqual(list(file_rows[0].keys()), [
            "file", "owned_functions", "not_yet_matched", "bytes_not_yet_matched",
            "link_referrers_waiting", "class_header", "tried_not_matching",
        ])
        self.assertNotIn(done, {r["file"] for r in file_rows})
        _, link_rows = self._read_tsv(out / "link_ranked.tsv")
        self.assertEqual(list(link_rows[0].keys()), [
            "referrers", "state", "rva", "file", "symbol", "first_referrer", "body_check",
        ])

    def test_top250_caps_at_250_and_handles_legacy_verdicts_without_proven(self):
        objects, rows, files, verdicts_tus = [], [], {}, {}
        for i in range(260):
            tu = f"src/unk/O{i:08X}.cpp"
            oid = f"O{i:08X}"
            rva = 0x00100000 + i * 0x10
            objects.append({"object_id": oid, "tu": tu})
            rows.append({"rva": f"0x{rva:08X}", "size": 100 + i, "role": "owned", "object": oid,
                         "name": f"?rva{rva:08X}@@YAXXZ"})
            files[tu] = "// stub\n"
            verdicts_tus[tu] = {"rows": {hex(rva): ["MISSING", 0]}}
        for i in range(5):
            tu = f"src/Code/GameEngine/Source/Common/Named{i}.cpp"
            oid = f"N{i}"
            rva = 0x00200000 + i * 0x10
            objects.append({"object_id": oid, "tu": tu})
            rows.append({"rva": f"0x{rva:08X}", "size": 500 + i, "role": "owned", "object": oid,
                         "name": f"?f@Named{i}@@QAEXXZ"})
            files[tu] = "// stub\n"
            verdicts_tus[tu] = {"rows": {hex(rva): ["MISSING", 0]}}
        files["config/map.json"] = json.dumps({"objects": objects, "rows": rows})
        main_sha, _ = self._init_repo(files)
        verdicts_path = Path(self.tmp.name) / "verdicts.json"
        verdicts_path.write_text(json.dumps({"sha": main_sha, "tus": verdicts_tus}), encoding="utf-8")

        out1, out2 = Path(self.tmp.name) / "r1", Path(self.tmp.name) / "r2"
        for seed, out_dir in (("0", out1), ("77777", out2)):
            cmd = [sys.executable, "-B", str(self.root / "worklist/generate.py"),
                   "--root", str(self.root), "--revision", main_sha,
                   "--output", str(out_dir), "--verdicts", str(verdicts_path)]
            subprocess.run(cmd, check=True, env=os.environ | {"PYTHONHASHSEED": seed})
        for name in ("files.tsv", "top250_high_bytes.tsv", "bfme2_unk_top.tsv"):
            self.assertTrue(filecmp.cmp(out1 / name, out2 / name, shallow=False), f"{name} differed")

        hdr_top, top_rows = self._read_tsv(out1 / "top250_high_bytes.tsv")
        self.assertIn("total_unmatched_tus=265", hdr_top)
        self.assertEqual(len(top_rows), 250)
        self.assertEqual(top_rows[0]["tu"], "src/Code/GameEngine/Source/Common/Named4.cpp")

        hdr_unk, unk_rows = self._read_tsv(out1 / "bfme2_unk_top.tsv")
        self.assertIn("total_unk_unmatched_tus=260", hdr_unk)
        self.assertEqual(len(unk_rows), 250)
        self.assertEqual(unk_rows[0]["tu"], f"src/unk/O{259:08X}.cpp")

    def test_extract_symbol_scope_and_infer_primary_class(self):
        sys.path.insert(0, str(ROOT / "worklist"))
        try:
            import generate as wl_gen  # noqa: E402
        finally:
            sys.path.pop(0)
        self.assertEqual(wl_gen.extract_symbol_scope("?Get@GeneralAllocator@Allocator@EA@@QAEHXZ"),
                         "EA::Allocator::GeneralAllocator")
        self.assertEqual(wl_gen.extract_symbol_scope("??0SegLineRendererClass@@QAE@XZ"), "SegLineRendererClass")
        self.assertEqual(wl_gen.extract_symbol_scope("??_GFoo@@UAEPAXI@Z"), "Foo")
        self.assertEqual(wl_gen.extract_symbol_scope("?clear@?$BitFlags@$0CEP@W4ModelConditionFlagType@@@@QAEXI@Z"),
                         "BitFlags")
        self.assertIsNone(wl_gen.extract_symbol_scope("??0LineSegment@?7??RenderStreak@Streak@@QAEXXZ@QAE@XZ"))
        self.assertIsNone(wl_gen.extract_symbol_scope("__imp__CreateFileA@28"))

        self.assertEqual(wl_gen.infer_primary_class([
            {"size": 100, "name": "?rva00001000@Rva00001000@@QAEXXZ"},
            {"size": 50, "name": "?f@Gen006E2310@@QAEXXZ"},
        ]), "unidentified")
        self.assertEqual(wl_gen.infer_primary_class([
            {"size": 100, "name": "?a@ZClass@@QAEXXZ"},
            {"size": 100, "name": "?a@AClass@@QAEXXZ"},
        ]), "AClass")
        self.assertEqual(wl_gen.infer_primary_class([
            {"size": 120, "name": "_VP6_CreatePBInstance"},
            {"size": 30, "name": "_OtherFunc"},
        ]), "VP6_*")
        # Astra/Opus P1 & P2 regressions: Bfme* placeholders filtered, control chars & truncated scopes rejected,
        # C prefixes compete fairly by byte weight against tiny C++ classes.
        self.assertEqual(wl_gen.infer_primary_class([
            {"size": 200, "name": "?bfmeGoVJI@BfmeThingVJI@@QAEXXZ"},
            {"size": 100, "name": "?x@BfmeB1137@@QAEXXZ"},
        ]), "unidentified")
        self.assertIsNone(wl_gen.extract_symbol_scope("?f@Bad\tField\nLine@@YAXXZ"))
        self.assertIsNone(wl_gen.extract_symbol_scope("?f@TruncatedScope"))
        self.assertEqual(wl_gen.infer_primary_class([
            {"size": 1, "name": "?f@Tiny@@QAEXXZ"},
            {"size": 10000, "name": "_VP6_decode"},
        ]), "VP6_*")
        # Legacy 6-file rollout set is accepted alongside the 8-file set.
        self.assertEqual(len(worklists.LEGACY_OUTPUTS), 6)
        self.assertEqual(len(worklists.OUTPUTS), 8)


class WorkflowRules(unittest.TestCase):
    def test_rules(self):
        text = (ROOT / ".github/workflows/progress.yml").read_text()
        self.assertRegex(text, r"(?m)^permissions: \{\}$")
        for line in re.findall(r"uses: (\S+)", text):
            self.assertRegex(line, r"@[0-9a-f]{40}$")
        self.assertNotIn("secrets.", text)
        self.assertNotIn("pull_request", text)
        self.assertNotRegex(text.lower(), r"\bgate\b")
        self.assertEqual(set(re.findall(r"persist-credentials: (\S+)", text)), {"false"})
        self.assertIn("  workflow_call:\n", text)
        self.assertIn('workflow_run:\n    workflows: ["Nightly build and compare"]\n'
                      '    types: [completed]\n    branches: [main]\n', text)
        self.assertIn("    - cron: '37 17 * * *'\n", text)
        caller = (ROOT / ".github/workflows/state-publish.yml").read_text()
        self.assertIn("uses: ./.github/workflows/progress.yml", caller)
        self.assertIn("needs.publish.outputs.new == 'true'", caller)
        self.assertIn("github.event.workflow_run.conclusion != 'cancelled'", caller)
        WriteJobs.assert_main_only(self, text, "progress.yml")
        self.assertIn("name: Publish main state", (ROOT / ".github/workflows/state-publish.yml").read_text())


if __name__ == "__main__":
    unittest.main()
