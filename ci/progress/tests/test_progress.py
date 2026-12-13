"""Offline tests for the progress card, the worklist inputs and the progress branch.

Run from the repository root:  python3 -B -m unittest discover -s ci/progress/tests -v
"""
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
