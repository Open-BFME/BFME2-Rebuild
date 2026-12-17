"""Offline tests of ci/nightly/local.py, planner/refindex.py, planner/abi.py and play.sh:
python3 -B -m unittest discover -s ci/nightly/tests"""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import pickle
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
NIGHTLY = HERE.parent
sys.path.insert(0, str(NIGHTLY))
sys.path.insert(1, str(NIGHTLY / "planner"))

import abi  # noqa: E402
import checks  # noqa: E402
import link_play  # noqa: E402
import local  # noqa: E402
import refindex  # noqa: E402
import select_shards  # noqa: E402

SHA = "b" * 40


def sha(b):
    return hashlib.sha256(b).hexdigest()


def tmpdir(test):
    d = tempfile.mkdtemp(prefix="bfme-local-test-")
    test.addCleanup(shutil.rmtree, d, True)
    return Path(d)


# --------------------------------------------------------------------------- P0 #1: the test selection
class TestSelection(unittest.TestCase):
    def test_all_by_default(self):
        self.assertEqual([t["name"] for t in local.parse_tests(None)], [t["name"] for t in checks.TESTS])

    def test_order_is_checks_order(self):
        self.assertEqual([t["name"] for t in local.parse_tests("fords, udun")], ["udun", "fords"])

    def test_refuses_unknown_name(self):
        with self.assertRaises(SystemExit) as e:
            local.parse_tests("udnu")
        self.assertIn("unknown udnu", str(e.exception))
        with self.assertRaises(SystemExit):
            local.parse_tests("udun,lng")

    def test_refuses_empty_selection_and_entries(self):
        for spec in ("", " ", ",", "udun,", ",udun", "udun,,fords"):
            with self.subTest(spec=spec), self.assertRaises(SystemExit):
                local.parse_tests(spec)

    def test_play_refuses_before_any_work(self):
        d = tmpdir(self)
        with mock.patch.object(local, "IS_WINDOWS", True), self.assertRaises(SystemExit):
            local.main(["play", str(d / "out"), "--game-dir", str(d), "--harness", str(d), "--records",
                        str(d / "records"), "--tests", "udnu"])
        self.assertFalse((d / "records").exists())
        self.assertFalse((d / "out").exists())


# --------------------------------------------------------------------------- P0 #2: controls and the play run
FAKE_SMOKE = r'''
import hashlib, json, os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
a = sys.argv[1:]
spec = json.loads(Path(os.environ["FAKE_SMOKE"]).read_text())
retail = "--retail" in a
perturb = int(a[a.index("--perturb-frame") + 1]) if "--perturb-frame" in a else None
name = a[0] + ("_perturbed" if perturb is not None else "")
image = "retail" if retail else "real"
key = name + "_" + image
with open(spec["log"], "a") as f:
    f.write(key + " " + str(ROOT) + "\n")
# boot_smoke.prepare_sandbox_profile: seed Options.ini only when the sandbox profile has none
prof = Path(a[a.index("--appdata") + 1]) / "My Battle for Middle-earth II Files"
prof.mkdir(parents=True, exist_ok=True)
if not (prof / "Options.ini").exists():
    (prof / "Options.ini").write_text(spec["harness_options"])
b = dict(spec.get("default", {}), **spec.get(key, {}))
arg = lambda flag, default=None, cast=str: cast(a[a.index(flag) + 1]) if flag in a else default
until, every = arg("--until-frame", None, int), arg("--crc-every", 25, int)
save, load = arg("--save-frame", 125, int), arg("--load-frame", 175, int)
diverge = b.get("diverge", perturb)
def table(frames):
    last = b.get("last_frame")
    return {str(f): f * 7 + (1 if diverge is not None and f >= diverge else 0)
            for f in frames if last is None or f <= last}
if b.get("write", True):
    # game_smoke.py's scenario_of at the pinned revision, with its argument defaults
    sc = {"kind": "determinism" if a[0] == "record" else "reload", "map": arg("--map", r"maps\map mp tournament udun.map"),
          "seed": arg("--seed", 1, int), "players": arg("--players", 2, int), "player": "--player" in a,
          "ai": "--no-ai" not in a, "difficulty": arg("--difficulty", "easy"), "fast": "--fast" in a,
          "mode": arg("--mode", 2, int), "crc_every": every, "until_frame": until}
    if a[0] == "reload":
        sc.update(save_frame=save, load_frame=load)
    sc["perturb_frame"] = perturb
    sc.update(b.get("scenario", {}))
    img = spec["retail_sha"] if retail else hashlib.sha256(Path(arg("--real-image")).read_bytes()).hexdigest()
    rec = {"outcome": b.get("outcome", "pass"), "image": image, "scenario": sc,
           "perturbed": {"frame": perturb, "seed_before": "0x1"} if perturb is not None else None,
           "receipt": {"image_kind": "retail" if retail else "diagnostic", "image_sha256": b.get("sha", img)}}
    if "perturbed" in b:
        rec["perturbed"] = b["perturbed"]
    if a[0] == "record":
        rec["crcs"] = table(b.get("frames") or range(every, until + 1, every))
    else:
        rec["crcs_before_load"] = table(b.get("frames_before") or range(every, load, every))
        crcs = table(b.get("frames") or [save] + [f for f in range(every, until + 1, every) if f > save])
        rec["crcs"] = crcs
        if "load" in b:
            rec["load"] = b["load"]
        elif str(save) in crcs:
            rec["load"] = {"first_crc": [save, crcs[str(save)]]}
    (ROOT / "build/game" / (key + ".json")).write_text(json.dumps(rec))
sys.exit(b.get("rc", 0))
'''


# HARNESS_REV's tools/boot_smoke.py SANDBOX_OPTIONS, the Options.ini game_smoke.py seeds when there is none
HARNESS_OPTIONS = """AudioLOD = Low
FixedStaticGameLOD = Low
FlashTutorial = 0
HasGotOnline = yes
HasSeenLogoMovies = yes
IdealStaticGameLOD = Low
IsThreadedLoad = yes
Resolution = 1024 768
StaticGameLOD = Low
TimesInGame = 1
"""
VOLUMES = ("AmbientVolume", "MovieVolume", "MusicVolume", "SFXVolume", "VoiceVolume")


class PlayFixture(unittest.TestCase):
    def setUp(self):
        d = self.d = tmpdir(self)
        self.retail = b"retail game.dat bytes"
        (d / "baseline.dat").write_bytes(self.retail)
        h = self.harness = d / "harness"
        (h / "tools").mkdir(parents=True)
        (h / "tools/game_smoke.py").write_text(FAKE_SMOKE)
        (h / local.HARNESS_RETAIL).parent.mkdir(parents=True)
        (h / local.HARNESS_RETAIL).write_bytes(self.retail)
        (h / "build/game").mkdir(parents=True)
        self.stale = h / "build/game/record_retail.json"
        self.stale.write_text('{"stale": true}')
        (d / "game").mkdir()
        (d / "game/game.dat").write_bytes(b"install")
        (d / "game/data.ini").write_text("x")
        out = self.out = d / "out"
        (out / "image").mkdir(parents=True)
        self.image = b"hybrid image"
        (out / "image/exit.exe").write_bytes(self.image)
        (out / "image/exit.map").write_text("map")
        (out / "image/image_receipt.json").write_text(json.dumps(
            {"kind": "diagnostic", "commit": SHA, "image_sha256": sha(self.image), "map_sha256": sha(b"map")}))
        self.records = d / "records"
        self.log = d / "calls.log"
        self.spec = {"log": str(self.log), "retail_sha": sha(self.retail), "harness_options": HARNESS_OPTIONS}
        os.environ["FAKE_SMOKE"] = str(d / "spec.json")
        self.addCleanup(os.environ.pop, "FAKE_SMOKE", None)
        p = [mock.patch.object(local, "IS_WINDOWS", True), mock.patch.object(local, "BASELINE", d / "baseline.dat")]
        for x in p:
            x.start()
            self.addCleanup(x.stop)

    def play(self, tests, *extra, **behaviour):
        self.spec.update(behaviour)
        Path(os.environ["FAKE_SMOKE"]).write_text(json.dumps(self.spec))
        with contextlib.redirect_stdout(io.StringIO()):
            return local.main(["play", str(self.out), "--game-dir", str(self.d / "game"), "--harness",
                               str(self.harness), "--records", str(self.records), "--tests", tests, "--any-harness",
                               *extra])

    def options(self, job):
        return (self.out / "games" / job / "appdata" / local.PROFILE_LEAF / "Options.ini").read_text()

    def calls(self):
        return self.log.read_text().split("\n")[:-1] if self.log.exists() else []

    def report(self):
        return json.loads((self.out / "play.json").read_text())


class TestControls(PlayFixture):
    def test_records_control_then_passes(self):
        self.assertEqual(self.play("udun,control"), 0)
        rep = self.report()
        self.assertTrue(rep["passed"])
        self.assertEqual({k: v["status"] for k, v in rep["tests"].items()}, {"udun": "pass", "control": "pass"})
        self.assertEqual(json.loads((self.records / "udun-1000.json").read_text())["receipt"]["image_sha256"],
                         sha(self.retail))
        self.assertEqual([c.split()[0] for c in self.calls()], ["record_retail", "record_real", "record_perturbed_real"])

    def test_each_run_has_its_own_output_directory(self):
        self.play("udun")
        roots = [c.split(None, 1)[1] for c in self.calls()]
        self.assertEqual(len(set(roots)), len(roots))
        self.assertNotIn(str(self.harness.resolve()), roots)
        self.assertEqual(self.stale.read_text(), '{"stale": true}')          # the real harness is never written

    def test_stale_record_in_shared_harness_is_never_used(self):
        with self.assertRaises(SystemExit) as e:
            self.play("udun", record_retail={"write": False})
        self.assertIn("found none", str(e.exception))
        self.assertFalse((self.records / "udun-1000.json").exists())

    def test_failed_retail_run_is_refused_and_not_cached(self):
        with self.assertRaises(SystemExit) as e:
            self.play("udun", record_retail={"rc": 1})
        self.assertIn("exit 0; found 1", str(e.exception))
        self.assertFalse((self.records / "udun-1000.json").exists())
        self.assertNotIn("record_real", " ".join(self.calls()))

    def test_incomplete_retail_record_is_refused(self):
        with self.assertRaises(SystemExit) as e:
            self.play("udun", record_retail={"last_frame": 500})
        self.assertIn("first missing 525", str(e.exception))
        self.assertFalse((self.records / "udun-1000.json").exists())

    def test_retail_record_of_another_image_is_refused(self):
        with self.assertRaises(SystemExit) as e:
            self.play("udun", record_retail={"sha": "0" * 64})
        self.assertIn("image SHA-256", str(e.exception))

    def test_cached_controls_are_validated(self):
        self.records.mkdir()
        good = self.d / "good.json"
        self.assertEqual(self.play("udun"), 0)
        shutil.copyfile(self.records / "udun-1000.json", good)
        for label, edit in (("seed", lambda r: r["scenario"].update(seed=2)),
                            ("image SHA-256", lambda r: r["receipt"].update(image_sha256="1" * 64)),
                            ("image_kind", lambda r: r["receipt"].update(image_kind="diagnostic")),
                            ("first missing", lambda r: r.update(crcs={"25": 1})),
                            ("scenario ai", lambda r: r["scenario"].update(ai=False)),
                            ("scenario difficulty", lambda r: r["scenario"].update(difficulty="hard")),
                            ("other frame", lambda r: r["crcs"].update({"1037": 5})),
                            ("deliberate change", lambda r: r.update(perturbed={"frame": 500})),
                            ("outcome", lambda r: r.update(outcome="desync"))):
            with self.subTest(label=label):
                rec = json.loads(good.read_text())
                edit(rec)
                (self.records / "udun-1000.json").write_text(json.dumps(rec))
                with self.assertRaises(SystemExit) as e:
                    self.play("udun")
                self.assertIn(label, str(e.exception))

    def test_rerun_never_deletes_through_harness_links(self):
        self.assertEqual(self.play("udun"), 0)
        self.assertEqual(self.play("udun"), 0)                  # the second run removes the first's private harness
        self.assertEqual((self.harness / local.HARNESS_RETAIL).read_bytes(), self.retail)

    def test_harness_retail_must_be_baseline(self):
        (self.harness / local.HARNESS_RETAIL).write_bytes(b"some other game.dat")
        with self.assertRaises(SystemExit) as e:
            self.play("udun")
        self.assertIn("baseline/game.dat", str(e.exception))
        self.assertEqual(self.calls(), [])

    def test_harness_revision_is_pinned(self):
        with mock.patch.object(local, "sha256_file", lambda p: sha(self.retail)), self.assertRaises(SystemExit) as e:
            local.harness_identity(self.harness, False)
        self.assertIn(local.HARNESS_REV, str(e.exception))


class TestHarnessIdentity(PlayFixture):
    def git(self, status_rc, status_out=""):
        def run(cmd, **kw):
            if cmd[3:] == ["rev-parse", "HEAD"]:
                return subprocess.CompletedProcess(cmd, 0, local.HARNESS_REV + "\n", "")
            if cmd[3] == "status":
                return subprocess.CompletedProcess(cmd, status_rc, status_out, "fatal: not a git repository")
            raise AssertionError(cmd)
        return mock.patch.object(local.subprocess, "run", run)

    def test_clean_pinned_harness_passes(self):
        with self.git(0):
            ident = local.harness_identity(self.harness, False)
        self.assertEqual((ident["clean_verified"], ident["dirty"], ident["any_harness"]), (True, False, False))

    def test_failed_git_status_fails_closed(self):
        with self.git(128), self.assertRaises(SystemExit) as e:
            local.harness_identity(self.harness, False)
        self.assertIn("could not report", str(e.exception))
        with self.git(128):
            ident = local.harness_identity(self.harness, True)
        self.assertEqual((ident["clean_verified"], ident["any_harness"]), (False, True))

    def test_local_changes_are_refused(self):
        with self.git(0, " M tools/game_smoke.py\n"), self.assertRaises(SystemExit) as e:
            local.harness_identity(self.harness, False)
        self.assertIn("local changes", str(e.exception))


class TestMutedSandbox(PlayFixture):
    def test_unmuted_options_are_the_harness_options_exactly(self):
        self.assertEqual(local.sandbox_options(False), HARNESS_OPTIONS)

    def test_muted_options_add_only_the_five_volumes_at_zero(self):
        lines = local.sandbox_options(True).splitlines()
        self.assertEqual(lines, sorted(lines))
        self.assertEqual(sorted(set(lines) - set(HARNESS_OPTIONS.splitlines())),
                         [f"{k} = 0.000000" for k in VOLUMES])
        self.assertEqual(len(lines), len(HARNESS_OPTIONS.splitlines()) + len(VOLUMES))

    def test_play_is_muted_by_default_for_retail_and_hybrid_runs(self):
        self.assertEqual(self.play("udun"), 0)
        for job in ("retail-udun-1000", "udun"):
            with self.subTest(job=job):
                self.assertEqual(self.options(job), local.sandbox_options(True))
        self.assertEqual(self.report()["audio"], "muted")

    def test_audio_flag_leaves_the_harness_options(self):
        self.assertEqual(self.play("udun", "--audio"), 0)
        for job in ("retail-udun-1000", "udun"):
            with self.subTest(job=job):
                self.assertEqual(self.options(job), HARNESS_OPTIONS)
        self.assertEqual(self.report()["audio"], "on")

    def test_rerun_replaces_the_previous_runs_options(self):
        self.assertEqual(self.play("udun", "--audio"), 0)
        self.assertEqual(self.play("udun"), 0)
        self.assertEqual(self.options("udun"), local.sandbox_options(True))

    def test_the_owners_profile_is_never_written(self):
        real = self.d / "Roaming"
        prof = real / local.PROFILE_LEAF
        prof.mkdir(parents=True)
        (prof / "Options.ini").write_text("SFXVolume = 100.000000\n")
        with mock.patch.dict(os.environ, {"APPDATA": str(real)}):
            self.assertEqual(self.play("udun"), 0)
            with self.assertRaises(SystemExit):
                local.seed_profile(real, True)
            with self.assertRaises(SystemExit):
                local.seed_profile(real / "nested", True)
        self.assertEqual((prof / "Options.ini").read_text(), "SFXVolume = 100.000000\n")
        self.assertEqual(sorted(p.name for p in prof.iterdir()), ["Options.ini"])

    def test_unmuted_seed_writes_nothing(self):
        self.assertIsNone(local.seed_profile(self.d / "sandbox", False))
        self.assertFalse((self.d / "sandbox").exists())


class TestPlayVerdicts(PlayFixture):
    def test_failed_udun_marks_the_rest_not_run(self):
        self.assertEqual(self.play("udun,fords", record_real={"diverge": 500}), 1)
        rep = self.report()
        self.assertFalse(rep["passed"])
        self.assertEqual(rep["tests"]["udun"]["status"], "differs")
        self.assertEqual(rep["tests"]["fords"]["status"], "not-run")

    def test_hybrid_record_of_another_image_is_invalid(self):
        self.assertEqual(self.play("udun", record_real={"sha": "2" * 64}), 1)
        self.assertEqual(self.report()["tests"]["udun"]["status"], "invalid")

    def test_hybrid_record_of_another_scenario_is_invalid(self):
        self.assertEqual(self.play("udun", record_real={"scenario": {"seed": 9}}), 1)
        self.assertEqual(self.report()["tests"]["udun"]["status"], "invalid")

    def test_nonzero_game_exit_fails(self):
        self.assertEqual(self.play("udun", record_real={"rc": 3}), 1)
        self.assertEqual(self.report()["tests"]["udun"]["status"], "crash")

    def test_save_reload_passes(self):
        self.assertEqual(self.play("save"), 0)
        self.assertEqual(self.report()["tests"]["save"]["status"], "pass")

    def test_any_harness_is_recorded(self):
        self.assertEqual(self.play("udun"), 0)
        rep = self.report()
        self.assertIs(rep["any_harness"], True)
        self.assertIs(rep["harness"]["any_harness"], True)
        self.assertIs(rep["harness"]["clean_verified"], False)

    def test_incomplete_hybrid_run_never_passes(self):
        for label, b in (("short", {"last_frame": 975}), ("outcome", {"outcome": "short-of-frame"}),
                         ("gap", {"frames": [f for f in range(25, 1001, 25) if f != 500]})):
            with self.subTest(label=label):
                self.assertEqual(self.play("udun", record_real=b), 1)
                self.assertNotEqual(self.report()["tests"]["udun"]["status"], "pass")

    def test_control_with_only_frames_500_and_1000_fails(self):
        """The round-2 attack: a control record holding only frames 500 and 1000, differing at 500."""
        self.assertEqual(self.play("udun,control", record_perturbed_real={"frames": [500, 1000]}), 1)
        rep = self.report()
        self.assertFalse(rep["passed"])
        self.assertEqual(rep["tests"]["udun"]["status"], "pass")
        self.assertNotEqual(rep["tests"]["control"]["status"], "pass")

    def test_control_needs_its_change_exactly_at_frame_500(self):
        for label, b in (("none", {"perturbed": None}), ("late", {"perturbed": {"frame": 525}}),
                         ("text", {"perturbed": {"frame": "500"}}),
                         ("early difference", {"diverge": 250, "perturbed": {"frame": 500}}),
                         ("failed outcome", {"outcome": "crash"})):
            with self.subTest(label=label):
                self.assertEqual(self.play("udun,control", record_perturbed_real=b), 1)
                self.assertNotEqual(self.report()["tests"]["control"]["status"], "pass")

    def test_reload_of_another_scenario_is_invalid(self):
        """The round-2 attack: a reload record of another map, without AI, saving at 50 and loading at 75."""
        attacks = (("map", {"scenario": {"map": r"maps\map mp fords of isen ii.map"}}),
                   ("ai", {"scenario": {"ai": False}}),
                   ("frames", {"scenario": {"save_frame": 50, "load_frame": 75},
                               "frames_before": [25, 50], "frames": [50] + list(range(75, 601, 25))}),
                   ("players", {"scenario": {"players": 3}}),
                   ("player", {"scenario": {"player": False}}),
                   ("until", {"scenario": {"until_frame": 500}}),
                   ("extra field", {"scenario": {"rebased": True}}),
                   ("made-up frames", {"frames": [125] + list(range(150, 601, 25)) + [333]}))
        for label, b in attacks:
            with self.subTest(label=label):
                self.assertEqual(self.play("save", reload_real=b), 1)
                self.assertEqual(self.report()["tests"]["save"]["status"], "invalid", label)

    def test_image_must_match_its_receipt(self):
        (self.out / "image/exit.exe").write_bytes(b"another image")
        with self.assertRaises(SystemExit):
            self.play("udun")


# --------------------------------------------------------------------------- P1 #4: subst drives
class FakeSubst:
    """subst's behaviour: a table of letter -> target; optional interrupts, takeovers and stuck drives."""
    def __init__(self, interrupt_on=None, taken=(), stuck=()):
        self.table, self.calls = {}, []
        self.interrupt_on, self.taken, self.stuck = interrupt_on, set(taken), set(stuck)

    def exists(self, root):
        return root[0] in self.table

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        if cmd == ["subst"]:
            out = "".join(f"{d}:\\: => {t}\n" for d, t in sorted(self.table.items()))
            return subprocess.CompletedProcess(cmd, 0, out, "")
        d = cmd[1][0]
        if cmd[2] == "/D":
            if d not in self.stuck:
                self.table.pop(d, None)
            return subprocess.CompletedProcess(cmd, 0, "", "")
        if d in self.taken:                     # another invocation maps it between our check and our subst
            self.table[d] = "C:\\someone-else"
            return subprocess.CompletedProcess(cmd, 1, "", "Drive already SUBSTed")
        self.table[d] = cmd[2]
        if self.interrupt_on and cmd[2] == self.interrupt_on:
            raise KeyboardInterrupt
        return subprocess.CompletedProcess(cmd, 0, "", "")


class TestSubst(unittest.TestCase):
    def test_maps_and_releases(self):
        f = FakeSubst()
        with local.subst_drives(["C:\\ref", "C:\\tier"], run=f, exists=f.exists) as drives:
            self.assertEqual(drives, ["W", "V"])
            self.assertEqual(f.table, {"W": "C:\\ref", "V": "C:\\tier"})
        self.assertEqual(f.table, {})

    def test_interrupt_during_second_mapping_releases_both(self):
        f = FakeSubst(interrupt_on="C:\\tier")
        with self.assertRaises(KeyboardInterrupt):
            with local.subst_drives(["C:\\ref", "C:\\tier"], run=f, exists=f.exists):
                self.fail("never reached")
        self.assertEqual(f.table, {})

    def test_error_in_body_releases(self):
        f = FakeSubst()
        with self.assertRaises(RuntimeError):
            with local.subst_drives(["C:\\ref", "C:\\tier"], run=f, exists=f.exists):
                raise RuntimeError("link failed")
        self.assertEqual(f.table, {})

    def test_collision_retries_next_letter_and_leaves_others_alone(self):
        f = FakeSubst(taken={"W"})
        with local.subst_drives(["C:\\ref", "C:\\tier"], run=f, exists=f.exists) as drives:
            self.assertEqual(drives, ["V", "U"])
        self.assertEqual(f.table, {"W": "C:\\someone-else"})

    def test_no_free_letter_releases_what_it_took(self):
        f = FakeSubst(taken=set(local.SUBST_LETTERS[1:]))
        with self.assertRaises(SystemExit):
            with local.subst_drives(["C:\\ref", "C:\\tier"], run=f, exists=f.exists):
                pass
        self.assertNotIn("W", f.table)

    def test_drive_taken_over_before_exit_is_left_alone(self):
        f = FakeSubst()
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            with local.subst_drives(["C:\\ref", "C:\\tier"], run=f, exists=f.exists) as drives:
                self.assertEqual(drives, ["W", "V"])
                f.table["W"] = "C:\\foreign"          # another process remaps our letter
        self.assertEqual(f.table, {"W": "C:\\foreign"})
        self.assertNotIn(["subst", "W:", "/D"], f.calls)
        self.assertIn("W: (now C:\\foreign)", err.getvalue())

    def test_atomic_target_specific_removal_survives_toctou_takeover(self):
        f = FakeSubst()
        def remove_exact(letter, target):
            # Simulate a concurrent takeover occurring right at the kernel removal boundary.
            if letter == "W":
                f.table["W"] = "C:\\foreign-race"
            if local._norm(f.table.get(letter, "")) != local._norm(target):
                return False
            f.table.pop(letter, None)
            return True
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            with local.subst_drives(["C:\\ref", "C:\\tier"], run=f, exists=f.exists,
                                    remove_exact=remove_exact) as drives:
                self.assertEqual(drives, ["W", "V"])
        self.assertEqual(f.table, {"W": "C:\\foreign-race"})
        self.assertNotIn(["subst", "W:", "/D"], f.calls)
        self.assertIn("W: (now C:\\foreign-race)", err.getvalue())

    def test_unmapping_is_verified(self):
        f = FakeSubst(stuck={"V"})
        with self.assertRaises(SystemExit) as e:
            with local.subst_drives(["C:\\ref", "C:\\tier"], run=f, exists=f.exists):
                pass
        self.assertIn("V", str(e.exception))


# --------------------------------------------------------------------------- P1 #5: the work dir and OUT/image
class TestLinkOutputs(unittest.TestCase):
    def test_ref_link_target_is_verified(self):
        d = tmpdir(self)
        (d / "ref").mkdir()
        (d / "other").mkdir()
        local.ensure_link(d / "link", d / "ref")
        local.ensure_link(d / "link", d / "ref")                 # same target: reused
        with self.assertRaises(SystemExit) as e:
            local.ensure_link(d / "link", d / "other")
        self.assertIn("pointing to", str(e.exception))
        (d / "real").mkdir()
        with self.assertRaises(SystemExit):
            local.ensure_link(d / "real", d / "ref")

    def tier(self, d, receipt=None):
        t = d / "tier"
        t.mkdir()
        (t / "exit.exe").write_bytes(b"new image")
        (t / "exit.map").write_text("new map")
        rec = {"commit": SHA, "image_sha256": sha(b"new image"), "map_sha256": sha(b"new map")}
        (t / "image_receipt.json").write_text(json.dumps(dict(rec, **(receipt or {}))))
        return t

    def test_publish_is_complete(self):
        d = tmpdir(self)
        out = d / "out"
        (out / "image").mkdir(parents=True)
        (out / "image/exit.exe").write_bytes(b"old")
        local.publish_image(self.tier(d), out, SHA)
        self.assertEqual((out / "image/exit.exe").read_bytes(), b"new image")
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["image"])

    def test_bad_receipt_publishes_nothing(self):
        d = tmpdir(self)
        out = d / "out"
        out.mkdir()
        for bad in ({"image_sha256": "0" * 64}, {"map_sha256": "0" * 64}, {"commit": "c" * 40}):
            with self.subTest(bad=bad):
                shutil.rmtree(d / "tier", ignore_errors=True)
                with self.assertRaises(link_play.Stop):
                    local.publish_image(self.tier(d, bad), out, SHA)
                self.assertEqual(list(out.iterdir()), [])

    def test_failed_link_leaves_no_previous_image(self):
        d = tmpdir(self)
        out, ref, shards = d / "out", d / "ref", d / "shards"
        (out / "image").mkdir(parents=True)
        (out / "image/exit.exe").write_bytes(b"yesterday's image")
        (out / "stage2.json").write_text("{}")
        ref.mkdir()
        (shards / "s0").mkdir(parents=True)
        (shards / "s0/shard.json").write_text(json.dumps({"sha": SHA}))

        def stop(*a):
            raise link_play.Stop("expected a linked image; found image=False")
        env = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(env)))
        self.addCleanup(sys.path.remove, str(out.resolve() / "work/planner"))
        with mock.patch.object(local, "check_ref", lambda *a: "index.json"), \
                mock.patch.object(local, "ensure_commit", lambda s: None), \
                mock.patch.object(local, "vc71_root", lambda: d), mock.patch.object(local, "git_dir", lambda: d), \
                mock.patch.object(link_play, "stage_link", stop), mock.patch.object(local, "IS_WINDOWS", False), \
                contextlib.redirect_stdout(io.StringIO()):
            rc = local.main(["link", str(shards), str(ref), str(out)])
        self.assertEqual(rc, 1)
        self.assertFalse((out / "image").exists())
        self.assertIn("image=False", json.loads((out / "stage2.json").read_text())["stopped"])

    def test_early_failures_leave_no_previous_image(self):
        def bad_shards(shards, case):
            if case == "malformed":
                (shards / "s0").mkdir(parents=True)
                (shards / "s0/shard.json").write_text("{not json")
            elif case == "no commit":
                (shards / "s0").mkdir(parents=True)
                (shards / "s0/shard.json").write_text("{}")
            elif case == "mixed":
                for i, c in enumerate((SHA, "c" * 40)):
                    (shards / f"s{i}").mkdir(parents=True)
                    (shards / f"s{i}/shard.json").write_text(json.dumps({"sha": c}))
            else:
                shards.mkdir()
        for case in ("empty", "malformed", "no commit", "mixed"):
            with self.subTest(case=case):
                d = tmpdir(self)
                out = d / "out"
                (out / "image").mkdir(parents=True)
                (out / "image/exit.exe").write_bytes(b"yesterday's image")
                (out / "stage2.json").write_text("{}")
                bad_shards(d / "shards", case)
                with mock.patch.object(local, "check_ref", side_effect=AssertionError("reached")), \
                        self.assertRaises(SystemExit) as e:
                    local.main(["link", str(d / "shards"), str(d / "ref"), str(out)])
                self.assertIn("expected", str(e.exception))
                self.assertFalse((out / "image").exists())
                self.assertFalse((out / "stage2.json").exists())

    def test_repeat_link_never_reuses_an_omitted_object(self):
        d = tmpdir(self)
        seen = []

        class Rebuild:
            def __init__(self, sha):
                self.tree, self.work = d / "work" / sha[:12] / "tree", d / "work" / sha[:12]
                self.tree.mkdir(parents=True, exist_ok=True)

            def files(self):
                return []

        def run(*a, **kw):
            seen.append(sorted(p.name for p in (d / "work" / SHA[:12] / "tree/obj").iterdir()))
            return {"matching": {"link": {"image": True}, "linkable": dict.fromkeys(
                ("files", "functions", "predicted_unresolved", "predicted_duplicates", "bridges"), 0) | {"excluded": []},
                "files": 0, "compiled": 0}}
        fake = type(sys)("hybrid")
        fake.Rebuild, fake.run = Rebuild, run

        def shards(names):
            s = d / ("shards%d" % len(seen))
            (s / "s0/obj").mkdir(parents=True)
            for n in names:
                (s / "s0/obj" / n).write_bytes(n.encode())
            return s
        with mock.patch.dict(sys.modules, {"hybrid": fake}), \
                mock.patch.object(link_play, "merge_shards", lambda *a: ([], {})), \
                mock.patch.object(link_play, "write_receipt", lambda *a: {"image_sha256": "0" * 64}):
            for names in (["a.obj", "a.obj.json", "b.obj", "b.obj.json"], ["a.obj", "a.obj.json"]):
                link_play.stage_link(d, SHA, shards(names), {"timings": {}})
        self.assertEqual(seen, [["a.obj", "a.obj.json", "b.obj", "b.obj.json"], ["a.obj", "a.obj.json"]])

    def test_link_refuses_a_ref_link_to_another_base(self):
        d = tmpdir(self)
        (d / "ref").mkdir()
        (d / "old").mkdir()
        (d / "out/work/base").mkdir(parents=True)
        local.ensure_link(d / "out/work/base/ref", d / "old")             # a junction on Windows
        (d / "shards/s0").mkdir(parents=True)
        (d / "shards/s0/shard.json").write_text(json.dumps({"sha": SHA}))
        with mock.patch.object(local, "check_ref", lambda *a: "index.json"), \
                mock.patch.object(local, "ensure_commit", lambda s: None), \
                mock.patch.object(local, "vc71_root", lambda: d), self.assertRaises(SystemExit) as e:
            local.main(["link", str(d / "shards"), str(d / "ref"), str(d / "out")])
        self.assertIn("pointing to", str(e.exception))


# --------------------------------------------------------------------------- the public nightly's game stage
def nightly_record(test, image_sha, frames=None, **extra):
    sc = checks.expected_scenario(test, "perturb" in test)
    every, until = sc["crc_every"], sc["until_frame"]
    rec = {"outcome": "pass", "scenario": sc, "receipt": {"image_kind": "diagnostic", "image_sha256": image_sha},
           "perturbed": {"frame": test["perturb"]} if "perturb" in test else None,
           "crcs": {str(f): f * 7 for f in (frames or range(every, until + 1, every))}}
    rec.update(extra)
    return rec


class TestNightlyGameStage(unittest.TestCase):
    def setUp(self):
        d = self.d = tmpdir(self)
        self.udun = next(t for t in checks.TESTS if t["name"] == "udun")
        (d / "image/records").mkdir(parents=True)
        (d / "image/records/udun-1000.json").write_text(json.dumps(nightly_record(self.udun, "r" * 64)))
        self.tier = d / "tier"
        self.tier.mkdir()
        (self.tier / "exit.exe").write_bytes(b"hybrid")
        self.image_sha = sha(b"hybrid")
        for x in (mock.patch.object(link_play, "IMAGE", d / "image"), mock.patch.object(link_play, "TESTS", [self.udun])):
            x.start()
            self.addCleanup(x.stop)

    def stale(self, rc=0):
        """Yesterday's job directory: a clean exit record and a complete, matching record."""
        out = self.d / "out/games/udun/out"
        out.mkdir(parents=True)
        (out / "done.json").write_text(json.dumps({"rc": rc}))
        (out / "record_real.json").write_text(json.dumps(nightly_record(self.udun, self.image_sha)))

    def stage(self, launcher):
        result = {"tests": {}}
        with mock.patch.object(link_play.subprocess, "run", launcher), contextlib.redirect_stdout(io.StringIO()):
            link_play.stage_game(self.tier, result, self.d / "out")
        return result["tests"]["udun"]

    def test_launcher_failure_with_stale_results_fails(self):
        """The round-2 attack: play.sh exits 93 while the job directory still holds a clean done.json and 40
        matching frames from an earlier run."""
        self.stale()
        v = self.stage(lambda cmd, **kw: subprocess.CompletedProcess(cmd, 93, "", "play.sh: expected ...; found it failed"))
        self.assertEqual(v["status"], "crash")
        self.assertIn("play.sh to exit 0; found 93", v["detail"])

    def test_stale_results_are_removed_before_the_run(self):
        self.stale()
        v = self.stage(lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "", ""))
        self.assertEqual(v["status"], "crash")                       # nothing of the earlier run is read
        self.assertFalse((self.d / "out/games/udun/out/record_real.json").exists())

    def write_run(self, rec, rc=0):
        def launcher(cmd, **kw):
            out = Path(cmd[2]) / "out"
            out.mkdir(parents=True)
            (out / "record_real.json").write_text(json.dumps(rec))
            (out / "done.json").write_text(json.dumps({"rc": rc}))
            return subprocess.CompletedProcess(cmd, 0, "", "")
        return launcher

    def test_fresh_complete_record_passes(self):
        self.assertEqual(self.stage(self.write_run(nightly_record(self.udun, self.image_sha)))["status"], "pass")

    def test_record_of_another_image_or_scenario_fails(self):
        for label, rec in (("image", nightly_record(self.udun, "0" * 64)),
                           ("scenario", nightly_record(self.udun, self.image_sha, scenario=dict(
                               checks.expected_scenario(self.udun, False), seed=2))),
                           ("incomplete", nightly_record(self.udun, self.image_sha, outcome="short-of-frame"))):
            with self.subTest(label=label):
                self.assertEqual(self.stage(self.write_run(rec))["status"], "crash")

    def test_invalid_retail_control_is_refused(self):
        """Round-3 attack: retail control has wrong scenario or non-pass outcome while keeping valid checksums."""
        bad_ctrl = nightly_record(self.udun, "r" * 64, outcome="crash", scenario={"seed": 999})
        (self.d / "image/records/udun-1000.json").write_text(json.dumps(bad_ctrl))
        v = self.stage(self.write_run(nightly_record(self.udun, self.image_sha)))
        self.assertEqual(v["status"], "crash", v)
        self.assertIn("retail control", v["detail"])

    def test_reload_rejects_missing_loaded_state_crc_and_overshoot_substitution(self):
        """Round-3 attack: retail holds 125 and 150..625; hybrid omits 125 and holds 150..625."""
        save = next(t for t in checks.TESTS if t["name"] == "save")
        sc = checks.expected_scenario(save, False)
        before = {str(f): f * 7 for f in range(25, 175, 25)}
        ctl_crcs = {str(f): f * 7 for f in [125] + list(range(150, 626, 25))}
        hyb_crcs = {str(f): f * 7 for f in range(150, 626, 25)}
        ctl = {"outcome": "pass", "scenario": sc, "crcs_before_load": before, "crcs": ctl_crcs,
               "load": {"first_crc": [125, 125 * 7]}}
        hyb = {"outcome": "pass", "scenario": sc, "crcs_before_load": before, "crcs": hyb_crcs}
        self.assertEqual(checks.identity_problems(save, ctl, False), [])
        self.assertEqual(checks.completeness_problems(save, ctl), [])
        self.assertTrue(checks.identity_problems(save, hyb, False))
        self.assertTrue(checks.completeness_problems(save, hyb))
        cmp = checks.reload_compare(ctl, hyb, until=sc["until_frame"])
        self.assertEqual(cmp["after_load"]["frames_compared"], 19)
        self.assertEqual(checks.judge_test(save, cmp, 0, {"rc": 0})["status"], "crash")

    def test_malformed_fractional_and_duplicate_frame_tables_are_refused(self):
        self.assertRaises(ValueError, checks._frames, {"25.9": 1})
        self.assertRaises(ValueError, checks._frames, [(25.9, 1)])
        self.assertRaises(ValueError, checks._frames, [(25, 1), (25, 2)])
        self.assertRaises(ValueError, checks._frames, {"25": 1, "025": 2})
        self.assertRaises(ValueError, checks._frames, [(True, 1)])

    def test_duplicate_json_frame_keys_are_refused_on_decode(self):
        """Round-4 attack: raw JSON holding '"25":999,"25":175' must fail on both run and retail control."""
        raw_good = json.dumps(nightly_record(self.udun, self.image_sha))
        raw_dup = raw_good.replace('"25": 175', '"25": 999, "25": 175', 1)
        self.assertIn('"25": 999, "25": 175', raw_dup)
        # 1. Duplicate key in hybrid run
        def launcher_dup_run(cmd, **kw):
            out = Path(cmd[2]) / "out"
            out.mkdir(parents=True)
            (out / "record_real.json").write_text(raw_dup)
            (out / "done.json").write_text(json.dumps({"rc": 0}))
            return subprocess.CompletedProcess(cmd, 0, "", "")
        v = self.stage(launcher_dup_run)
        self.assertEqual(v["status"], "crash", v)
        self.assertIn("duplicate JSON key", v["detail"])
        # 2. Duplicate key in retail control
        raw_ctrl = json.dumps(nightly_record(self.udun, "r" * 64)).replace('"25": 175', '"25": 999, "25": 175', 1)
        (self.d / "image/records/udun-1000.json").write_text(raw_ctrl)
        v2 = self.stage(self.write_run(nightly_record(self.udun, self.image_sha)))
        self.assertEqual(v2["status"], "crash", v2)
        self.assertIn("duplicate JSON key", v2["detail"])


class TestControlVerdict(unittest.TestCase):
    """checks.judge_test for the control, as both the nightly and local.py use it."""
    control = next(t for t in checks.TESTS if t["name"] == "control")
    retail = {"crcs": {str(f): f * 7 for f in range(25, 1001, 25)}}

    def run_of(self, frames, perturbed=500):
        return {"crcs": {str(f): f * 7 + (f >= 500) for f in frames},
                "perturbed": {"frame": perturbed} if perturbed is not None else None}

    def verdict(self, run):
        return checks.judge_test(self.control, checks.crc_compare(self.retail, run, 1000), 0, {"rc": 0})["status"]

    def test_complete_control_caught_at_500_passes(self):
        self.assertEqual(self.verdict(self.run_of(range(25, 1001, 25))), "pass")

    def test_only_frames_500_and_1000_fails(self):
        self.assertNotEqual(self.verdict(self.run_of([500, 1000])), "pass")
        self.assertNotEqual(self.verdict(self.run_of([500, 1000], perturbed=None)), "pass")

    def test_change_not_at_500_fails(self):
        for frame in (None, 475, 525):
            with self.subTest(frame=frame):
                self.assertNotEqual(self.verdict(self.run_of(range(25, 1001, 25), perturbed=frame)), "pass")

    def test_missing_frame_before_500_fails(self):
        self.assertNotEqual(self.verdict(self.run_of([f for f in range(25, 1001, 25) if f != 250])), "pass")


# --------------------------------------------------------------------------- P1 #6: index.json
def sample_index():
    return {"order": ["build/a.obj", "build/x.lib", "build/exit_link/retail.def"], "objects": {
        "build/a.obj": {"defs": {"_f": [True, "code", 10, ".text", 1], "_g": [False, "data", 4, ".data", 2]},
                        "undefs": ["_h"], "weak": {"_w": "_f"}, "refs": {"_h": [1]},
                        "secs": {1: [True, 2, 0, "_f"], 3: [False, 0, 0, None]},
                        "alt": [("_a", "_b")], "include": ["_inc"]},
        "build/x.lib": {"lib": True, "defs": {"_imp": [False, "lib", 0, ""]}, "undefs": [], "weak": {}},
        "build/exit_link/retail.def": {"error": "error('unpack')", "defs": {}, "undefs": [], "weak": {}}}}


class TestRefIndex(unittest.TestCase):
    def test_round_trip_restores_types(self):
        idx = sample_index()
        back = refindex.from_json(json.loads(refindex.to_json(idx)))
        self.assertEqual(back, idx)
        self.assertEqual(back["objects"]["build/a.obj"]["alt"], [("_a", "_b")])
        self.assertEqual(sorted(back["objects"]["build/a.obj"]["secs"]), [1, 3])

    def test_deterministic(self):
        self.assertEqual(refindex.to_json(sample_index()), refindex.to_json(sample_index()))

    def test_refuses_malformed(self):
        good = json.loads(refindex.to_json(sample_index()))
        for label, edit in (("schema", lambda d: d.update(schema="other")),
                            ("version", lambda d: d.update(version=2)),
                            ("order", lambda d: d["order"].append("build/missing.obj")),
                            ("def", lambda d: d["objects"]["build/a.obj"]["defs"].update(_f=["x"])),
                            ("field", lambda d: d["objects"]["build/a.obj"].update(code="import os")),
                            ("secs", lambda d: d["objects"]["build/a.obj"]["secs"].update(x=[True, 0, 0, None]))):
            with self.subTest(label=label):
                doc = json.loads(json.dumps(good))
                edit(doc)
                with self.assertRaises(refindex.RefIndexError):
                    refindex.from_json(doc)

    def ref(self, with_pkl=False):
        d = tmpdir(self)
        (d / "build/exit_link").mkdir(parents=True)
        (d / "build/a.obj").write_bytes(b"")
        (d / "build/x.lib").write_bytes(b"not an archive")
        (d / "build/exit_link/retail.def").write_text("EXPORTS\n")
        (d / "build/exit_link/retail_resources.obj").write_bytes(b"rsrc")
        (d / "reverse").mkdir()
        (d / "reverse/functions.csv").write_text("f\n")
        (d / "reverse/data_rows.csv").write_text("d\n")
        (d / "build/exit_link/exit.rsp").write_text(
            '"build/a.obj"\n"build/x.lib"\n/DEF:"build/exit_link/retail.def"\n/INCLUDE:_x\n')
        if with_pkl:
            (d / "index.pkl").write_bytes(pickle.dumps(sample_index()))
        return d

    def test_load_prefers_json_and_checks_manifest(self):
        d = self.ref()
        (d / "index.json").write_text(refindex.to_json(sample_index()))
        with mock.patch("pickle.loads", side_effect=AssertionError("unpickled")):
            self.assertEqual(refindex.load(d, log=lambda *a: None), sample_index())
        (d / refindex.MANIFEST).write_text("\n".join(refindex.manifest_lines(d)) + "\n")
        refindex.load(d, log=lambda *a: None)
        (d / "index.json").write_text(refindex.to_json(sample_index()).replace("_imp", "_imq"))
        with self.assertRaises(refindex.RefIndexError):
            refindex.load(d, log=lambda *a: None)

    def test_pickle_needs_explicit_opt_in(self):
        d = self.ref(with_pkl=True)
        with mock.patch.dict(os.environ, {"NIGHTLY_INDEX_PICKLE": ""}), \
                mock.patch("pickle.loads", side_effect=AssertionError("unpickled")):
            with self.assertRaises(refindex.RefIndexError) as e:
                refindex.load(d, log=lambda *a: None)
        self.assertIn("NIGHTLY_INDEX_PICKLE=1", str(e.exception))
        with mock.patch.dict(os.environ, {"NIGHTLY_INDEX_PICKLE": "1"}):
            self.assertEqual(refindex.load(d, log=lambda *a: None), sample_index())

    def test_check_ref_refuses_pickle_only_base(self):
        d = self.ref(with_pkl=True)
        with self.assertRaises(SystemExit) as e:
            local.check_ref(d, False, True)
        self.assertIn("build-index", str(e.exception))

    def test_build_index_from_objects_is_deterministic_and_verified(self):
        d = self.ref(with_pkl=True)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(local.main(["build-index", str(d)]), 0)
        first = (d / "index.json").read_bytes()
        idx = refindex.from_json(json.loads(first))
        self.assertEqual(idx["order"], ["build/a.obj", "build/x.lib", "build/exit_link/retail.def"])
        self.assertTrue(idx["objects"]["build/x.lib"]["lib"])
        manifest = refindex.read_manifest(d / refindex.MANIFEST)
        self.assertIn("index.json", manifest)
        self.assertNotIn("index.pkl", manifest)
        with contextlib.redirect_stdout(io.StringIO()):
            local.main(["build-index", str(d)])
        self.assertEqual((d / "index.json").read_bytes(), first)
        with mock.patch.dict(os.environ, {"NIGHTLY_INDEX_PICKLE": ""}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(local.check_ref(d, False, True), "index.json")

    def test_manifest_detects_a_changed_object(self):
        d = self.ref()
        with contextlib.redirect_stdout(io.StringIO()):
            local.main(["build-index", str(d)])
        (d / "build/a.obj").write_bytes(b"changed")
        with self.assertRaises(SystemExit) as e:
            local.check_ref(d, False, True)
        self.assertIn("build/a.obj", str(e.exception))

    def test_manifest_must_cover_every_link_input(self):
        d = self.ref()
        with contextlib.redirect_stdout(io.StringIO()):
            local.main(["build-index", str(d)])
        full = (d / refindex.MANIFEST).read_text()
        only_index = [l for l in full.splitlines() if l.endswith("  index.json")]
        (d / refindex.MANIFEST).write_text("\n".join(only_index) + "\n")
        with self.assertRaises(refindex.RefIndexError) as e:
            refindex.verify_manifest(d)
        self.assertIn("every file the link reads", str(e.exception))
        with self.assertRaises(SystemExit):
            local.check_ref(d, False, True)
        for missing in ("build/a.obj", "reverse/functions.csv", "build/exit_link/exit.rsp"):
            with self.subTest(missing=missing):
                (d / refindex.MANIFEST).write_text("".join(l + "\n" for l in full.splitlines()
                                                           if not l.endswith("  " + missing)))
                with self.assertRaises(refindex.RefIndexError) as e:
                    refindex.verify_manifest(d)
                self.assertIn(missing, str(e.exception))
        (d / refindex.MANIFEST).write_text(full)
        self.assertGreater(refindex.verify_manifest(d), 5)

    def test_hybrid_bridges_through_the_abi_check(self):
        text = (NIGHTLY / "planner/hybrid.py").read_text()
        for call in ('abi.compatible(n, m, "rva")', 'abi.compatible(n, c_[0], "name")',
                     'abi.compatible(n_, tgt, "rebind")'):
            self.assertEqual(text.count(call), 1, call)

    def test_hybrid_reads_through_refindex(self):
        text = (NIGHTLY / "planner/hybrid.py").read_text()
        self.assertNotIn("pickle", text)
        self.assertIn("refindex.load(base, log)", text)


# --------------------------------------------------------------------------- P2: shards
class TestShards(unittest.TestCase):
    def test_downloads_only_the_latest_attempt(self):
        d = tmpdir(self)
        calls = []
        names = ["nightly-shard-0-a1", "nightly-shard-0-a2", "nightly-shard-1-a1", "nightly-shard-summary-0-a2",
                 "nightly-shard-2-a3"]

        def gh(*args):
            calls.append(args)
            if args[:2] == ("run", "view"):
                return "2\n"
            if args[0] == "api":
                return "\n".join(names) + "\n"
            if args[:2] == ("run", "download"):
                dst = Path(args[args.index("-D") + 1])
                dst.mkdir(parents=True)
                (dst / "shard.json").write_text(json.dumps({"sha": SHA}))
                return ""
            raise AssertionError(args)
        with mock.patch.object(local, "gh", gh), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(local.main(["shards", str(d / "s"), "--run", "7", "--expected", "2"]), 0)
        got = [a[a.index("-n") + 1] for a in calls if a[:2] == ("run", "download")]
        self.assertEqual(got, ["nightly-shard-0-a2", "nightly-shard-1-a1"])

    def test_missing_shard_is_refused(self):
        d = tmpdir(self)
        gh = lambda *a: "1\n" if a[:2] == ("run", "view") else "nightly-shard-0-a1\n"      # noqa: E731
        with mock.patch.object(local, "gh", gh), self.assertRaises(SystemExit) as e:
            local.main(["shards", str(d / "s"), "--run", "7", "--expected", "2"])
        self.assertIn("[1]", str(e.exception))

    def test_pick_matches_select(self):
        self.assertEqual(select_shards.pick(["p0-a1", "p0-a3", "p1-a2", "p2-a1"], "p", 2, 2),
                         {0: (1, "p0-a1"), 1: (2, "p1-a2")})


# --------------------------------------------------------------------------- P2: play.sh
@unittest.skipUnless(shutil.which("bash") and os.name != "nt", "play.sh runs under bash on Linux")
class TestPlaySh(unittest.TestCase):
    def setUp(self):
        d = self.d = tmpdir(self)
        self.r = d / "nightly"
        for sub in ("game", "prefix64/dosdevices", "py64", "appdata", "harness/tools"):
            (self.r / sub).mkdir(parents=True)
        (self.r / "game/small.ini").write_text("x")
        (self.r / "harness/tools/game_smoke.py").write_text("")
        self.img = d / "tier/exit.exe"
        self.img.parent.mkdir()
        self.img.write_bytes(b"image")
        (d / "tier/exit.map").write_text("map")
        (d / "tier/image_receipt.json").write_text('{"image_sha256": "x"}')
        self.temp = d / "runner-temp"
        self.temp.mkdir()
        self.bin = d / "bin"
        self.bin.mkdir()

    def stub(self, name, body):
        p = self.bin / name
        p.write_text("#!/bin/sh\n" + body + "\n")
        p.chmod(0o755)

    def run_play(self, path):
        return subprocess.run(["bash", str(NIGHTLY / "play.sh"), str(self.d / "job"), str(self.img), str(self.r),
                               "game_smoke.py", "record"], capture_output=True, text=True, timeout=120,
                              env=dict(os.environ, PATH=path, RUNNER_TEMP=str(self.temp)))

    def test_missing_receipt_fails_before_allocating(self):
        (self.d / "tier/image_receipt.json").unlink()
        r = self.run_play(os.environ["PATH"])
        self.assertEqual(r.returncode, 92, r.stderr)
        self.assertIn("image_receipt.json", r.stderr)
        self.assertEqual(list(self.temp.iterdir()), [])
        self.assertFalse((self.d / "job").exists())

    def test_missing_command_fails_before_allocating(self):
        r = self.run_play(str(self.bin) + ":/usr/bin:/bin")
        self.assertEqual(r.returncode, 91, r.stderr)
        self.assertEqual(list(self.temp.iterdir()), [])

    def test_a_single_staging_failure_exits_93(self):
        for cmd in ("wine", "wineserver", "Xvfb", "xauth", "mcookie"):
            self.stub(cmd, "exit 0")
        (self.r / "game/sub").mkdir()
        (self.r / "game/sub/other.ini").write_text("y")
        self.stub("cp", 'case "$*" in *small.ini*) exit 1;; esac; exec /bin/cp "$@"')
        r = self.run_play(f"{self.bin}:{os.environ['PATH']}")
        self.assertEqual(r.returncode, 93, r.stderr)
        self.assertIn("small.ini copied", r.stderr)
        self.assertFalse((self.d / "job/out/done.json").exists())
        self.assertEqual(list(self.temp.iterdir()), [])                    # the trap removed the slot

    def test_stages_image_map_and_receipt_and_cleans_up(self):
        if os.path.exists("/tmp/.X11-unix/X91"):
            self.skipTest("display :91 in use")
        self.stub("wine", 'case "$2" in *tools*) echo "{\\"ran\\": true}" > "$PWD/build/stub.json";; esac; exit 0')
        self.stub("wineserver", "exit 0")
        self.stub("Xvfb", "exec sleep 30")
        self.stub("xauth", "exit 0")
        self.stub("mcookie", "echo 0123456789abcdef")
        r = self.run_play(f"{self.bin}:{os.environ['PATH']}")
        self.assertEqual(r.returncode, 0, r.stderr)
        job = self.d / "job"
        self.assertEqual(sorted(p.name for p in (job / "image").iterdir()),
                         ["exit.exe", "exit.map", "image_receipt.json"])
        self.assertEqual((job / "image/image_receipt.json").read_text(), '{"image_sha256": "x"}')
        self.assertEqual(json.loads((job / "out/done.json").read_text())["rc"], 0)
        self.assertTrue((job / "out/stub.json").is_file())
        self.assertEqual(list(self.temp.iterdir()), [])                    # the trap removed the slot

    def test_output_collection_copy_failure_exits_93(self):
        if os.path.exists("/tmp/.X11-unix/X91"):
            self.skipTest("display :91 in use")
        self.stub("wine", 'case "$2" in *tools*) echo "{\\"ran\\": true}" > "$PWD/build/stub.json";; esac; exit 0')
        self.stub("wineserver", "exit 0")
        self.stub("Xvfb", "exec sleep 30")
        self.stub("xauth", "exit 0")
        self.stub("mcookie", "echo 0123456789abcdef")
        self.stub("cp", 'case "$*" in *stub.json*) exit 1;; esac; exec /bin/cp "$@"')
        r = self.run_play(f"{self.bin}:{os.environ['PATH']}")
        self.assertEqual(r.returncode, 93, r.stderr)
        self.assertIn("stub.json copied", r.stderr)
        self.assertFalse((self.d / "job/out/done.json").exists())
        self.assertEqual(list(self.temp.iterdir()), [])

    def test_output_enumeration_find_failure_exits_93(self):
        if os.path.exists("/tmp/.X11-unix/X91"):
            self.skipTest("display :91 in use")
        self.stub("wine", 'case "$2" in *tools*) echo "{\\"ran\\": true}" > "$PWD/build/stub.json";; esac; exit 0')
        self.stub("wineserver", "exit 0")
        self.stub("Xvfb", "exec sleep 30")
        self.stub("xauth", "exit 0")
        self.stub("mcookie", "echo 0123456789abcdef")
        self.stub("find", 'case "$*" in *harness/build*) exit 1;; esac; exec /usr/bin/find "$@"')
        r = self.run_play(f"{self.bin}:{os.environ['PATH']}")
        self.assertEqual(r.returncode, 93, r.stderr)
        self.assertIn("output files listed", r.stderr)
        self.assertFalse((self.d / "job/out/done.json").exists())
        self.assertEqual(list(self.temp.iterdir()), [])


# --------------------------------------------------------------------------- planner/abi.py: bridge safety
class TestAbi(unittest.TestCase):
    BOOL = "?getProductionUpdateInterface@Object@@QAEPAVProductionUpdateInterface@@_N@Z"
    VOID = "?getProductionUpdateInterface@Object@@QAEPAVProductionUpdateInterface@@XZ"
    RETAIL_BOOL = "?rva0028BC58@Object@@QAEPAXH@Z"

    def test_reads_conventions_and_argument_bytes(self):
        cases = {self.BOOL: ("thiscall", "int32", [4]), self.VOID: ("thiscall", "int32", []),
                 "?canAffordCommandPoints@Command@@QAE_NPBVThingTemplate@@H@Z": ("thiscall", "int8", [4, 4]),
                 "?inList@@YA_NHHPBH@Z": ("cdecl", "int8", [4, 4, 4]),
                 "?Rva000518E0Thunk@@YGXPAX@Z": ("stdcall", "void", [4]),
                 "?f@@YANN_JM@Z": ("cdecl", "float", [8, 8, 4]),
                 "??0UpgradeMaskType@@QAE@ABU0@@Z": ("thiscall", "void", [4]),
                 "?rva0028CFB2@Object@@QAEXABVModelConditionFlags@@0@Z": ("thiscall", "void", [4, 4]),
                 "?g@@YAXVBig@@@Z": ("cdecl", "void", [None]),
                 "?f@C@@QAGXH@Z": ("stdcall", "void", [4, 4]),
                 "?f@C@@SGXH@Z": ("stdcall", "void", [4]),
                 "??_GW3DDefaultDraw@@UAEPAXI@Z": ("thiscall", "int32", [4])}
        for name, want in cases.items():
            with self.subTest(name=name):
                self.assertEqual(abi.signature(name), want)

    def test_data_and_c_names_are_not_functions(self):
        for name in ("?gpObjectPrototype@@3PAVAptValue@@A", "??_7W3DDefaultDraw@@6B@", "_fprintf"):
            self.assertIsNone(abi.signature(name))

    def test_the_frame_6_bridge_is_refused(self):
        """bool overload -> no-argument body: the callee does not pop the caller's 4 bytes."""
        for evidence in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible(self.BOOL, self.VOID, evidence), evidence)
        self.assertTrue(abi.compatible(self.BOOL, self.RETAIL_BOOL, "rebind"))

    def test_astra_abi_edge_cases_are_refused(self):
        """Fastcall register vs stack imbalance, implicit stdcall this, and EAX vs ST(0) returns."""
        # P1 #1: fastcall double (8 stack bytes) vs two ints (0 stack bytes in ECX/EDX)
        self.assertFalse(abi.compatible("?f@C@@YIXN@Z", "?f@C@@YIXHH@Z", "name"))
        self.assertFalse(abi.compatible("?f@C@@YIXN@Z", "?f@C@@YIXHH@Z", "rva"))
        # P1 #2: non-static stdcall member (stack this + int = 8 popped) vs static stdcall (4 popped)
        for ev in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible("?f@C@@QAGXH@Z", "?f@C@@SGXH@Z", ev), ev)
        # P1 #3: int (EAX) vs double (ST(0)) return register mismatch
        for ev in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible("?f@C@@QAEHXZ", "?f@C@@QAENXZ", ev), ev)
        # R2 P1 #1: fastcall float arg (stack, ret 4) vs int arg (ECX, ret 0)
        for ev in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible("?f@@YIXM@Z", "?f@@YIXH@Z", ev), ev)
        # R2 P1 #2: unknown UDT param size must not bypass known float vs int return mismatch
        for ev in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible("?f@C@@QAEHUBig@@@Z", "?h@C@@QAENUBig@@@Z", ev), ev)
        # R2 P1 #3: narrow bool/char/short callee (AL/AX) vs int caller (EAX) leaves upper EAX garbage
        for ev in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible("?j@C@@QAEHXZ", "?j@C@@QAE_NXZ", ev), ev)
            self.assertFalse(abi.compatible("?j@C@@QAEHXZ", "?j@C@@QAEFXZ", ev), ev)
        # Reverse (bool caller -> int callee): refused by spelling alone, allowed when tied by retail address/rebind
        self.assertFalse(abi.compatible("?j@C@@QAE_NXZ", "?j@C@@QAEHXZ", "name"))
        self.assertTrue(abi.compatible("?j@C@@QAE_NXZ", "?j@C@@QAEHXZ", "rebind"))
        # R3 P1 #1: int64 caller vs int32 callee (EDX garbage), int32/UDT caller vs void callee
        for ev in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible("?f@@YA_JXZ", "?f@@YAHXZ", ev), ev)
            self.assertFalse(abi.compatible("?f@@YAHXZ", "?f@@YAXXZ", ev), ev)
            self.assertFalse(abi.compatible("?f@C@@QAE?AUBig@@XZ", "?f@C@@QAEXXZ", ev), ev)
        # R3 P1 #2: fastcall equal popped bytes (4) but pointer shifts from stack to EDX
        for ev in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible("?f@@YIXHHPAX@Z", "?f@@YIXMHPAX@Z", ev), ev)
        # R3 P1 #3: identical unknown UDT cancels, leaving provable 4-byte or cdecl-vs-stdcall imbalance
        for ev in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible("?f@C@@QAEXUBig@@@Z", "?f@C@@QAEXUBig@@H@Z", ev), ev)
            self.assertFalse(abi.compatible("?f@@YAXUBig@@@Z", "?f@@YGXUBig@@@Z", ev), ev)
        # R4 P1 #1: cross-convention register mismatches (cdecl vs fastcall, thiscall vs fastcall member)
        for ev in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible("?f@@YAXH@Z", "?f@@YIXH@Z", ev), ev)
            self.assertFalse(abi.compatible("?f@C@@QAEXXZ", "?f@C@@QAIXH@Z", ev), ev)
        # R4 P1 #2: fastcall stack slot widths swapped (double/float vs float/double)
        for ev in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible("?f@@YIXHNM@Z", "?f@@YIXHMN@Z", ev), ev)
        # R4 P1 #3: partial aggregate cancellation (extra UDT or cdecl-vs-stdcall different UDTs)
        for ev in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible("?f@C@@QAEXUBig@@@Z", "?f@C@@QAEXUBig@@USmall@@@Z", ev), ev)
            self.assertFalse(abi.compatible("?f@@YAXUBig@@@Z", "?f@@YGXUSmall@@@Z", ev), ev)
        # R5 P1 #1: repeated aggregate sizes must satisfy exact integer multiple-of-4 Diophantine sum
        for ev in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible("?f@@YIXUBig@@00@Z", "?f@@YIXNMM@Z", ev), ev)
            self.assertFalse(abi.compatible("?f@@YIXUA@@0UB@@11@Z", "?f@@YIXNNN@Z", ev), ev)
        # R5 P1 #2: cdecl matching aggregate prefix must not hide wider trailing arg or caller shortfall
        for ev in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible("?f@@YAXUBig@@H@Z", "?f@@YAXUBig@@N@Z", ev), ev)
            self.assertFalse(abi.compatible("?f@@YAXUA@@UB@@H@Z", "?f@@YAXUB@@UA@@N@Z", ev), ev)
            self.assertFalse(abi.compatible("?f@@YAXHH@Z", "?f@@YAXUBig@@N@Z", ev), ev)
        # R6 P1/P2: mixed two-sided GCD, non-positional symbolic offset collision, large-remainder exact DP
        for ev in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible("?f@@YGXUA@@0@Z", "?f@@YGXUB@@0H@Z", ev), ev)
            self.assertFalse(abi.compatible("?f@@YAXUA@@HHHH@Z", "?f@@YAXNUA@@N@Z", ev), ev)
        self.assertFalse(abi._udt_sum_feasible([100, 101], 17200))
        # R7 P1: forced aggregate size (2A + 4 = 12 => A = 4) exposes offset-4 int vs double mismatch
        for ev in ("name", "rva", "rebind"):
            self.assertFalse(abi.compatible("?f@@YGXUA@@H0@Z", "?f@@YGXHN@Z", ev), ev)
        # Hidden sret bound: sret-sized difference (+4) allowed on rva/rebind, gross mismatch refused
        self.assertTrue(abi.compatible("?f@C@@QAE?AUBig@@XZ", "?f@C@@QAEPAXPAX@Z", "rva"))
        self.assertFalse(abi.compatible("?f@C@@QAE?AUBig@@HHH@Z", "?f@C@@QAEHXZ", "rva"))
        # P2: const-qualified array reference parses cleanly
        self.assertEqual(abi.signature("?arr@@YAXABY01H@Z"), ("cdecl", "void", [4]))
        self.assertTrue(abi.compatible("?arr@@YAXABY01H@Z", "?arr@@YAXAAY01H@Z", "name"))

    def test_name_bridges_need_equal_signatures(self):
        refused = [("??0UpgradeMaskType@@QAE@ABU0@@Z", "??0UpgradeMaskType@@QAE@XZ"),
                   ("??0BroadcastStealthUpdateModuleData@@QAE@XZ",
                    "??0BroadcastStealthUpdateModuleData@@QAE@PAUFamVtableEmissionTag@@@Z"),
                   ("?Create_Render_Obj@@YAPAVRenderObjClass@@PBDMABURenderObjRecolor@@@Z",
                    "?Create_Render_Obj@@YAPAVRenderObjClass@@PBD@Z"),
                   ("?XferDamageType@@YAAAVXfer@@PAV1@PAW4DamageType@@@Z", "?XferDamageType@@YAXPAVXfer@@PAH@Z"),
                   ("?g@@YAXVBig@@@Z", "?g@@YAXVOther@@@Z")]
        for a, b in refused:
            with self.subTest(name=a):
                self.assertFalse(abi.compatible(a, b, "name"))
        accepted = [("?inList@@YA_NHHPBH@Z", "?inList@@YA_NHHQBH@Z"),
                    ("?xfer@UpdateModule@@MAEXPAVXfer@@@Z", "?xfer@UpdateModule@@UAEXPAVXfer@@@Z"),
                    ("?gpObjectPrototype@@3PAVAptValue@@A", "?gpObjectPrototype@@3PAVAptPrototype@@A")]
        for a, b in accepted:
            with self.subTest(name=a):
                self.assertTrue(abi.compatible(a, b, "name"))

    def test_address_bridges_refuse_only_a_proven_pop_difference(self):
        accepted = [("?Rva004A11CEGet@@YAHXZ", "?GetSnapshotName@RepairDockUpdate@@MBEPBDXZ"),
                    ("?Rva000408C0NonzeroByte4@@YI_NPBE@Z", "?CanRead@DebugIOCon@@UAE_NXZ"),
                    ("?removeShadow@W3DShadowManager@@QAEXPAVShadow@@@Z", "?Rva000518E0Thunk@@YGXPAX@Z"),
                    ("?Rva0026F28BParse@@YAXPAVINI@@PAX1PBX@Z", "?Rva0026F28BParse@@YAXPAVINI@@PAXPAI@Z"),
                    ("?Rva0023FC23@@YAHPAUOut00524477@@PAHH@Z",
                     "??$make_pair@HVAsciiString@@@_STL@@YA?AU?$pair@HVAsciiString@@@0@ABHABVAsciiString@@@Z")]
        for a, b in accepted:
            with self.subTest(name=a):
                self.assertTrue(abi.compatible(a, b, "rva"))
                self.assertTrue(abi.compatible(a, b, "rebind"))
        self.assertFalse(abi.compatible("?f@X@@QAEXH@Z", "?g@Y@@QAEXXZ", "rva"))
        self.assertFalse(abi.compatible("?f@@YGXH@Z", "?g@@YGXHH@Z", "rva"))

    def test_every_rebind_input_passes(self):
        for name, spec in json.loads((NIGHTLY / "inputs/rebinds.json").read_text()).items():
            with self.subTest(name=name):
                self.assertTrue(abi.compatible(name, spec["to"], "rebind"))

    def test_the_frame_6_rebind_is_an_input(self):
        spec = json.loads((NIGHTLY / "inputs/rebinds.json").read_text())[self.BOOL]
        self.assertEqual(spec["to"], self.RETAIL_BOOL)

    def test_sandbox_guard_blocks_before_delete_and_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_appdata = root / "real_appdata"
            fake_appdata.mkdir()
            sentinel = fake_appdata / "job" / "keep.txt"
            sentinel.parent.mkdir()
            sentinel.write_text("precious")
            old_appdata = os.environ.get("APPDATA")
            os.environ["APPDATA"] = str(fake_appdata)
            try:
                for muted in (True, False):
                    with self.assertRaises(SystemExit):
                        local.run_test({"tool": "x", "args": [], "timeout": 1}, sentinel.parent, root, root, None, False, muted=muted)
                self.assertTrue(sentinel.exists(), "sandbox guard must refuse BEFORE deleting anything")
                # Symlinked job pointing outside must be refused
                linked = root / "linked_job"
                linked.symlink_to(fake_appdata, target_is_directory=True)
                with self.assertRaises(SystemExit):
                    local.run_test({"tool": "x", "args": [], "timeout": 1}, linked, root, root, None, False, muted=True)
                self.assertTrue(sentinel.exists())
                # R2 P1 #4: linked job/harness pointing at external dir must be refused BEFORE remove_shadow
                job2 = root / "job2"
                job2.mkdir()
                ext_link = fake_appdata / "ext_link"
                ext_link.symlink_to(root)
                (job2 / "harness").symlink_to(fake_appdata, target_is_directory=True)
                for muted in (True, False):
                    with self.assertRaises(SystemExit):
                        local.run_test({"tool": "x", "args": [], "timeout": 1}, job2, root, root, None, False, muted=muted)
                self.assertTrue(ext_link.is_symlink(), "linked harness must never be descended by remove_shadow")
            finally:
                if old_appdata is None:
                    os.environ.pop("APPDATA", None)
                else:
                    os.environ["APPDATA"] = old_appdata

    def test_weak_only_reference_preserves_rebind_bridge(self):
        import importlib, types
        planner_dir = str(NIGHTLY / "planner")
        if planner_dir not in sys.path:
            sys.path.insert(0, planner_dir)
        obj_a = {"secs": {}, "defs": {"_real_target": [False, "code", 16, ".text", 1]},
                 "undefs": [], "weak": {"_weak_alias": "_absent"}, "refs": {}, "include": [], "alt": []}
        main = types.SimpleNamespace(
            order=["base_a.obj"], objects={"base_a.obj": obj_a}, needed=[],
            rva_names={}, name_rvas={},
        )
        rb = types.SimpleNamespace(tu_rows={}, rva_rows={}, name_rvas={})
        with tempfile.TemporaryDirectory() as tmp:
            rbf = Path(tmp) / "rebinds.json"
            rbf.write_text(json.dumps({"_weak_alias": {"to": "_real_target"},
                                       "_unused_alias": {"to": "_real_target"}}))
            env = {
                "NIGHTLY_WORK": str(NIGHTLY),
                "NIGHTLY_GIT_DIR": tmp,
                "NIGHTLY_BASELINE": tmp,
                "NIGHTLY_VC_ROOT": tmp,
                "NIGHTLY_REBINDS_FILE": str(rbf),
            }
            with mock.patch.dict(os.environ, env), mock.patch.dict(sys.modules):
                sys.modules.pop("hybrid", None)
                hybrid = importlib.import_module("hybrid")
                resolve = importlib.import_module("resolve")
                res = hybrid.plan(main, rb, [], {}, set(), set(), rounds=4)
        self.assertEqual(res["bridges"].get("_weak_alias"), "_real_target")
        self.assertNotIn("_unused_alias", res["bridges"])
        self.assertIn("_unused_alias", res["rebinds_skipped"])
        idx = dict(res["index"])
        idx["<bridges>"] = {"secs": {}, "defs": {}, "undefs": [], "weak": {}, "refs": {}, "include": [],
                            "alt": sorted(res["bridges"].items())}
        r2 = resolve.resolve(res["order"] + ["<bridges>"], idx, extra_needed=[])
        self.assertEqual(r2["unresolved"], {})


if __name__ == "__main__":
    unittest.main()
