"""Offline tests of ci/nightly/local.py, planner/refindex.py and play.sh: python3 -B -m unittest discover -s ci/nightly/tests"""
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
b = dict(spec.get("default", {}), **spec.get(key, {}))
arg = lambda flag, cast=str: cast(a[a.index(flag) + 1]) if flag in a else None
until, every = arg("--until-frame", int), arg("--crc-every", int)
diverge = b.get("diverge", perturb)
def crcs(lo, hi):
    hi = min(hi, b.get("last_frame", hi))
    return {str(f): f * 7 + (1 if diverge is not None and f >= diverge else 0) for f in range(lo, hi + 1, every)}
if b.get("write", True):
    sc = {"kind": "determinism" if a[0] == "record" else "reload", "map": arg("--map"), "seed": arg("--seed", int),
          "players": 2, "player": "--player" in a, "ai": True, "crc_every": every, "until_frame": until,
          "perturb_frame": perturb}
    sc.update(b.get("scenario", {}))
    img = spec["retail_sha"] if retail else hashlib.sha256(Path(arg("--real-image")).read_bytes()).hexdigest()
    rec = {"outcome": b.get("outcome", "pass"), "image": image, "scenario": sc,
           "receipt": {"image_kind": "retail" if retail else "diagnostic", "image_sha256": b.get("sha", img)}}
    if a[0] == "record":
        rec["crcs"] = crcs(every, until)
    else:
        rec["crcs_before_load"], rec["crcs"] = crcs(every, 175), crcs(every, until)
    (ROOT / "build/game" / (key + ".json")).write_text(json.dumps(rec))
sys.exit(b.get("rc", 0))
'''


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
        self.spec = {"log": str(self.log), "retail_sha": sha(self.retail)}
        os.environ["FAKE_SMOKE"] = str(d / "spec.json")
        self.addCleanup(os.environ.pop, "FAKE_SMOKE", None)
        p = [mock.patch.object(local, "IS_WINDOWS", True), mock.patch.object(local, "BASELINE", d / "baseline.dat")]
        for x in p:
            x.start()
            self.addCleanup(x.stop)

    def play(self, tests, **behaviour):
        self.spec.update(behaviour)
        Path(os.environ["FAKE_SMOKE"]).write_text(json.dumps(self.spec))
        with contextlib.redirect_stdout(io.StringIO()):
            return local.main(["play", str(self.out), "--game-dir", str(self.d / "game"), "--harness",
                               str(self.harness), "--records", str(self.records), "--tests", tests, "--any-harness"])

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
        self.assertIn("checksum frames up to frame 1000", str(e.exception))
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
                            ("checksum frames", lambda r: r.update(crcs={"25": 1})),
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


if __name__ == "__main__":
    unittest.main()
