"""Offline tests of the nightly package: python3 -B -m unittest discover -s ci/nightly/tests"""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
NIGHTLY = HERE.parent
REPO = NIGHTLY.parent.parent
sys.path.insert(0, str(NIGHTLY))

import alarms  # noqa: E402
import checks  # noqa: E402
import plan_shards  # noqa: E402
import result  # noqa: E402

SHA = "a" * 40
CLEAN = {"rc": 0}


def record(frames, bad=()):
    return {"crcs": {str(f): (f * 7 + (1 if f in bad else 0)) for f in frames}}


class Shards(unittest.TestCase):
    def test_assignment_is_complete_disjoint_and_deterministic(self):
        sizes = {f"src/f{i}.cpp": (i * 37) % 101 + 1 for i in range(300)}
        a = plan_shards.assign(sizes, 8)
        self.assertEqual(a, plan_shards.assign(dict(reversed(list(sizes.items()))), 8))
        flat = [p for g in a for p in g]
        self.assertEqual(sorted(flat), sorted(sizes))
        self.assertEqual(len(flat), len(set(flat)))
        loads = [sum(sizes[p] for p in g) for g in a]
        self.assertLessEqual(max(loads) - min(loads), max(sizes.values()))

    def test_source_files_reads_ls_tree(self):
        class G:
            def value(self, *a):
                return ("100644 blob 1111 120\tsrc/a.cpp\n100644 blob 2222 30\tsrc/b.c\n"
                        "100644 blob 3333 9\tsrc/c.h\n100644 blob 4444 9\tsrc/d.CPP\n100644 blob 5555 7\tsrc/e.txt")
        self.assertEqual(plan_shards.source_files(G(), SHA), {"src/a.cpp": 120, "src/b.c": 30, "src/d.CPP": 9})

    def test_zero_shards_refused(self):
        with self.assertRaises(ValueError):
            plan_shards.assign({"src/a.cpp": 1}, 0)


class Compare(unittest.TestCase):
    frames = range(25, 1001, 25)

    def test_equal_run_passes(self):
        f = checks.crc_compare(record(self.frames), record(self.frames), 1000)
        self.assertEqual((f["frames_compared"], f["frames_equal"], f["first_divergent_frame"]), (40, 40, None))
        v = checks.judge_test(checks.TESTS[0], f, 0, CLEAN)
        self.assertEqual(v["status"], "pass")

    def test_differing_frame_is_reported(self):
        f = checks.crc_compare(record(self.frames), record(self.frames, bad={300, 400}), 1000)
        v = checks.judge_test(checks.TESTS[0], f, 0, CLEAN)
        self.assertEqual((v["status"], v["first_divergent_frame"]), ("differs", 300))
        self.assertIn("first differing frame 300", v["detail"])

    def test_short_run_is_a_crash(self):
        f = checks.crc_compare(record(self.frames), record(range(25, 501, 25)), 1000)
        v = checks.judge_test(checks.TESTS[0], f, 1, CLEAN)
        self.assertEqual(v["status"], "crash")
        self.assertIn("expected 40 compared frames; found 20", v["detail"])

    def test_no_record_is_a_crash(self):
        self.assertEqual(checks.judge_test(checks.TESTS[0], {}, 1, CLEAN)["status"], "crash")

    def test_control_caught_at_its_frame_passes(self):
        ctl = next(t for t in checks.TESTS if t["name"] == "control")
        run = dict(record(self.frames, bad=set(range(500, 1001, 25))), perturbed={"frame": 500})
        f = checks.crc_compare(record(self.frames), run, 1000)
        self.assertEqual(checks.judge_test(ctl, f, 0, CLEAN)["status"], "pass")

    def test_control_not_caught_fails(self):
        ctl = next(t for t in checks.TESTS if t["name"] == "control")
        f = checks.crc_compare(record(self.frames), dict(record(self.frames), perturbed={"frame": 500}), 1000)
        self.assertEqual(checks.judge_test(ctl, f, 0, CLEAN)["status"], "control-blind")
        f = checks.crc_compare(record(self.frames), dict(record(self.frames, bad={250}), perturbed={"frame": 500}), 1000)
        self.assertEqual(checks.judge_test(ctl, f, 0, CLEAN)["status"], "control-blind")

    def test_until_limits_the_control(self):
        f = checks.crc_compare(record(range(25, 5001, 25)), record(range(25, 1001, 25)), 1000)
        self.assertEqual((f["frames_compared"], f["control_frames"]), (40, 40))

    def test_list_form_records(self):
        f = checks.crc_compare({"crcs": [[25, 1], [50, 2]]}, {"crcs": [["25", 1], ["50", 3]]})
        self.assertEqual(f["first_divergent_frame"], 50)

    def test_reload(self):
        save = next(t for t in checks.TESTS if t["name"] == "save")
        ctl = {"crcs": {str(f): f for f in range(625, 1126, 25)}, "crcs_before_load": {str(f): f for f in range(25, 176, 25)}}
        ok = checks.reload_compare(ctl, dict(ctl, outcome="pass"))
        self.assertEqual(checks.judge_test(save, ok, 0, CLEAN)["status"], "pass")
        bad = checks.reload_compare(ctl, dict(ctl, outcome="pass", crcs=dict(ctl["crcs"], **{"650": 9})))
        self.assertEqual(checks.judge_test(save, bad, 0, CLEAN)["status"], "differs")
        crash = checks.reload_compare(ctl, {"outcome": "crash", "crcs_before_load": ctl["crcs_before_load"]})
        self.assertEqual(checks.judge_test(save, crash, 0, CLEAN)["status"], "crash")
        self.assertEqual(checks.judge_test(save, {}, 0, CLEAN)["status"], "crash")


def write_shard(root, i, n, files, sha=SHA, matching=()):
    d = Path(root) / f"nightly-shard-{i}"
    d.mkdir(parents=True)
    with open(d / "judge.jsonl", "w") as f:
        for tu in files:
            f.write(json.dumps({"tu": tu, "functions": 2, "function_match": 2 if tu in matching else 1}) + "\n")
    (d / "shard.json").write_text(json.dumps({"sha": sha, "shard": i, "shards": n, "files": len(files), "compiled": len(files),
                                              "compile_errors": 0, "fully_matching": len(set(files) & set(matching)),
                                              "seconds": 10.0 + i}))


class Merge(unittest.TestCase):
    def test_complete_set_merges(self):
        with tempfile.TemporaryDirectory() as d:
            write_shard(d, 0, 2, ["src/a.cpp"], matching=["src/a.cpp"])
            write_shard(d, 1, 2, ["src/b.cpp"])
            res, info = checks.merge_shards(d, SHA, ["src/a.cpp", "src/b.cpp"])
            self.assertEqual([r["tu"] for r in res], ["src/a.cpp", "src/b.cpp"])
            self.assertEqual((info["files"], info["fully_matching"], info["slowest_shard_s"]), (2, 1, 11.0))

    def test_missing_shard_refused(self):
        with tempfile.TemporaryDirectory() as d:
            write_shard(d, 0, 2, ["src/a.cpp"])
            with self.assertRaisesRegex(ValueError, "every compile shard"):
                checks.merge_shards(d, SHA, ["src/a.cpp"])

    def test_foreign_commit_refused(self):
        with tempfile.TemporaryDirectory() as d:
            write_shard(d, 0, 1, ["src/a.cpp"], sha="b" * 40)
            with self.assertRaisesRegex(ValueError, "compile shards of"):
                checks.merge_shards(d, SHA, ["src/a.cpp"])

    def test_missing_file_refused(self):
        with tempfile.TemporaryDirectory() as d:
            write_shard(d, 0, 1, ["src/a.cpp"])
            with self.assertRaisesRegex(ValueError, "missing 1"):
                checks.merge_shards(d, SHA, ["src/a.cpp", "src/b.cpp"])

    def test_duplicate_refused(self):
        with tempfile.TemporaryDirectory() as d:
            write_shard(d, 0, 2, ["src/a.cpp"])
            write_shard(d, 1, 2, ["src/a.cpp"])
            with self.assertRaisesRegex(ValueError, "twice"):
                checks.merge_shards(d, SHA, ["src/a.cpp"])


def stage2(statuses=None, stopped=None, image=True, blocking=0):
    statuses = statuses or {}
    tests = {}
    for t in checks.TESTS:
        st = statuses.get(t["name"], "pass")
        tests[t["name"]] = {"name": t["name"], "status": st, "detail": f"{t['name']} {st}",
                            "frames_compared": 40, "frames_equal": 40 if st == "pass" else 10,
                            "first_divergent_frame": 300 if st == "differs" else None}
    return {"sha": SHA, "stopped": stopped, "tests": tests, "timings": {"stage_s": 1},
            "plan": {"files": 323, "functions": 5600}, "link": {"image": image, "unresolved": 0, "duplicates": 0},
            "size_check": {"blocking": blocking}, "image_sha256": "c" * 64}


def meta(compile_job="success", game_job="success", live=True):
    return {"sha": SHA, "compile_job": compile_job, "game_job": game_job, "game_live": live, "machine": None}


CINFO = {"files": 2, "compiled": 2, "compile_errors": 0, "fully_matching": 1, "shards": 8, "expected_shards": 8,
         "slowest_shard_s": 3, "problem": None}


class Result(unittest.TestCase):
    def test_clean_night(self):
        n = result.build(CINFO, stage2(), meta())
        self.assertEqual(n["result"], "pass")
        self.assertEqual((n["files_substituted"], n["functions"]), (323, 5600))
        self.assertEqual(n["checks"], {"starts": "pass", "menu": "pass", "maps": "pass", "save_load": "pass", "control": "pass"})
        a = result.alarms(n)
        self.assertEqual({k: v["failed"] for k, v in a.items()},
                         {"nightly-build": False, "nightly-crash": False, "nightly-differs": False, "nightly-control": False})
        self.assertIn("**PASS**", result.summary(n))
        self.assertEqual({k: n[k] for k in ("starts", "menu", "skirmish", "save_load", "simulation_equal", "control_caught")},
                         dict.fromkeys(("starts", "menu", "skirmish", "save_load", "simulation_equal", "control_caught"), True))
        self.assertEqual(n["equal_frames"], 160)

    def test_game_stage_not_live_is_partial_and_touches_only_build_alarm(self):
        n = result.build(CINFO, None, meta(game_job="skipped", live=False))
        self.assertEqual((n["result"], n["stages"]["link_and_play"]), ("partial", "not live"))
        self.assertEqual(set(result.alarms(n)), {"nightly-build"})
        self.assertIn("not live yet", result.summary(n))
        self.assertEqual((n["starts"], n["simulation_equal"], n["control_caught"], n["equal_frames"]), (None, None, None, None))

    def test_compile_failure(self):
        n = result.build(CINFO, None, meta(compile_job="failure", game_job="skipped"))
        self.assertEqual(n["result"], "fail")
        a = result.alarms(n)
        self.assertTrue(a["nightly-build"]["failed"])
        self.assertIn("expected the compile stage to succeed; found failure", a["nightly-build"]["detail"])

    def test_link_failure(self):
        n = result.build(CINFO, dict(stage2(), tests={}, stopped="expected a linked image; found none", image=False,
                                     link={"image": False}), meta(game_job="failure"))
        a = result.alarms(n)
        self.assertEqual(n["result"], "fail")
        self.assertTrue(a["nightly-build"]["failed"])
        self.assertNotIn("nightly-crash", a)

    def test_game_job_lost_without_result(self):
        n = result.build(CINFO, None, meta(game_job="failure"))
        self.assertEqual(n["result"], "fail")
        self.assertTrue(result.alarms(n)["nightly-build"]["failed"])

    def test_differs_and_crash(self):
        n = result.build(CINFO, stage2({"fords": "differs", "save": "crash"}), meta())
        a = result.alarms(n)
        self.assertEqual(n["result"], "fail")
        self.assertTrue(a["nightly-differs"]["failed"] and a["nightly-crash"]["failed"])
        self.assertFalse(a["nightly-control"]["failed"])
        self.assertEqual(n["frames"]["first_divergent"], {"fords": 300})
        self.assertEqual(n["checks"]["maps"], "fail")
        self.assertEqual((n["simulation_equal"], n["skirmish"], n["save_load"]), (False, False, False))

    def test_blind_control(self):
        n = result.build(CINFO, stage2({"control": "control-blind"}), meta())
        self.assertEqual(n["result"], "fail")
        self.assertTrue(result.alarms(n)["nightly-control"]["failed"])

    def test_size_check_blocks(self):
        n = result.build(CINFO, stage2(blocking=2), meta())
        self.assertEqual(n["result"], "fail")
        self.assertTrue(result.alarms(n)["nightly-build"]["failed"])

    def test_machine_time(self):
        def at(minutes):
            return (datetime(2026, 1, 1) + timedelta(minutes=minutes)).strftime(result.STAMP)
        jobs = [{"name": "Compile shard 0", "started_at": at(0), "completed_at": at(20), "labels": ["private-label"]},
                {"name": "Compile shard 1", "started_at": at(1), "completed_at": at(11), "labels": ["private-label"]},
                {"name": "Link, check and play the image", "started_at": at(21), "completed_at": at(81),
                 "labels": ["private-label"]}]
        m = result.machine_time(jobs)
        self.assertEqual(m["wall_minutes"], 81.0)
        self.assertEqual(m["runner_minutes"], {"compile": 30.0, "link_and_play": 60.0})
        self.assertNotIn("private-label", json.dumps(m))

    def test_output_is_deterministic(self):
        a = json.dumps(result.build(CINFO, stage2(), meta()), sort_keys=True)
        b = json.dumps(result.build(CINFO, stage2(), meta()), sort_keys=True)
        self.assertEqual(a, b)


class Alarms(unittest.TestCase):
    def test_commands(self):
        with tempfile.TemporaryDirectory() as d:
            cmds = alarms.commands({"nightly-build": {"failed": True, "detail": "x"},
                                    "nightly-differs": {"failed": False, "detail": "y"}}, "https://run", d)
            self.assertEqual([(c[4], c[6]) for c in cmds], [("nightly-build", "true"), ("nightly-differs", "false")])
            self.assertEqual(Path(cmds[0][8]).read_text(), "x\n")

    def test_unknown_kind_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.json"
            p.write_text(json.dumps({"nightly-other": {"failed": True, "detail": ""}}))
            self.assertEqual(alarms.main(str(p), ""), 1)


class Publish(unittest.TestCase):
    def test_publish_to_a_local_branch(self):
        sys.path.insert(0, str(NIGHTLY))
        import publish_branch
        with tempfile.TemporaryDirectory() as d:
            remote = Path(d) / "remote.git"
            subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
            res = Path(d) / "res"
            res.mkdir()
            n = result.build(CINFO, stage2(), meta())
            (res / "nightly.json").write_text(json.dumps(n))
            (res / "summary.md").write_text(result.summary(n))
            env = dict(os.environ, NIGHTLY_PUSH_TOKEN="t", GITHUB_REPOSITORY="o/r", NIGHTLY_PUSH_URL=str(remote))
            for _ in range(2):
                subprocess.run([sys.executable, "-B", str(NIGHTLY / "publish_branch.py"), str(res)], env=env, check=True,
                               capture_output=True)
            log = subprocess.run(["git", "--git-dir", str(remote), "log", "--format=%s", "nightly"],
                                 capture_output=True, text=True, check=True).stdout.split("\n")
            self.assertEqual(log[0], f"Nightly pass for main {SHA}")
            self.assertEqual(len([x for x in log if x]), 2)
            files = subprocess.run(["git", "--git-dir", str(remote), "ls-tree", "-r", "--name-only", "nightly"],
                                   capture_output=True, text=True, check=True).stdout.split()
            self.assertIn("latest.json", files)
            self.assertTrue(any(f.startswith("history/") for f in files))


class Package(unittest.TestCase):
    CHECK = REPO / "ci/public-text/check.py"

    def test_no_internal_text(self):
        if not self.CHECK.exists():
            self.skipTest("ci/public-text/check.py not beside the package")
        paths = [str(NIGHTLY)] + [str(p) for p in (REPO / ".github/workflows/nightly.yml", self.CHECK) if p.exists()]
        r = subprocess.run([sys.executable, "-B", str(self.CHECK), *paths], cwd=REPO, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_check_finds_planted_text(self):
        if not self.CHECK.exists():
            self.skipTest("ci/public-text/check.py not beside the package")
        planted = ["see ~/" + "pi" + "lot/link", "ask n" + "b1 at 16:" + "06Z", "mail " + "someone" + "@" + "example.org",
                   "the co" + "ordinator said", "run on s" + "rv1"]
        with tempfile.TemporaryDirectory() as d:
            for i, text in enumerate(planted):
                Path(d, f"f{i}.md").write_text(text + "\n")
            stamp = datetime(2026, 1, 1, 3, 17).strftime(result.STAMP)
            Path(d, "ok.md").write_text(f"stamp {stamp} and noreply 1+x@users.noreply.github.com\n")
            r = subprocess.run([sys.executable, "-B", str(self.CHECK), d], cwd=REPO, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        named = sorted(set(re.findall(r"(f\d+\.md|ok\.md):\d+: ", r.stdout)))
        self.assertEqual(named, [f"f{i}.md" for i in range(len(planted))])

    def test_workflow_rules(self):
        wf = (REPO / ".github/workflows/nightly.yml")
        if not wf.exists():
            self.skipTest("workflow not beside the package")
        text = wf.read_text()
        self.assertIn("\npermissions: {}\n", text)
        for line in text.splitlines():
            if "uses:" in line:
                self.assertRegex(line, r"uses: [\w-]+/[\w-]+@[0-9a-f]{40}$")
        # the public workflow names no machine image that holds game files, and only the PR runner var is allowed
        for line in text.splitlines():
            if "runs-on:" in line:
                self.assertIn(line.strip(), (
                    "runs-on: '${{ vars.BFME_PR_RUNNER || ''boat-small/from=bfme2-compiler-v1'' }}'",
                    "runs-on: boat-small/from=bfme2-compiler-v1",
                    "runs-on: ubuntu-24.04",
                ))
        self.assertNotIn("bfme2-nightly", text)
        self.assertNotIn("bfme2-game", text)
        compile_job = text.split("\n  compile:")[1].split("\n  publish:")[0]
        self.assertNotIn("github.token", compile_job)
        self.assertNotIn("contents: write", compile_job)
        self.assertIn("timeout-minutes: 40", compile_job)
        shards = re.search(r"shard: \[([\d, ]+)\]", compile_job).group(1)
        n_shards = int(re.search(r"SHARDS: '(\d+)'", text).group(1))
        self.assertEqual([int(x) for x in shards.split(",")], list(range(n_shards)))
        self.assertNotIn("0 to 15", compile_job)
        self.assertNotIn("1[0-5]", compile_job)
        self.assertIn("SHARD >= SHARDS", compile_job)

    def test_manifest_matches(self):
        m = NIGHTLY / "files.sha256"
        if not m.exists():
            self.skipTest("manifest written at packaging")
        r = subprocess.run(["sha256sum", "-c", "--quiet", "files.sha256"], cwd=NIGHTLY, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_vendored_planner_imports(self):
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, NIGHTLY_WORK=d, NIGHTLY_GIT_DIR=d, NIGHTLY_BASELINE=d, NIGHTLY_VC_ROOT=d)
            code = ("import sys; sys.path.insert(0, sys.argv[1]); import hybrid, resolve, coffsym, localize2, padobj, "
                    "libguard; print(hybrid.kind_of('??_7Foo@@6B@'), hybrid.kind_of('?f@X@@QAEHXZ'))")
            r = subprocess.run([sys.executable, "-B", "-c", code, str(NIGHTLY / "planner")], env=env,
                               capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), "vtable function", r.stderr)

    def test_provenance_lists_every_vendored_file(self):
        prov = json.loads((NIGHTLY / "planner/PROVENANCE.json").read_text())
        names = sorted(p.name for p in (NIGHTLY / "planner").glob("*.py"))
        self.assertEqual(sorted(prov), names)
        import hashlib
        for name, v in prov.items():
            self.assertEqual(hashlib.sha256((NIGHTLY / "planner" / name).read_bytes()).hexdigest(), v["output_sha256"])


class SharedConfig(unittest.TestCase):
    """compile_main.share_config: the ledger files are written and checked once per shard process, and every batch
    still sees the same bytes, the same ledger and the same parsed documents as without it."""
    NAMES = ("map.json", "symbols.json", "header_manifest.json")

    def setUp(self):
        import compile_main
        self.cm = compile_main
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.blobs = {"config/map.json": json.dumps({"rows": [{"rva": "0x10", "size": 4, "name": "f"}]}).encode(),
                      "config/symbols.json": json.dumps({"map_snapshot": 1, "pad": "s" * 4096}).encode(),
                      "config/header_manifest.json": json.dumps({"drafts": []}).encode(),
                      "expected/a.cpp.json": b"{}\n"}

    def tearDown(self):
        self.tmp.cleanup()

    def engine(self):
        """A stand-in for ci/managed-nt2/measure.py and the judge with the same call shapes, counting its work."""
        import types
        calls = {"entry": [], "ledger": 0, "read": [], "bytes_hashed": 0}
        blobs = self.blobs

        def data_entry(git, rev, name, root, *, max_size=128 * 1024**2):
            calls["entry"].append(name)
            if len(blobs[name]) > max_size:
                raise ValueError("A protected ledger blob exceeds its cap.")
            path = Path(root) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(blobs[name])

        judge = types.SimpleNamespace()

        def config_read(path, payload=None):
            if payload is None:
                payload = Path(path).read_bytes()
            calls["read"].append(Path(path).name)
            calls["bytes_hashed"] += len(payload)
            return json.loads(payload), hashlib.sha256(payload).digest()

        def ledger(job, verified_blobs=None):
            calls["ledger"] += 1
            raw = {}
            for name in ("map.json", "header_manifest.json", "symbols.json"):
                raw[name] = (Path(job) / "config" / name).read_bytes()
                calls["bytes_hashed"] += len(raw[name])
                if raw[name] != blobs["config/" + name]:
                    raise ValueError("candidate config/" + name + " differs from generated main")
            doc, _ = judge._config_read(Path(job) / "config/map.json", payload=raw["map.json"])
            for name in ("symbols.json", "header_manifest.json"):
                judge._config_read(Path(job) / "config" / name, payload=raw[name])
            return {int(r["rva"], 16): (r["size"], r["name"], "") for r in doc["rows"]}

        judge._config_read, judge.ledger = config_read, ledger
        return types.SimpleNamespace(data_entry=data_entry, CONFIG=self.NAMES), judge, calls

    def batches(self, measure, judge, where, count=3):
        """What the check engine does per batch: stage the config and one expected file, load the ledger, then read
        symbols.json and header_manifest.json again by path (as the judge does for every file)."""
        seen = []
        for index in range(count):
            job = self.root / where / f"batch-{index * 8}"
            for name in self.NAMES:
                measure.data_entry(None, SHA, "config/" + name, job)
            measure.data_entry(None, SHA, "expected/a.cpp.json", job, max_size=1024**2)
            loaded = judge.ledger(job)
            symbols = judge._config_read(job / "config/symbols.json")
            manifest = judge._config_read(job / "config/header_manifest.json")
            files = {name: (job / "config" / name).read_bytes() for name in self.NAMES}
            files["expected"] = (job / "expected/a.cpp.json").read_bytes()
            seen.append((loaded, symbols, manifest, files))
        return seen

    def test_same_outputs_with_one_write_one_check_and_one_parse_per_process(self):
        measure, judge, plain_calls = self.engine()
        plain = self.batches(measure, judge, "plain")
        self.assertEqual((plain_calls["entry"].count("config/map.json"), plain_calls["ledger"]), (3, 3))
        measure, judge, calls = self.engine()
        stats = self.cm.share_config(measure, judge, self.root / "config-once", self.NAMES)
        shared = self.batches(measure, judge, "shared")
        self.assertEqual(shared, plain)                 # every batch: same ledger, documents, digests and bytes
        self.assertEqual(sorted(calls["entry"]), sorted(["config/" + n for n in self.NAMES] + ["expected/a.cpp.json"] * 3))
        self.assertEqual(calls["ledger"], 1)
        self.assertEqual(sorted(calls["read"]), sorted(self.NAMES))
        size = sum(len(self.blobs["config/" + n]) for n in self.NAMES)
        self.assertEqual(calls["bytes_hashed"], 2 * size)            # one check and one parse of each file, ever
        self.assertEqual(plain_calls["bytes_hashed"], 3 * (3 * size - len(self.blobs["config/map.json"])))
        self.assertEqual(stats, {"written": 3, "linked": 9, "copied": 0, "ledger_loads": 1, "ledger_reused": 2,
                                 "documents_read": 3, "documents_reused": 6})
        for index in range(3):
            for name in self.NAMES:
                linked = self.root / "shared" / f"batch-{index * 8}" / "config" / name
                self.assertTrue(any(os.path.samefile(linked, once) for once in (self.root / "config-once").rglob(name)))
        for once in (self.root / "config-once").rglob("*.json"):
            self.assertEqual(once.stat().st_mode & 0o222, 0, once)   # read-only: a batch cannot rewrite the shared file

    def test_removing_a_batch_keeps_the_shared_files(self):
        import shutil
        measure, judge, calls = self.engine()
        self.cm.share_config(measure, judge, self.root / "config-once", self.NAMES)
        self.batches(measure, judge, "first", count=1)
        shutil.rmtree(self.root / "first" / "batch-0", ignore_errors=True)
        again = self.batches(measure, judge, "second", count=1)
        self.assertEqual(again[0][3]["map.json"], self.blobs["config/map.json"])
        self.assertEqual(calls["ledger"], 1)

    def test_a_file_that_is_not_the_shared_one_takes_the_engines_own_check(self):
        measure, judge, calls = self.engine()
        stats = self.cm.share_config(measure, judge, self.root / "config-once", self.NAMES)
        self.batches(measure, judge, "ok", count=2)
        job = self.root / "ok" / "batch-99"
        for name in self.NAMES:
            measure.data_entry(None, SHA, "config/" + name, job)
        forged = job / "config/map.json"
        forged.unlink()                                  # a different file under the same name, different bytes
        forged.write_bytes(json.dumps({"rows": []}).encode())
        with self.assertRaisesRegex(ValueError, "differs from generated main"):
            judge.ledger(job)
        self.assertEqual(calls["ledger"], 2)             # the engine's own check ran and refused it
        same = job / "config/symbols.json"
        same.unlink()                                    # a separate copy with equal bytes: read and parsed, not assumed
        same.write_bytes(self.blobs["config/symbols.json"])
        before = len(calls["read"])
        _, digest = judge._config_read(same)
        self.assertEqual((len(calls["read"]), digest),
                         (before + 1, hashlib.sha256(self.blobs["config/symbols.json"]).digest()))
        self.assertEqual(stats["ledger_reused"], 1)

    def test_a_shared_file_changed_in_place_is_no_longer_trusted(self):
        measure, judge, calls = self.engine()
        self.cm.share_config(measure, judge, self.root / "config-once", self.NAMES)
        self.batches(measure, judge, "ok", count=1)
        job = self.root / "ok" / "batch-0"
        target = job / "config/map.json"
        os.chmod(target, 0o644)
        target.write_bytes(json.dumps({"rows": []}).encode() + b" " * 7)    # same inode, new size and time
        with self.assertRaisesRegex(ValueError, "differs from generated main"):
            judge.ledger(job)

    def test_without_hard_links_each_batch_gets_the_engines_own_copy(self):
        measure, judge, calls = self.engine()
        stats = self.cm.share_config(measure, judge, self.root / "config-once", self.NAMES)
        real = os.link

        def refuse(*args, **kwargs):
            raise OSError("hard links not permitted here")
        os.link = refuse
        try:
            copied = self.batches(measure, judge, "copied", count=2)
        finally:
            os.link = real
        measure2, judge2, _ = self.engine()
        self.assertEqual(copied, self.batches(measure2, judge2, "plain", count=2))
        self.assertEqual((stats["linked"], stats["copied"], stats["written"]), (0, 6, 3))
        self.assertEqual(calls["ledger"], 2)             # copies are separate files: checked every batch, as before

    def test_options_and_other_paths_pass_through(self):
        measure, judge, calls = self.engine()
        self.cm.share_config(measure, judge, self.root / "config-once", self.NAMES)
        with self.assertRaisesRegex(ValueError, "exceeds its cap"):
            measure.data_entry(None, SHA, "config/symbols.json", self.root / "j", max_size=10)
        measure.data_entry(None, SHA, "expected/a.cpp.json", self.root / "j")
        self.assertEqual((self.root / "j/expected/a.cpp.json").stat().st_nlink, 1)

    def test_a_judge_without_the_hooks_is_refused_at_start(self):
        import types
        measure, _, _ = self.engine()
        with self.assertRaises(SystemExit):
            self.cm.share_config(measure, types.SimpleNamespace(), self.root / "config-once", self.NAMES)

    def test_judge_row_keeps_the_state_fields_only_when_present(self):
        row = {"rva": "0x10", "status": "MATCH", "pct": 100, "credited": True, "proof": "proven", "name": "f",
               "relocation_check": {"status": "MATCH"}}
        self.assertEqual(self.cm.judge_row(row), {"rva": "0x10", "status": "MATCH", "pct": 100, "credited": True,
                                                  "proof": "proven"})
        self.assertEqual(self.cm.judge_row({"rva": "0x20", "status": "MISSING"}), {"rva": "0x20", "status": "MISSING"})

    def test_compile_loop_installs_the_shared_config_and_reports_it(self):
        text = (NIGHTLY / "compile_main.py").read_text()
        self.assertIn('shared = share_config(p["measure"], judge, work / "config-once", p["config"])', text)
        self.assertLess(text.index("judge.BARE = git.path"), text.index("shared = share_config("))
        self.assertLess(text.index("shared = share_config("), text.index("commands = native_commands("))
        for item in ('counts["config"] = shared', 'counts["checker"] = PIN.get("checker")',
                     'counts["row_detail"] = True'):
            self.assertIn(item, text)

    def test_the_real_engine_has_the_names_the_hooks_replace(self):
        engine = (REPO / "ci/managed-nt2/measure.py").read_text()
        compare = (REPO / "ci/managed-check/compare.py").read_text()
        judge = (REPO / "tools/judge/bin/judge.py").read_text()
        self.assertIn("def data_entry(git, rev, name, root, *, max_size=", engine)
        self.assertIn('CONFIG = ("map.json", "symbols.json", "header_manifest.json")', engine)
        # the engine reaches all three through the module attribute, so replacing the attribute replaces the call
        self.assertIn('canary_measure.data_entry(git, base, "config/" + file, job)', compare)
        self.assertIn("ledger = judge.ledger(job)", compare)
        self.assertIn("def _config_read(path, payload=None):", judge)
        self.assertIn("def ledger(job,verified_blobs=None):", judge)


def tar_bytes(members):
    """A gzip tar from [(name, bytes or None for a folder, optional type)]."""
    import io
    import tarfile
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data, *kind in members:
            info = tarfile.TarInfo(name)
            if kind:
                info.type, info.linkname = kind[0], "index.json"
                tar.addfile(info)
            elif data is None:
                info.type = tarfile.DIRTYPE
                tar.addfile(info)
            else:
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


class HybridLink(unittest.TestCase):
    """The public Mode A link: the pinned, manifest-checked base and the record the nightly publishes."""

    def setUp(self):
        import hybrid_link
        self.hl = hybrid_link
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def base_files(self):
        files = {"index.json": json.dumps({"schema": "bfme2-link-index", "version": 1, "order": ["build/match/a.obj"],
                                           "objects": {"build/match/a.obj": {"defs": {}, "undefs": [], "weak": {}}}}).encode(),
                 "build/match/a.obj": b"object a", "build/exit_link/retail.def": b"EXPORTS\n",
                 "build/exit_link/retail_resources.obj": b"res", "reverse/functions.csv": b"rva\n",
                 "reverse/data_rows.csv": b"rva\n", "commit.txt": b"a4df5d39b2\n"}
        manifest = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items()))
        return dict(files, **{"MANIFEST.sha256": manifest.encode()})

    def archive(self, files=None, extra=()):
        files = self.base_files() if files is None else files
        members = [(".", None), ("./build", None)] + [("./" + name, data) for name, data in sorted(files.items())]
        return tar_bytes(members + list(extra))

    def opener(self, data, fail=0):
        import io
        import urllib.error
        state = {"calls": 0, "requests": []}

        def open_(request, timeout=None):
            state["calls"] += 1
            state["requests"].append(request)
            if state["calls"] <= fail:
                raise urllib.error.URLError("temporary failure in name resolution")
            return io.BytesIO(data)
        return open_, state

    def fetch(self, data, fail=0, expected=None, name="base"):
        open_, state = self.opener(data, fail)
        waits = []
        got = self.hl.fetch(self.root / name, expected=expected or hashlib.sha256(data).hexdigest(), opener=open_,
                            sleep=waits.append)
        return got, state, waits

    def test_pinned_base_is_the_public_release(self):
        hl = self.hl
        self.assertRegex(hl.REF_SHA256, r"^[0-9a-f]{64}$")
        self.assertEqual(hl.REF_URL,
                         f"https://github.com/Open-BFME/BFME2-Rebuild/releases/download/{hl.REF_TAG}/{hl.REF_ASSET}")
        self.assertIn(hl.REF_TAG, (NIGHTLY / "README.md").read_text())
        self.assertIn(hl.REF_TAG.rsplit("-", 1)[-1], (NIGHTLY / "LOCAL.md").read_text())

    def test_fetch_unpacks_and_checks_every_file_against_the_manifest(self):
        data = self.archive()
        got, state, waits = self.fetch(data, fail=2)
        self.assertEqual((got["files"], got["manifest_checked"], got["sha256"]),
                         (8, 7, hashlib.sha256(data).hexdigest()))
        self.assertEqual((state["calls"], waits), (3, [5, 10]))
        ref = self.root / "base/ref"
        self.assertEqual((ref / "build/match/a.obj").read_bytes(), b"object a")
        self.assertFalse((self.root / "base/ref.tar.gz").exists())
        request = state["requests"][0]
        self.assertTrue(request.full_url.startswith("https://github.com/Open-BFME/BFME2-Rebuild/releases/download/"))
        self.assertNotIn("authorization", {k.lower() for k in request.headers})     # public download: no token sent

    def test_download_that_does_not_arrive_is_unavailable_not_a_refusal(self):
        with self.assertRaises(self.hl.Unavailable):
            self.fetch(self.archive(), fail=3)
        self.assertFalse((self.root / "base/ref").exists())

    def test_wrong_archive_is_refused_and_nothing_is_kept(self):
        with self.assertRaisesRegex(self.hl.Refused, "expected the link base archive with SHA-256"):
            self.fetch(self.archive(), expected="0" * 64)
        self.assertFalse((self.root / "base/ref").exists())
        with self.assertRaisesRegex(self.hl.Refused, "https"):
            self.hl.download("http://example.invalid/x", self.root / "x")

    def test_archives_that_are_not_plain_data_are_refused(self):
        import tarfile
        files = self.base_files()
        cases = {
            "link": self.archive(extra=[("./evil", None, tarfile.SYMTYPE)]),
            "hard link": self.archive(extra=[("./evil2", None, tarfile.LNKTYPE)]),
            "parent": self.archive(extra=[("../escape.txt", b"x")]),
            "absolute": self.archive(extra=[("/etc/escape.txt", b"x")]),
            "pickle": self.archive(extra=[("./index.pkl", b"x")]),
            "twice": self.archive(extra=[("./COMMIT.txt", b"x")]),
            "device": self.archive(extra=[("./dev", None, tarfile.CHRTYPE)]),
        }
        for index, (label, data) in enumerate(cases.items()):
            with self.assertRaises(self.hl.Refused, msg=label):
                self.fetch(data, name=f"case{index}")
            self.assertFalse((self.root / f"case{index}/ref").exists(), label)
            self.assertFalse((self.root / "escape.txt").exists())
        with self.assertRaisesRegex(self.hl.Refused, "readable gzip tar"):
            self.fetch(b"not a tar file", name="garbage")
        tampered = dict(files, **{"build/match/a.obj": b"object b"})
        with self.assertRaisesRegex(self.hl.Refused, "link base: expected build/match/a.obj to have SHA-256"):
            self.fetch(self.archive(tampered), name="tampered")
        unlisted = dict(files, **{"build/match/extra.obj": b"x"})
        with self.assertRaisesRegex(self.hl.Refused, "expected only the files MANIFEST.sha256 lists"):
            self.fetch(self.archive(unlisted), name="unlisted")
        no_manifest = {k: v for k, v in files.items() if k != "MANIFEST.sha256"}
        with self.assertRaisesRegex(self.hl.Refused, "expected MANIFEST.sha256 and index.json"):
            self.fetch(self.archive(no_manifest), name="nomanifest")

    def test_size_limits(self):
        open_, _ = self.opener(b"x" * 4096)
        with self.assertRaisesRegex(self.hl.Refused, "at most 1024 bytes"):
            self.hl.download(self.hl.REF_URL, self.root / "big", limit=1024, opener=open_)
        real = self.hl.MAX_UNPACKED
        self.hl.MAX_UNPACKED = 16
        try:
            with self.assertRaisesRegex(self.hl.Refused, "unpack to at most 16 bytes"):
                self.fetch(self.archive(), name="bomb")
        finally:
            self.hl.MAX_UNPACKED = real

    def link_stage2(self, **change):
        s2 = {"stage": "link", "sha": SHA, "stopped": None, "index": "index.json", "timings": {"plan_and_link_s": 90.0},
              "plan": {"candidate_files": 952, "compiled": 952, "files": 781, "functions": 8866, "excluded": 171,
                       "excluded_files": ["src/a.cpp"], "predicted_unresolved": 0, "predicted_duplicates": 0,
                       "bridges": 560, "guard": None},
              "link": {"image": True, "unresolved": 0, "duplicates": 0, "seconds": 88, "first_errors": []},
              "size_check": {"findings": 3, "new": 0, "blocking": 0, "seconds": 2.0}, "image_sha256": "c" * 64}
        for key, value in change.items():
            if isinstance(value, dict) and isinstance(s2.get(key), dict):
                s2[key] = dict(s2[key], **value)
            else:
                s2[key] = value
        return s2

    def test_report_statuses(self):
        hl = self.hl
        ok = hl.report(self.link_stage2(), SHA)
        self.assertEqual((ok["status"], ok["reason"], ok["files_substituted"], ok["candidate_files"], ok["functions"],
                          ok["unresolved"], ok["duplicates"], ok["size_check_blocking"], ok["image"]),
                         ("linked", None, 781, 952, 8866, 0, 0, 0, True))
        self.assertEqual((ok["base"], ok["base_sha256"], ok["schema"]), (hl.REF_TAG, hl.REF_SHA256, "bfme2-hybrid-link/1"))
        self.assertNotIn("excluded_files", ok)
        self.assertNotIn("image_sha256", ok)
        stopped = ("expected a linked image with 0 unresolved and 0 duplicate names; found image=False unresolved=2 "
                   "duplicates=1")
        bad = hl.report(self.link_stage2(stopped=stopped, size_check=None, link={
            "image": False, "unresolved": 2, "duplicates": 1,
            "first_errors": ["a.obj : error LNK2019: unresolved external symbol _f referenced in /var/runner/work/x/y/b.obj"]}),
            SHA)
        self.assertEqual((bad["status"], bad["reason"], bad["unresolved"], bad["duplicates"]), ("refused", stopped, 2, 1))
        self.assertNotIn("/var/runner", bad["first_errors"][0])
        size = hl.report(self.link_stage2(stopped="expected no blocking size finding in the planned image; found 2 "
                                                  "blocking findings", size_check={"blocking": 2}), SHA)
        self.assertEqual((size["status"], size["size_check_blocking"]), ("refused", 2))
        guard = hl.report({"stage": "link", "sha": SHA, "timings": {},
                           "stopped": "expected every ABI bridge to be proven; found 1 refused"}, SHA)
        self.assertEqual(guard["status"], "refused")
        # link.exe did not run at all (no image, not one diagnostic): an unmeasured night, never a regression
        dead = hl.report(self.link_stage2(stopped="expected a linked image with 0 unresolved and 0 duplicate names; "
                                                  "found image=False unresolved=0 duplicates=0", size_check=None,
                                          link={"image": False, "seconds": 0}), SHA)
        self.assertEqual(dead["status"], "not measured")
        self.assertIn("expected link.exe to run to a verdict", dead["reason"])
        for stage2, reason in ((None, "expected 32 compile shards to link; found 31"), ({"stage": "play"}, None),
                               ("text", None)):
            got = hl.report(stage2, SHA, reason)
            self.assertEqual((got["status"], got["reason"]), ("not measured", reason or "no link ran"))
        other = hl.report(self.link_stage2(sha="b" * 40), SHA)
        self.assertEqual(other["status"], "not measured")
        self.assertIn("expected a link of " + SHA, other["reason"])
        unclear = hl.report(self.link_stage2(link={"unresolved": "many"}), SHA)
        self.assertEqual(unclear["status"], "refused")       # an image without a readable clean count is never "linked"

    def test_reasons_name_no_folder_and_stay_short(self):
        text = self.hl.clean("expected /var/runner/work/_temp/hybrid-link/out/stage2.json and C:\\Users\\x\\y\\z.obj\n"
                             "line two " + "w" * 500)
        self.assertNotIn("/var/runner", text)
        self.assertNotIn("C:\\Users", text)
        self.assertIn(".../stage2.json", text)
        self.assertNotIn("\n", text)
        self.assertLessEqual(len(text), 300)

    def test_command_writes_the_record_and_reads_it_back(self):
        hl = self.hl
        stage2 = self.root / "stage2.json"
        stage2.write_text(json.dumps(self.link_stage2()))
        out = self.root / "rec/hybrid-link.json"

        def run(*args):
            return subprocess.run([sys.executable, "-B", str(NIGHTLY / "hybrid_link.py"), *args],
                                  capture_output=True, text=True)
        r = run("report", str(out), "--revision", SHA, "--stage2", str(stage2))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("linked, 781 of 952 matching files substituted (8866 functions)", r.stdout)
        self.assertEqual(hl.read_report(out), hl.report(self.link_stage2(), SHA))
        stage2.write_text(json.dumps(self.link_stage2(stopped="expected 0 duplicate names; found 3",
                                                      link={"image": False, "duplicates": 3})))
        r = run("report", str(out), "--revision", SHA, "--stage2", str(stage2))
        self.assertEqual(r.returncode, 0, r.stderr)             # a regression is published, never a failed job
        self.assertIn("::warning::hybrid link regression", r.stdout)
        self.assertEqual(hl.read_report(out)["status"], "refused")
        r = run("report", str(out), "--revision", SHA, "--stage2", str(self.root / "absent.json"), "--reason", "no base")
        self.assertEqual((r.returncode, hl.read_report(out)["status"], hl.read_report(out)["reason"]),
                         (0, "not measured", "no base"))
        self.assertEqual(run("report", str(out), "--revision", "main").returncode, 1)

    def test_a_record_not_in_the_published_form_is_not_read(self):
        hl = self.hl
        good = hl.report(self.link_stage2(), SHA)
        self.assertEqual(hl.check_record(good), good)
        for change in ({"status": "passed"}, {"sha": "main"}, {"base_sha256": "0" * 64}, {"unresolved": 1},
                       {"duplicates": -1}, {"image": "yes"}, {"extra": 1}, {"first_errors": ["x"] * 6},
                       {"functions": "8866"}, {"schema": "other"}):
            self.assertIsNone(hl.check_record(dict(good, **change)), change)
        # a "linked" record without whole-number plan and function counts is not in the published form
        for name in hl.LINKED_COUNTS:
            for value in (None, "781", 7.0, True, -1):
                self.assertIsNone(hl.check_record(dict(good, **{name: value})), (name, value))
        self.assertEqual(hl.LINKED_COUNTS, ("files_substituted", "candidate_files", "functions"))
        unmeasured = hl.report(None, SHA, "no base")        # only "linked" needs them
        self.assertEqual(hl.check_record(unmeasured), unmeasured)
        self.assertIsNone(hl.check_record({k: v for k, v in good.items() if k != "reason"}))
        self.assertIsNone(hl.check_record([good]))
        self.assertIsNone(hl.read_report(self.root / "none.json"))
        self.assertIsNone(hl.read_report(None))

    def test_a_linked_record_without_counts_never_reaches_the_summary(self):
        hl = self.hl
        # a clean link whose stage2.json states no plan: reported as not measured, never as "linked"
        for plan in (None, "text", {"candidate_files": "952"}, {"functions": None}, {"files": -1},
                     {"files": True}):
            got = hl.report(self.link_stage2(plan=plan), SHA)
            self.assertEqual(got["status"], "not measured", plan)
            self.assertIn("expected the link to state its substituted files", got["reason"])
            self.assertEqual(hl.check_record(got), got)
            self.assertIn("not measured", hl.line(got))
        # a forged or damaged "linked" record handed to result.py is shown as not measured; nothing raises
        linked = hl.report(self.link_stage2(), SHA)
        quiet = dict(meta(game_job="skipped", live=False))
        for change in ({"files_substituted": None}, {"candidate_files": None}, {"functions": None},
                       {"files_substituted": None, "candidate_files": None, "functions": None}):
            forged = dict(linked, **change)
            n = result.build(CINFO, None, dict(quiet, hybrid_link=forged))
            self.assertEqual(n["hybrid_link"]["status"], "not measured", change)
            self.assertIn("malformed", n["hybrid_link"]["reason"])
            self.assertIn("| Hybrid link (public inputs) | not measured this run:", result.summary(n))
            carried = result.build(CINFO, stage2(), dict(meta(), previous={"sha": SHA, "hybrid_link": forged}))
            self.assertEqual(carried["hybrid_link"]["status"], "not measured", change)
            result.summary(carried)
            path = self.root / "forged.json"
            path.write_text(json.dumps(forged))
            self.assertIsNone(hl.read_report(path))

    def test_a_failed_fetch_never_removes_a_folder_that_was_already_there(self):
        hl = self.hl
        data = self.archive()
        keep = self.root / "base/ref/keep"
        keep.parent.mkdir(parents=True)
        keep.write_text("mine")
        # the digest does not verify: refused, and the folder that was there before this call is untouched
        with self.assertRaisesRegex(hl.Refused, "found .* already there"):
            self.fetch(data, expected="0" * 64)
        self.assertEqual(keep.read_text(), "mine")
        # the right archive is refused too, before anything is downloaded
        open_, state = self.opener(data)
        with self.assertRaisesRegex(hl.Refused, "already there"):
            hl.fetch(self.root / "base", expected=hashlib.sha256(data).hexdigest(), opener=open_)
        self.assertEqual((state["calls"], keep.read_text()), (0, "mine"))
        self.assertEqual(sorted(p.name for p in (self.root / "base").iterdir()), ["ref"])
        # a folder that appears while the archive downloads is not this call's either
        late = self.root / "late/ref/keep"

        def appears(request, timeout=None):
            late.parent.mkdir(parents=True)
            late.write_text("theirs")
            return open_(request, timeout)
        for expected in ("0" * 64, hashlib.sha256(data).hexdigest()):
            if late.parent.exists():
                late.unlink()
                late.parent.rmdir()
            with self.assertRaises(hl.Refused):
                hl.fetch(self.root / "late", expected=expected, opener=appears)
            self.assertEqual(late.read_text(), "theirs")
        # a link named ref is left alone as well
        if hasattr(os, "symlink"):
            target = self.root / "elsewhere"
            target.mkdir()
            (target / "keep").write_text("mine")
            (self.root / "linked").mkdir()
            try:
                os.symlink(target, self.root / "linked/ref", target_is_directory=True)
            except OSError:
                target = None
            if target:
                with self.assertRaises(hl.Refused):
                    self.fetch(data, expected="0" * 64, name="linked")
                self.assertEqual((target / "keep").read_text(), "mine")
        # a folder this call made is still removed when the archive is refused
        tampered = dict(self.base_files(), **{"build/match/a.obj": b"object b"})
        with self.assertRaises(hl.Refused):
            self.fetch(self.archive(tampered), name="own")
        self.assertFalse((self.root / "own/ref").exists())
        # the command: exit 1 and the folder still there
        real = hl.fetch
        hl.fetch = lambda dest: real(dest, expected="0" * 64, opener=open_)
        try:
            import contextlib
            import io
            with contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual(hl.main(["fetch", str(self.root / "base")]), 1)
        finally:
            hl.fetch = real
        self.assertIn("::error::", said.getvalue())
        self.assertEqual(keep.read_text(), "mine")

    def test_a_reply_cut_short_is_unavailable_not_a_damaged_archive(self):
        import contextlib
        import http.client
        import io
        hl = self.hl
        data = self.archive()

        class CutShort:
            def __init__(self, error):
                self.error = error

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self, size):
                raise self.error

        errors = {"IncompleteRead": http.client.IncompleteRead(b"half", 100),
                  "BadStatusLine": http.client.BadStatusLine("garbage"),
                  "RemoteDisconnected": http.client.RemoteDisconnected("closed"),
                  "HTTPException": http.client.HTTPException("other")}
        for index, (name, error) in enumerate(errors.items()):
            self.assertFalse(isinstance(error, OSError) and name != "RemoteDisconnected", name)
            calls, waits = [], []

            def while_reading(request, timeout=None, error=error):
                calls.append(1)
                return CutShort(error)

            def while_opening(request, timeout=None, error=error):
                calls.append(1)
                raise error
            for open_ in (while_reading, while_opening):
                del calls[:], waits[:]
                with self.assertRaisesRegex(hl.Unavailable, name, msg=name):
                    hl.fetch(self.root / f"cut{index}", expected=hashlib.sha256(data).hexdigest(), opener=open_,
                             sleep=waits.append)
                self.assertEqual((len(calls), waits), (3, [5, 10]), name)
                self.assertEqual(list((self.root / f"cut{index}").iterdir()), [], name)   # no partial archive kept
        # one cut reply, then the whole archive: the fetch succeeds on the retry
        state = {"calls": 0}

        def once(request, timeout=None):
            state["calls"] += 1
            return CutShort(errors["IncompleteRead"]) if state["calls"] == 1 else io.BytesIO(data)
        got = hl.fetch(self.root / "retry", expected=hashlib.sha256(data).hexdigest(), opener=once, sleep=lambda s: None)
        self.assertEqual((got["files"], state["calls"]), (8, 2))
        # the command exits 3 (nothing measured tonight), never 1 (a different or damaged archive)
        real = hl.fetch
        hl.fetch = lambda dest: real(dest, opener=lambda request, timeout=None: CutShort(errors["IncompleteRead"]),
                                     sleep=lambda s: None)
        try:
            with contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual(hl.main(["fetch", str(self.root / "cli")]), 3)
        finally:
            hl.fetch = real
        self.assertIn("::warning::", said.getvalue())
        self.assertNotIn("::error::", said.getvalue())

    def test_result_publishes_the_record_without_changing_the_night(self):
        hl = self.hl
        linked = hl.report(self.link_stage2(), SHA)
        refused = hl.report(self.link_stage2(stopped="expected 0 unresolved; found 4",
                                             link={"image": False, "unresolved": 4}), SHA)
        quiet = dict(meta(game_job="skipped", live=False))
        base = result.build(CINFO, None, quiet)
        self.assertEqual(base["hybrid_link"]["status"], "not measured")
        self.assertIn("| Hybrid link (public inputs) | not measured this run: this run published no hybrid link "
                      "record |", result.summary(base))
        rows = ((linked, "| Hybrid link (public inputs) | image linked: 781 of 952 matching files substituted "
                         "(8866 functions), 0 unresolved, 0 duplicate names, 0 blocking size findings |"),
                (refused, "| Hybrid link (public inputs) | **refused**: expected 0 unresolved; found 4 "
                          "(image not written, 4 unresolved, 0 duplicate names, 0 blocking size findings) |"))
        for record, row in rows:
            n = result.build(CINFO, None, dict(quiet, hybrid_link=record))
            self.assertEqual(n["hybrid_link"], record)
            self.assertIn(row, result.summary(n))
            self.assertEqual((n["result"], n["headline"], result.alarms(n)),
                             (base["result"], base["headline"], result.alarms(base)))
        foreign = result.build(CINFO, None, dict(quiet, hybrid_link=hl.report(self.link_stage2(sha="b" * 40), "b" * 40)))
        self.assertEqual(foreign["hybrid_link"]["status"], "not measured")
        self.assertIn("another commit", foreign["hybrid_link"]["reason"])
        # the fold-in republishes the commit the compile run linked: its record is kept, for that commit only
        kept = result.build(CINFO, stage2(), dict(meta(), previous={"sha": SHA, "hybrid_link": linked}))
        self.assertEqual((kept["hybrid_link"], kept["result"]), (linked, "pass"))
        moved = result.build(CINFO, stage2(), dict(meta(), previous={"sha": "b" * 40,
                                                                    "hybrid_link": dict(linked, sha="b" * 40)}))
        self.assertEqual(moved["hybrid_link"]["status"], "not measured")
        forged = result.build(CINFO, stage2(), dict(meta(), previous={"sha": SHA,
                                                                     "hybrid_link": dict(linked, unresolved=3)}))
        self.assertEqual(forged["hybrid_link"]["status"], "not measured")
        job = {"name": "Hybrid link from public inputs (Mode A)", "status": "completed",
               "started_at": "2026-01-01T00:00:00Z", "completed_at": "2026-01-01T00:06:00Z"}
        self.assertEqual(result.machine_time([job])["runner_minutes"], {"hybrid_link": 6.0})

    def test_workflow_job_is_public_bounded_and_never_fails_the_night(self):
        import yaml
        wf = REPO / ".github/workflows/nightly.yml"
        if not wf.exists():
            self.skipTest("workflow not beside the package")
        text = wf.read_text()
        jobs = yaml.safe_load(text)["jobs"]
        self.assertEqual(list(jobs), ["compile", "publish", "hybrid-link", "fold-in"])
        job, raw = jobs["hybrid-link"], text.split("\n  hybrid-link:")[1].split("\n  fold-in:")[0]
        self.assertEqual((job["runs-on"], job["needs"], job["timeout-minutes"]), ("ubuntu-24.04", ["compile"], 30))
        self.assertEqual(job["permissions"], {"contents": "read", "actions": "read"})
        self.assertEqual(job["if"], jobs["publish"]["if"])      # runs whenever the compile result is published
        self.assertIn("always()", job["if"])
        self.assertTrue(job["name"].startswith("Hybrid link"))
        for word in ("secrets.", "github.token", "vars.", "exit.exe", "game.dat", "--game-dir", "local.py play",
                     "persist-credentials: true", "bfme2-nightly", "boat"):
            self.assertNotIn(word, raw, word)
        self.assertNotRegex(raw, r"(?m)^\s+\w*(TOKEN|SECRET|KEY)\w*:")      # no step is handed a credential
        self.assertNotIn("env", job)
        self.assertTrue(all("env" not in step for step in job["steps"]))
        run = "\n".join(step.get("run", "") for step in job["steps"])
        for item in ('test -z "${GITHUB_TOKEN:-}" && test -z "${GH_TOKEN:-}"', "sha256sum -c --quiet files.sha256",
                     'ci/nightly/hybrid_link.py fetch "$out/base"', "tools/local_check/setup_toolchain.py",
                     'ci/nightly/local.py link "$RUNNER_TEMP/objects" "$out/base/ref" "$out/link" '
                     '--wine-prefix "$WINEPREFIX"',
                     "timeout --signal=TERM --kill-after=30 1200", "git diff --quiet -- baseline",
                     'record --stage2 "$out/link/stage2.json"', 'if [ "$shards" -ne "$SHARDS" ]'):
            self.assertIn(item, run)
        self.assertNotIn("--no-verify-ref", run)
        self.assertNotIn("--allow-legacy-pkl", run)
        link = next(step for step in job["steps"] if step["name"] == "Link the hybrid image and write its record")
        # only a base that is not the pinned archive, or a changed baseline, fails this job; nothing else does
        self.assertEqual(re.findall(r"exit (\d)", link["run"]), ["1", "0", "0", "0", "0", "0", "1", "1"])
        upload = job["steps"][-1]
        self.assertEqual((upload["if"], upload["with"]["name"]),
                         ("always()", "nightly-hybrid-link-0-a${{ github.run_attempt }}"))
        self.assertTrue(upload["with"]["path"].endswith("/hybrid-link/record/hybrid-link.json"))
        self.assertEqual(job["steps"][-2]["if"], "always() && steps.verify.outcome == 'success'")
        publish = jobs["publish"]
        self.assertEqual(publish["needs"], ["compile", "hybrid-link"])
        self.assertIn("always()", publish["if"])
        self.assertEqual(text.count('--hybrid-link "$RUNNER_TEMP/hybrid-link.json"'), 1)
        self.assertEqual(text.count("pattern: nightly-hybrid-link-0-a*"), 1)


STUBS = {
    "python3": """#!/bin/bash
echo "python3 $*" >> "$STUB_LOG"
case "$*" in
  *"hybrid_link.py report"*) : > "$4"; exit 0 ;;
  *"hybrid_link.py fetch"*) exit "${FETCH_RC:-0}" ;;
  *"setup_toolchain.py"*) exit "${TOOLCHAIN_RC:-0}" ;;
  *"local.py link"*)
    echo "link output"
    if [ -n "${WRITE_STAGE2:-}" ]; then mkdir -p "$6"; echo '{}' > "$6/stage2.json"; fi
    exit "${LINK_RC:-0}" ;;
esac
exit 97
""",
    "timeout": '#!/bin/bash\necho "timeout $1 $2 $3" >> "$STUB_LOG"\nshift 3\nexec "$@"\n',
    "sudo": '#!/bin/bash\necho "sudo $*" >> "$STUB_LOG"\nexit "${SUDO_RC:-0}"\n',
    "wineboot": """#!/bin/bash
echo "wineboot $* arch=${WINEARCH:-} overrides=${WINEDLLOVERRIDES:-} prefix=${WINEPREFIX:-}" >> "$STUB_LOG"
if [ "${WINEBOOT_RC:-0}" -eq 0 ]; then mkdir -p "$WINEPREFIX"; : > "$WINEPREFIX/system.reg"; fi
exit "${WINEBOOT_RC:-0}"
""",
    "wineserver": '#!/bin/bash\necho "wineserver $*" >> "$STUB_LOG"\nexit 0\n',
    "git": '#!/bin/bash\necho "git $*" >> "$STUB_LOG"\nexit "${GIT_RC:-0}"\n',
}


@unittest.skipIf(os.name == "nt" or not os.path.exists("/bin/bash"), "needs bash, as the runner has")
class HybridLinkStep(unittest.TestCase):
    """The workflow step itself, run the way GitHub runs it (`bash --noprofile --norc -eo pipefail`), with every
    program it calls replaced by a stub that exits as the test says."""

    def setUp(self):
        import yaml
        wf = REPO / ".github/workflows/nightly.yml"
        if not wf.exists():
            self.skipTest("workflow not beside the package")
        job = yaml.safe_load(wf.read_text())["jobs"]["hybrid-link"]
        self.script = next(s for s in job["steps"] if s["name"] == "Link the hybrid image and write its record")["run"]
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        for name, text in STUBS.items():
            (self.bin / name).write_text(text)
            os.chmod(self.bin / name, 0o755)
        self.runs = 0

    def tearDown(self):
        self.tmp.cleanup()

    def run_step(self, script=None, shards=2, **env):
        """Returns (exit code, the stubs' call log as lines, output, RUNNER_TEMP)."""
        self.runs += 1
        temp = self.root / f"run{self.runs}"
        for index in range(shards):
            (temp / f"objects/nightly-shard-{index}").mkdir(parents=True)
            (temp / f"objects/nightly-shard-{index}/shard.json").write_text("{}")
        temp.mkdir(exist_ok=True)
        path = temp / "step.sh"
        path.write_text(self.script if script is None else script)
        log = temp / "calls.log"
        log.write_text("")
        full = {"PATH": f"{self.bin}:/usr/bin:/bin", "RUNNER_TEMP": str(temp), "SHARDS": "2", "GITHUB_SHA": SHA,
                "STUB_LOG": str(log), "HOME": str(temp), **env}
        done = subprocess.run(["/bin/bash", "--noprofile", "--norc", "-eo", "pipefail", str(path)],
                              capture_output=True, text=True, env=full, cwd=temp, timeout=60)
        return done.returncode, log.read_text().splitlines(), done.stdout + done.stderr, temp

    def records(self, calls):
        return [c.split("--revision " + SHA, 1)[1].strip() for c in calls if "hybrid_link.py report" in c]

    def test_a_refused_link_is_recorded_from_its_result_not_lost(self):
        # local.py link exits 1 on a real link refusal and has written stage2.json: the record must come from it
        code, calls, said, temp = self.run_step(LINK_RC="1", WRITE_STAGE2="1")
        self.assertEqual(code, 0, said)
        self.assertEqual(self.records(calls), [f"--stage2 {temp}/hybrid-link/link/stage2.json"])
        self.assertTrue((temp / "hybrid-link/record/hybrid-link.json").is_file())
        self.assertIn("link output", said)
        self.assertIn("git diff --quiet -- baseline", calls)
        # the same step with the earlier `command; rc=$?` form stops at the failing link under bash -e and writes
        # no record: this is what the `rc=0; command || rc=$?` form exists to prevent
        old = self.script.replace("rc=0; ", "").replace(" || rc=$?", "; rc=$?")
        self.assertEqual(old.count("; rc=$?"), 2)
        code, calls, _, temp = self.run_step(old, LINK_RC="1", WRITE_STAGE2="1")
        self.assertEqual((code, self.records(calls)), (1, []))
        self.assertFalse((temp / "hybrid-link/record/hybrid-link.json").exists())

    def test_each_link_outcome_writes_the_matching_record(self):
        code, calls, said, temp = self.run_step(WRITE_STAGE2="1")
        self.assertEqual((code, self.records(calls)), (0, [f"--stage2 {temp}/hybrid-link/link/stage2.json"]), said)
        for rc in ("1", "124", "137"):          # no result written: refused before a verdict, timed out, killed
            code, calls, said, _ = self.run_step(LINK_RC=rc)
            self.assertEqual((code, self.records(calls)),
                             (0, [f"--reason expected the link to write its result; found none (exit {rc})"]), said)
        code, calls, said, _ = self.run_step(WRITE_STAGE2="1", GIT_RC="1")
        self.assertEqual((code, self.records(calls)), (1, []), said)
        self.assertIn("expected baseline/ unchanged", said)

    def test_each_fetch_outcome_is_told_apart(self):
        code, calls, said, _ = self.run_step(FETCH_RC="3")
        self.assertEqual((code, self.records(calls)),
                         (0, ["--reason expected the public link base to download; found the download failing"]), said)
        self.assertFalse(any("local.py link" in c for c in calls))
        code, calls, said, _ = self.run_step(FETCH_RC="1")
        self.assertEqual((code, self.records(calls)),
                         (1, ["--reason expected the pinned public link base; found a different or damaged archive, "
                              "refused"]), said)
        self.assertFalse(any("local.py link" in c for c in calls))
        old = self.script.replace("rc=0; ", "").replace(" || rc=$?", "; rc=$?")
        for rc in ("3", "1"):                   # the earlier form: no record at all for either exit
            code, calls, _, _ = self.run_step(old, FETCH_RC=rc)
            self.assertEqual((code, self.records(calls)), (int(rc), []))

    def test_a_token_in_the_environment_stops_the_step_before_anything_runs(self):
        for env in ({"GITHUB_TOKEN": "x"}, {"GH_TOKEN": "x"}, {"GITHUB_TOKEN": "x", "GH_TOKEN": "y"}):
            code, calls, said, temp = self.run_step(WRITE_STAGE2="1", **env)
            self.assertEqual((code, calls), (1, []), env)
            self.assertIn("::error::expected no token in the hybrid link step", said)
            self.assertFalse((temp / "hybrid-link").exists())
        # a bare `test -z A && test -z B` does not stop a `bash -e` script when the first test fails
        bare = 'test -z "${GITHUB_TOKEN:-}" && test -z "${GH_TOKEN:-}"\necho reached\n'
        code, _, said, _ = self.run_step("set -euo pipefail\n" + bare, GITHUB_TOKEN="x")
        self.assertEqual((code, said.strip()), (0, "reached"))
        guard = next(line.strip() for line in self.script.splitlines() if "GITHUB_TOKEN" in line)
        self.assertTrue(guard.startswith('{ test -z "${GITHUB_TOKEN:-}" && test -z "${GH_TOKEN:-}"; } || {'), guard)
        self.assertTrue(guard.endswith("exit 1; }"), guard)
        self.assertLess(self.script.index("set -euo pipefail"), self.script.index("GITHUB_TOKEN"))
        self.assertLess(self.script.index("GITHUB_TOKEN"), self.script.index("mkdir"))

    def test_wine_is_prepared_as_a_new_32_bit_prefix_before_the_link(self):
        code, calls, said, temp = self.run_step(WRITE_STAGE2="1")
        self.assertEqual(code, 0, said)
        prefix = f"{temp}/wine"
        boot = next(i for i, c in enumerate(calls) if c.startswith("wineboot"))
        self.assertEqual(calls[boot], f"wineboot -i arch=win32 overrides=mscoree,mshtml= prefix={prefix}")
        self.assertEqual(calls[boot + 1], "wineserver -w")
        link = next(i for i, c in enumerate(calls) if "local.py link" in c)
        self.assertEqual(calls[link], f"python3 -B ci/nightly/local.py link {temp}/objects {temp}/hybrid-link/base/ref "
                                      f"{temp}/hybrid-link/link --wine-prefix {prefix}")
        self.assertEqual(calls[link - 1], "timeout --signal=TERM --kill-after=30 1200")
        install = max(i for i, c in enumerate(calls) if c.startswith("sudo"))
        self.assertLess(install, boot)
        self.assertLess(boot, link)
        import local
        self.assertIn("--wine-prefix", (NIGHTLY / "local.py").read_text())
        self.assertTrue(callable(local.cmd_link))
        for env, reason in (({"WINEBOOT_RC": "1"}, "expected a new Wine prefix for link.exe; found wineboot failing"),
                            ({"SUDO_RC": "1"}, "expected Wine to install for link.exe; found the package install "
                                               "failing"),
                            ({"TOOLCHAIN_RC": "1"}, "expected the verified VC++ 7.1 toolchain to download; found "
                                                    "the download failing")):
            code, calls, said, _ = self.run_step(WRITE_STAGE2="1", **env)
            self.assertEqual((code, self.records(calls)), (0, ["--reason " + reason]), said)
            self.assertFalse(any("local.py link" in c for c in calls))

    def test_missing_compile_shards_are_not_measured(self):
        code, calls, said, _ = self.run_step(shards=1)
        self.assertEqual((code, self.records(calls)), (0, ["--reason expected 2 compile shards to link; found 1"]), said)
        code, calls, said, _ = self.run_step(shards=0)        # no objects folder at all
        self.assertEqual((code, self.records(calls)), (0, ["--reason expected 2 compile shards to link; found 0"]), said)
        self.assertFalse(any(c.startswith("sudo") for c in calls))

    def test_no_command_result_is_read_after_the_command(self):
        self.assertNotRegex(self.script, r";\s*rc=\$\?")
        self.assertEqual(self.script.count("rc=0; "), 2)
        self.assertEqual(self.script.count(" || rc=$?"), 2)
        self.assertRegex(self.script, r'rc=0; python3 -B ci/nightly/hybrid_link\.py fetch "\$out/base" \|\| rc=\$\?')
        self.assertRegex(self.script, r"rc=0; timeout .* ci/nightly/local\.py link .* \|\| rc=\$\?")


class Scrub(unittest.TestCase):
    def test_paths_and_flagged_text(self):
        import scrub
        out = scrub.scrub({"stopped": "expected X; found OSError: /opt/bfme2-nightly/ref/index.pkl missing",
                           "files": ["src/Code/GameEngine/A.cpp"], "n": 3,
                           "detail": "see " + "~/" + "pi" + "lot/link/x and ask " + "n" + "b1"})
        self.assertEqual(out["n"], 3)
        self.assertEqual(out["files"], ["src/Code/GameEngine/A.cpp"])
        self.assertIn("index.pkl missing", out["stopped"])
        self.assertNotIn("/opt/", out["stopped"])
        self.assertNotIn("pi" + "lot", out["detail"])
        self.assertIn("[removed]", out["detail"])


class FoldIn(unittest.TestCase):
    def setUp(self):
        import fold_in
        from datetime import timezone as tz
        self.f = fold_in
        self.now = datetime(2026, 1, 2, 7, 17).replace(tzinfo=tz.utc)
        self.meta = {"sha": SHA, "public_run_id": 44, "public_run_attempt": 1, "game_job": "success",
                     "workflow": ".github/workflows/nightly.yml",
                     "finished_at": datetime(2026, 1, 2, 6, 30).strftime(result.STAMP)}
        self.values = {"sha": SHA, "run_id": 44, "attempt": 1, "game_job": "success"}
        self.run = {"path": ".github/workflows/nightly.yml", "head_sha": SHA, "head_branch": "main",
                    "run_attempt": 1, "conclusion": "success"}
        self.jobs = [{"name": f"Compile shard {i}", "conclusion": "success"} for i in range(3)]

    def test_fresh(self):
        ok, why, out = self.f.decide(self.meta, {"sha": SHA}, self.now)
        self.assertTrue(ok, why)
        self.assertEqual(out, self.values)

    def test_refused_results(self):
        old = dict(self.meta, finished_at=datetime(2026, 1, 1, 6, 30).strftime(result.STAMP))
        for meta, stage2 in ((old, None), (self.meta, {"sha": "b" * 40}), (self.meta, {"tests": {}}),
                             (dict(self.meta, sha="zz"), None), (dict(self.meta, workflow=".github/workflows/x.yml"), None),
                             ({k: v for k, v in self.meta.items() if k != "public_run_id"}, None)):
            self.assertFalse(self.f.decide(meta, stage2, self.now)[0], (meta, stage2))

    def test_unknown_job_outcome_counts_as_failure(self):
        self.assertEqual(self.f.decide(dict(self.meta, game_job="weird"), None, self.now)[2]["game_job"], "failure")

    def test_bind(self):
        self.assertTrue(self.f.bind(self.values, self.run, self.jobs, 3)[0])
        for run in (dict(self.run, path=".github/workflows/other.yml"), dict(self.run, head_sha="b" * 40),
                    dict(self.run, run_attempt=2), dict(self.run, conclusion="failure"), dict(self.run, head_branch="x")):
            self.assertFalse(self.f.bind(self.values, run, self.jobs, 3)[0], run)
        self.assertFalse(self.f.bind(self.values, self.run, self.jobs[:2], 3)[0])
        self.assertFalse(self.f.bind(self.values, self.run, [dict(self.jobs[0], conclusion="failure")] + self.jobs[1:], 3)[0])

    def test_both_files_read_at_one_commit_while_the_branch_moves(self):
        commits = iter(["c" * 40, "d" * 40])
        seen = []

        def fake_get(api, path, token, raw=False):
            seen.append(path)
            if path.endswith("git/ref/heads/results"):
                return {"object": {"sha": next(commits)}}
            if "contents/meta.json" in path:
                return dict(self.meta, finished_at=datetime.now(timezone.utc).strftime(result.STAMP))
            if "contents/stage2.json" in path:
                return {"sha": SHA, "tests": {}}
            if path.endswith("/jobs?per_page=100"):
                return {"jobs": [{"name": f"Compile shard {i}", "conclusion": "success"} for i in range(16)]}
            return self.run
        saved = self.f.get
        self.f.get = fake_get
        env = {"GAME_REPO": "o/game", "GAME_TOKEN": "t", "GH_TOKEN": "u", "GITHUB_REPOSITORY": "o/pub", "SHARDS": "16"}
        old = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        try:
            with tempfile.TemporaryDirectory() as d:
                out = self.f.main(d)
        finally:
            self.f.get = saved
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.assertIn("fresh=true", out)
        contents = [p for p in seen if "/contents/" in p]
        self.assertEqual(contents, [f"repos/o/game/contents/meta.json?ref={'c' * 40}",
                                    f"repos/o/game/contents/stage2.json?ref={'c' * 40}"])
        self.assertEqual(sum(p.endswith("git/ref/heads/results") for p in seen), 1)

    def test_without_tokens_nothing_is_folded(self):
        env = {k: v for k, v in os.environ.items() if k not in ("GAME_REPO", "GAME_TOKEN", "GH_TOKEN", "GITHUB_OUTPUT")}
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([sys.executable, "-B", str(NIGHTLY / "fold_in.py"), d], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertIn("fresh=false", r.stdout)

    def test_game_failure_without_stage2_fails_the_night(self):
        n = result.build(CINFO, None, meta(game_job="failure"))
        self.assertEqual(n["result"], "fail")
        self.assertTrue(result.alarms(n)["nightly-build"]["failed"])


class Linking(unittest.TestCase):
    def fake(self, table):
        import link_census
        saved = link_census.coffsym.obj_symbols
        link_census.coffsym.obj_symbols = lambda p: table[Path(p).name]
        self.addCleanup(setattr, link_census.coffsym, "obj_symbols", saved)
        return link_census

    def test_census_counts(self):
        def obj(defs, undefs, weak=None):
            return {"defs": {n: [False, "code", 1, ".text", 1] for n in defs}, "undefs": undefs,
                    "weak": weak or {}, "secs": {}}
        table = {"a.obj": obj(["?f@@YAXXZ", "_shared"], ["?g@@YAXXZ", "_memcpy", "?gone@@YAXXZ", "___ImageBase"]),
                 "b.obj": obj(["?g@@YAXXZ"], ["?f@@YAXXZ", "?gone@@YAXXZ", "__imp__CreateFileA@28"])}
        lc = self.fake(table)
        r = lc.census(["b.obj", "a.obj"], ["_memcpy", "__imp__CreateFileA@28"])
        self.assertEqual((r["needed"], r["missing"], r["provided"], r["pair"]), (5, 1, 4, [4, 5]))
        self.assertEqual(r["missing_by_kind"], {"c++": 1})

    def test_census_is_order_independent(self):
        def obj(defs, undefs):
            return {"defs": {n: [False, "code", 1, ".text", 1] for n in defs}, "undefs": undefs, "weak": {}, "secs": {}}
        table = {"a.obj": obj(["_x"], ["_y"]), "b.obj": obj(["_y"], ["_z"])}
        lc = self.fake(table)
        self.assertEqual(lc.census(["a.obj", "b.obj"], []), lc.census(["b.obj", "a.obj"], []))

    def test_result_field_and_summary(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "link.json")
            p.write_text(json.dumps({"objects": 3253, "needed": 8267, "missing": 3130, "provided": 5137,
                                     "duplicates": 7, "missing_by_kind": {"c++": 3094, "c": 34, "import": 2}}))
            link = result.read_link(str(p))
        full = dict(CINFO, files=3253, compiled=3253)
        n = result.build(full, None, dict(meta(game_job="skipped", live=False), link=link))
        self.assertEqual(n["provided_required_symbols"], [5137, 8267])
        self.assertIn("| Linking | 5,137 of 8,267 names", result.summary(n))
        short = dict(full, files=3254)
        n = result.build(short, None, dict(meta(game_job="skipped", live=False), link=link))
        self.assertIsNone(n["provided_required_symbols"])
        self.assertIn("expected one object for each of 3254 source files; found 3253", result.summary(n))
        extra = dict(full, files=3252, compiled=3252)
        self.assertIsNone(result.build(extra, None, dict(meta(game_job="skipped", live=False), link=link))
                          ["provided_required_symbols"])

    def test_bad_or_missing_census_means_not_measured(self):
        self.assertIsNone(result.read_link(None))
        self.assertIsNone(result.read_link("/nonexistent/link.json"))
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "link.json")
            for bad in ({"needed": 10, "missing": 3, "provided": 8, "objects": 1, "duplicates": 0},
                        {"needed": 0, "missing": 0, "provided": 0, "objects": 1, "duplicates": 0}, [1, 2]):
                p.write_text(json.dumps(bad))
                self.assertIsNone(result.read_link(str(p)), bad)
        n = result.build(CINFO, None, meta(game_job="skipped", live=False))
        self.assertIsNone(n["provided_required_symbols"])
        self.assertIn("| Linking | not measured this run |", result.summary(n))

    def test_names_file_is_sorted_and_unique(self):
        names = [l for l in (NIGHTLY / "link-names/library-names.txt").read_text().splitlines()
                 if l and not l.startswith("#")]
        self.assertGreater(len(names), 1000)
        self.assertEqual(names, sorted(set(names)))

    def test_workflow_schedules_and_linking_steps(self):
        wf = REPO / ".github/workflows/nightly.yml"
        if not wf.exists():
            self.skipTest("workflow not beside the package")
        text = wf.read_text()
        crons = re.findall(r"cron: '([^']+)'", text)
        self.assertEqual(len(crons), 2)
        compile_cron, fold_cron = crons
        jobs_text = text.split("\njobs:", 1)[1]
        self.assertEqual(jobs_text.count(f"github.event.schedule != '{fold_cron}'"), 3)
        self.assertEqual(jobs_text.count(f"github.event.schedule == '{fold_cron}'"), 1)
        self.assertIn("nightly-fold-in", text.split("\njobs:", 1)[0])
        self.assertNotIn(f"'{compile_cron}' ||", text)
        self.assertEqual(text.count("ci/nightly/link_census.py"), 1)
        self.assertEqual(text.count('--link "$RUNNER_TEMP/link.json"'), 1)
        self.assertEqual(text.count('--previous "$RUNNER_TEMP/previous.json"'), 2)
        self.assertIn("--map config/map.json", text)
        self.assertIn("link-missing.tsv", text)
        self.assertNotIn("BFME_NIGHTLY_WORKERS", text)


def coff(strong=(), undefs=(), comdat=None, common=None, absolute=(), weak=None, alt=(), include=()):
    """A symbol table in the vendored reader's form. comdat: {name: (selection, size, what)}; common: {name: size}."""
    s = {"defs": {n: [False, "code", 1, ".text", 1] for n in strong}, "undefs": sorted(undefs),
         "weak": dict(weak or {}), "secs": {}, "alt": list(alt), "include": list(include)}
    for i, (n, (sel, size, what)) in enumerate(sorted((comdat or {}).items()), 2):
        s["defs"][n] = [True, what, size, ".text$" + n, i]
        s["secs"][i] = [True, sel, 0, n]
    for n, size in (common or {}).items():
        s["defs"][n] = [True, "common", size, "", 0]
    for n in absolute:
        s["defs"][n] = [False, "abs", 0, "", 0]
    return s


class LinkResolution(unittest.TestCase):
    """Name coverage (the card's pair) stays as it was; resolution says how each needed name actually resolves."""

    def run_census(self, table, libs=()):
        import link_census
        saved = link_census.coffsym.obj_symbols
        link_census.coffsym.obj_symbols = lambda p: table[Path(p).name]
        self.addCleanup(setattr, link_census.coffsym, "obj_symbols", saved)
        return link_census.census(list(table), list(libs))

    def test_defined_twice_counts_as_provided_but_not_resolved(self):
        r = self.run_census({"a.obj": coff(strong=["?x@@3HA"]), "b.obj": coff(strong=["?x@@3HA"]),
                             "c.obj": coff(undefs=["?x@@3HA", "_memcpy"])}, ["_memcpy"])
        self.assertEqual(r["pair"], [2, 2])
        self.assertEqual(r["duplicates"], 1)
        res = r["resolution"]
        self.assertEqual(res["pair"], [1, 2])
        self.assertEqual((res["by_status"]["multiply_defined"], res["by_status"]["library"]), (1, 1))
        self.assertEqual(sum(res["by_status"].values()), r["needed"])
        self.assertEqual(res["multiply_defined_names"], ["?x@@3HA"])
        rec = r["_records"]["?x@@3HA"]
        self.assertEqual((rec["reason"], rec["chosen"], rec["held"]), ("strong", None, "a.obj"))
        self.assertEqual([p["obj"] for p in rec["providers"]], ["a.obj", "b.obj"])
        self.assertEqual(res["selection_not_asserted"], 1)

    def test_each_status(self):
        table = {
            "d1.obj": coff(strong=["_s", "_sc"], comdat={"_c": (2, 8, "code"), "_cz": (2, 8, "code"),
                                                        "_cs": (2, 8, "code"), "_ck": (2, 8, "code"),
                                                        "_nd": (1, 4, "code")},
                           common={"_sm": 4, "_m": 4}),
            "d2.obj": coff(comdat={"_c": (2, 8, "code"), "_cz": (2, 12, "code"), "_cs": (3, 8, "code"),
                                   "_ck": (2, 8, "data"), "_sc": (2, 8, "code")},
                           common={"_m": 8}),
            "d3.obj": coff(common={"_sm": 4}, strong=["_t"]),
            "user.obj": coff(undefs=["_s", "_sc", "_c", "_cz", "_cs", "_ck", "_nd", "_sm", "_m", "_lib", "_al",
                                     "_gone"],
                             alt=[("_al", "_t")], weak={"_wk": "_t", "_wn": ""}),
        }
        table["d3.obj"]["defs"]["_sm"] = [False, "data", 4, ".data", 1]
        r = self.run_census(table, ["_lib"])
        got = {n: (rec["status"], rec["reason"]) for n, rec in r["_records"].items()}
        self.assertEqual(got, {
            "_s": ("strong", None), "_sc": ("multiply_defined", "strong+comdat"), "_c": ("comdat", None),
            "_cz": ("ambiguous", "comdat-size"), "_cs": ("ambiguous", "comdat-selection"),
            "_ck": ("ambiguous", "comdat-kind"), "_nd": ("strong", None), "_sm": ("ambiguous", "strong+common"),
            "_m": ("common", None), "_lib": ("library", None), "_al": ("alias", None), "_gone": ("missing", None),
            "_wk": ("weak_default", None), "_wn": ("weak_default", "no-default")})
        recs = r["_records"]
        self.assertEqual((recs["_al"]["via"], recs["_al"]["chosen"], recs["_al"]["providers"]), (["_t"], None, []))
        self.assertEqual(recs["_wk"]["via"], ["_t"])
        self.assertEqual((recs["_c"]["chosen"], recs["_c"]["held"]), (None, "d1.obj"))
        self.assertEqual((recs["_s"]["chosen"], recs["_s"]["held"]), ("d1.obj", None))
        self.assertEqual(r["missing"], 1)
        self.assertEqual(r["pair"], [13, 14])
        self.assertEqual(r["resolution"]["pair"], [5, 14])
        self.assertEqual(r["resolution"]["ambiguous_names"],
                         {"_ck": "comdat-kind", "_cs": "comdat-selection", "_cz": "comdat-size", "_sm": "strong+common"})

    def test_missing_referrers_are_distinct(self):
        import link_census
        r = self.run_census({"a.obj": coff(undefs=["_gone"], include=["_gone"]),
                             "b.obj": coff(undefs=["_gone"])})
        self.assertEqual(r["_referrers"], {"_gone": ["a.obj", "b.obj"]})
        table = link_census.missing_table(r["_referrers"], {}, SHA, "2026-01-01", 2)
        self.assertEqual(table.splitlines()[2], "_gone\t2\ta.obj")

    def test_order_independent_with_records(self):
        table = {"a.obj": coff(strong=["_x"], undefs=["_y"]), "b.obj": coff(strong=["_x", "_y"], undefs=["_z"])}
        import link_census
        saved = link_census.coffsym.obj_symbols
        link_census.coffsym.obj_symbols = lambda p: table[Path(p).name]
        self.addCleanup(setattr, link_census.coffsym, "obj_symbols", saved)
        self.assertEqual(link_census.census(["a.obj", "b.obj"], []), link_census.census(["b.obj", "a.obj"], []))


class LinkSidecar(unittest.TestCase):
    def build(self, table, libs=(), revision=SHA):
        import link_census
        saved = link_census.coffsym.obj_symbols
        link_census.coffsym.obj_symbols = lambda p: table[Path(p).name]
        try:
            r = link_census.census(list(table), list(libs))
        finally:
            link_census.coffsym.obj_symbols = saved
        ids = [(o, "src/" + o[:-4], hashlib.sha256(o.encode()).hexdigest()) for o in sorted(table)]
        return link_census.sidecar_lines(r["_records"], ids, revision, "e" * 64)

    def write(self, d, lines, name="s.jsonl"):
        import link_census
        p = Path(d, name)
        link_census.write_sidecar(p, lines)
        return p

    def table(self, user_undefs=("_s", "_gone", "_dup"), extra=None):
        t = {"a.obj": coff(strong=["_s", "_dup"]), "b.obj": coff(strong=["_q"]),
             "u.obj": coff(undefs=list(user_undefs) + ["_lib"]), "v.obj": coff(undefs=["_gone"])}
        t.update(extra or {})
        return t

    def test_round_trip_plain_and_gzip_is_deterministic(self):
        import link_census
        lines = self.build(self.table(), ["_lib"])
        with tempfile.TemporaryDirectory() as d:
            for name in ("s.jsonl", "s.jsonl.gz"):
                p1, p2 = self.write(d, lines, "1" + name), self.write(d, lines, "2" + name)
                self.assertEqual(p1.read_bytes(), p2.read_bytes())
                sc = link_census.read_sidecar(p1)
                self.assertEqual(sc["header"]["revision"], SHA)
                self.assertEqual(sc["symbols"]["_lib"]["callers"], None)
                self.assertEqual(sc["symbols"]["_gone"]["ncallers"], 2)
                self.assertEqual(sorted(sc["symbols"]), ["_dup", "_gone", "_lib", "_s"])
            self.assertEqual(sorted(os.listdir(d)), ["1s.jsonl", "1s.jsonl.gz", "2s.jsonl", "2s.jsonl.gz"])

    def refused(self, lines, fix_digest=True):
        import link_census
        if fix_digest:
            head = json.loads(lines[0])
            head["records_sha256"] = hashlib.sha256(("\n".join(lines[1:]) + "\n").encode()).hexdigest()
            lines = [link_census.dumps(head)] + lines[1:]
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError) as e:
                link_census.read_sidecar(self.write(d, lines))
        return str(e.exception)

    def edit(self, lines, name, **change):
        import link_census
        out = []
        for line in lines:
            rec = json.loads(line)
            out.append(link_census.dumps(dict(rec, **change)) if rec.get("s") == name else line)
        return out

    def test_tampered_or_inconsistent_sidecars_are_refused(self):
        import link_census
        t = self.table(extra={"w.obj": coff(undefs=["_al"], alt=[("_al", "_q")])})
        lines = self.build(t, ["_lib"])
        self.assertIn("records_sha256", self.refused(self.edit(lines, "_s", ncallers=9), fix_digest=False))
        self.assertIn("chosen provider", self.refused(self.edit(lines, "_al", chosen=1)))
        self.assertIn("providers", self.refused(self.edit(lines, "_al", providers=[[1, "strong", "code", 1, None]])))
        self.assertIn("alternate name", self.refused(self.edit(lines, "_s", via=["_q"])))
        self.assertIn("by_status", self.refused(self.edit(lines, "_gone", status="weak_default", reason="no-default")))
        self.assertIn("callers", self.refused(self.edit(lines, "_gone", callers=[3, 3], ncallers=2)))
        self.assertIn("callers", self.refused(self.edit(lines, "_s", callers=[99], ncallers=1)))
        self.assertIn("once, sorted", self.refused(lines[:-1] + [lines[-2]]))
        head = json.loads(lines[0])
        self.assertIn("revision", self.refused([link_census.dumps(dict(head, revision="HEAD"))] + lines[1:]))
        self.assertIn("schema", self.refused([link_census.dumps(dict(head, schema="x/2"))] + lines[1:]))
        obj = json.loads(lines[1])
        self.assertIn("object_set_sha256",
                      self.refused([lines[0], link_census.dumps(dict(obj, sha256="0" * 64))] + lines[2:]))
        with tempfile.TemporaryDirectory() as d:
            p = self.write(d, lines)
            p.write_bytes(p.read_bytes()[:-1])
            with self.assertRaises(ValueError):
                link_census.read_sidecar(p)

    def test_multiply_defined_record_cannot_claim_a_choice(self):
        t = self.table(extra={"c.obj": coff(strong=["_dup"])})
        lines = self.build(t, ["_lib"])
        self.assertIn("chosen provider", self.refused(self.edit(lines, "_dup", chosen=0)))
        self.assertIn("held provider", self.refused(self.edit(lines, "_dup", held=None)))

    def test_sidecar_needs_a_pinned_revision(self):
        import link_census
        with self.assertRaises(ValueError):
            self.build(self.table(), ["_lib"], revision="main")
        with self.assertRaises(ValueError):
            link_census.sidecar_lines({"_x": {"status": "missing", "reason": None, "callers": ["z.obj"],
                                              "providers": [], "chosen": None, "held": None, "library": False,
                                              "via": []}},
                                      [("a.obj", "src/a", "f" * 64)], SHA, "e" * 64)

    def test_delta_ranks_missing_and_reports_moves_and_conflicts(self):
        import link_census
        old = self.build(self.table(user_undefs=("_s", "_gone", "_dup", "_q", "_one")), ["_lib"])
        new_t = self.table(user_undefs=("_s", "_gone", "_dup", "_q", "_new"),
                           extra={"a.obj": coff(strong=["_dup"]), "b.obj": coff(strong=["_q", "_s"]),
                                  "c.obj": coff(strong=["_dup", "_one"]), "x.obj": coff(undefs=["_new"]),
                                  "y.obj": coff(undefs=["_new"])})
        new = self.build(new_t, ["_lib"], revision="b" * 40)
        with tempfile.TemporaryDirectory() as d:
            d_ = link_census.delta(link_census.read_sidecar(self.write(d, old, "o.jsonl")),
                                   link_census.read_sidecar(self.write(d, new, "n.jsonl")))
        self.assertEqual((d_["old"]["revision"], d_["new"]["revision"]), (SHA, "b" * 40))
        self.assertEqual([(m["name"], m["rank"], m["old_rank"]) for m in d_["missing"]],
                         [("_new", 1, None), ("_gone", 2, 1)])
        self.assertEqual([m["name"] for m in d_["newly_missing"]], ["_new"])
        self.assertEqual(d_["resolved_since"], [])
        self.assertEqual([(m["name"], m["old_rank"], m["status"]) for m in d_["no_longer_needed"]],
                         [("_one", 2, None)])
        self.assertEqual([(m["name"], m["old"], m["new"]) for m in d_["provider_changed"]], [("_s", "src/a", "src/b")])
        self.assertEqual([(c["name"], c["status"], c["old_status"], c["providers"]) for c in d_["new_conflicts"]],
                         [("_dup", "multiply_defined", "strong", ["src/a", "src/c"])])
        self.assertEqual(d_["new"]["name_coverage"], [4, 6])
        self.assertEqual(d_["new"]["resolution"], [3, 6])

    def test_delta_refuses_a_different_names_file_unless_allowed(self):
        import link_census
        lines = self.build(self.table(), ["_lib"])
        head = json.loads(lines[0])
        head["names_sha256"] = "d" * 64
        head.pop("header_sha256")
        head["header_sha256"] = hashlib.sha256(link_census.dumps(head).encode()).hexdigest()
        other = [link_census.dumps(head)] + lines[1:]
        with tempfile.TemporaryDirectory() as d:
            a = link_census.read_sidecar(self.write(d, lines, "a.jsonl"))
            b = link_census.read_sidecar(self.write(d, other, "b.jsonl"))
        with self.assertRaises(ValueError):
            link_census.delta(a, b)
        self.assertEqual(link_census.delta(a, b, allow_names_change=True)["provider_changed"], [])

    def test_classification_is_recomputed_even_after_rehash(self):
        import link_census
        lines = self.build(self.table(extra={"b.obj": coff(strong=["_dup"])}), ["_lib"])
        self.assertIn("disagrees", self.refused(self.edit(lines, "_dup", status="comdat", reason=None)))
        self.assertIn("held provider", self.refused(self.edit(lines, "_dup", held=1)))
        self.assertIn("library flag", self.refused(self.edit(lines, "_gone", library=True)))
        head = dict(json.loads(lines[0]), revision="6" * 40)
        self.assertIn("header_sha256", self.refused([link_census.dumps(head)] + lines[1:]))

    def test_size_contracts_and_unavailable_equality(self):
        import link_census
        def classification(sel, other):
            return link_census.classify([(o, {"kind": "comdat", "sel": sel, "what": "code", "size": size})
                                         for o, size in (("a", 8), ("b", other))])
        self.assertEqual(classification(3, 12), ("multiply_defined", "comdat-size-mismatch"))
        self.assertEqual(classification(4, 12), ("multiply_defined", "comdat-size-mismatch"))
        self.assertEqual(classification(4, 8), ("ambiguous", "comdat-exact-match-unchecked"))
        self.assertEqual(classification(2, 12), ("ambiguous", "comdat-size"))
        self.assertEqual(classification(6, 12), ("comdat", None))

    def test_delta_separates_unneeded_new_conflict_and_indirect_coverage(self):
        import link_census
        old = self.build(self.table(user_undefs=("_gone", "_dup", "_al", "_old", "_new"),
                                    extra={"b.obj": coff(strong=["_dup"])}), ["_lib"])
        new = self.build(self.table(user_undefs=("_gone", "_dup", "_al", "_new"),
                                    extra={"b.obj": coff(strong=["_new", "_gone"], alt=[("_al", "_new")]),
                                           "c.obj": coff(strong=["_dup"])}), ["_lib"], "b" * 40)
        with tempfile.TemporaryDirectory() as d:
            delta = link_census.delta(link_census.read_sidecar(self.write(d, old, "old")),
                                      link_census.read_sidecar(self.write(d, new, "new")))
        self.assertEqual([m["name"] for m in delta["new_conflicts"]], ["_dup"])
        self.assertEqual([m["name"] for m in delta["no_longer_needed"]], ["_old"])
        self.assertEqual([m["name"] for m in delta["covered_only"]], ["_al"])
        self.assertEqual({m["name"] for m in delta["resolved_since"]}, {"_gone", "_new"})

    def test_delta_command_fails_closed(self):
        lines = self.build(self.table(), ["_lib"])
        with tempfile.TemporaryDirectory() as d:
            good = self.write(d, lines, "good.jsonl")
            bad = Path(d, "bad.jsonl")
            bad.write_text("\n".join(lines[:-1]) + "\n")
            run = lambda *a: subprocess.run([sys.executable, "-B", str(NIGHTLY / "link_census.py"), "delta", *a],
                                            capture_output=True, text=True)
            self.assertNotEqual(run(str(good), str(bad)).returncode, 0)
            ok = run(str(good), str(good), "--out", str(Path(d, "delta.json")))
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertEqual(json.loads(Path(d, "delta.json").read_text())["schema"], "bfme2-link-delta/1")


class LinkCensusCommand(unittest.TestCase):
    """End to end over a shard directory, with the object reader replaced."""

    def make(self, root, sha=SHA, shard_json=True):
        d = Path(root) / "nightly-shard-0-a1"
        (d / "obj").mkdir(parents=True)
        lines = []
        for tu in ("src/a.cpp", "src/u.cpp"):
            lines.append(json.dumps({"tu": tu}))
            name = tu.replace("/", "_") + ".obj"
            (d / "obj" / name).write_bytes(name.encode())
            (d / "obj" / (name + ".compile.json")).write_text(json.dumps(
                {"object_sha256": hashlib.sha256(name.encode()).hexdigest()}))
        (d / "judge.jsonl").write_text("".join(line + "\n" for line in lines))
        if shard_json:
            (d / "shard.json").write_text(json.dumps({"sha": sha, "shard": 0, "shards": 1,
                                                        "files": 2, "compiled": 2, "compile_errors": 0}))
        Path(root, "names.txt").write_text("_lib\n")

    def run_main(self, root, *extra, env_sha=SHA):
        import link_census
        from unittest import mock
        table = {"src_a.cpp.obj": coff(strong=["_s"]), "src_u.cpp.obj": coff(undefs=["_s", "_lib", "_gone"])}
        argv = ["link_census.py", str(Path(root) / "nightly-shard-0-a1"), "--names", str(Path(root, "names.txt")),
                "--out", str(Path(root, "link.json")), *extra]
        env = {k: v for k, v in os.environ.items() if k not in ("NIGHTLY_SHA", "GITHUB_SHA")}
        if env_sha:
            env["NIGHTLY_SHA"] = env_sha
        with mock.patch.object(link_census.coffsym, "obj_symbols", lambda p: table[Path(p).name]), \
                mock.patch.object(sys, "argv", argv), mock.patch.dict(os.environ, env, clear=True):
            link_census.main()
        return json.loads(Path(root, "link.json").read_text())

    def test_pins_revision_and_writes_a_checked_sidecar(self):
        import link_census
        with tempfile.TemporaryDirectory() as d:
            self.make(d)
            out = self.run_main(d, "--sidecar", str(Path(d, "s.jsonl.gz")), "--revision", SHA)
            self.assertEqual((out["revision"], out["pair"], out["resolution"]["pair"]), (SHA, [2, 3], [2, 3]))
            sc = link_census.read_sidecar(Path(d, "s.jsonl.gz"))
            self.assertEqual(sc["header"]["records_sha256"], out["sidecar"]["records_sha256"])
            self.assertEqual([t for _, t, _ in sc["objects"]], ["src/a.cpp", "src/u.cpp"])
            self.assertEqual(sc["header"]["names_sha256"], out["names_sha256"])

    def test_source_set_matches_git_contents_only(self):
        from unittest import mock
        import link_census
        raw = b"100644 blob x\tsrc/a.cpp\0" b"100644 blob x\tsrc/x y.C\0" b"100644 blob x\tsrc/include.h\0"
        with mock.patch.object(link_census.subprocess, "check_output", return_value=raw) as read:
            link_census.check_source_set(SHA, {"a.obj": "src/a.cpp", "x.obj": "src/x y.C"})
            read.assert_called_once_with(["git", "--no-replace-objects", "ls-tree", "-rz", SHA, "--", "src"])
            with self.assertRaisesRegex(ValueError, "judged files differ"):
                link_census.check_source_set(SHA, {"a.obj": "src/a.cpp"})
            with self.assertRaisesRegex(ValueError, "judged files differ"):
                link_census.check_source_set(SHA, {"a.obj": "src/a.cpp", "x.obj": "src/other.c"})

    def test_without_shard_commit_the_local_count_is_unbound_and_sidecar_refused(self):
        with tempfile.TemporaryDirectory() as d:
            self.make(d, shard_json=False)
            self.assertIsNone(self.run_main(d)["revision"])
            Path(d, "link.json").unlink()
            with self.assertRaises(SystemExit):
                self.run_main(d, "--sidecar", str(Path(d, "s.jsonl")))
            self.assertEqual(sorted(p.name for p in Path(d).iterdir()), ["names.txt", "nightly-shard-0-a1"])

    def test_mismatched_commit_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            self.make(d)
            with self.assertRaises(SystemExit):
                self.run_main(d, "--revision", "b" * 40)
            with self.assertRaises(SystemExit):
                self.run_main(d, "--sidecar", str(Path(d, "s.jsonl")), env_sha="b" * 40)
            self.assertFalse(Path(d, "s.jsonl").exists() or Path(d, "link.json").exists())

    def test_shards_naming_two_commits_are_refused(self):
        import link_census
        with tempfile.TemporaryDirectory() as d:
            self.make(d)
            e = Path(d, "nightly-shard-1-a1")
            e.mkdir()
            (e / "judge.jsonl").write_text("")
            (e / "shard.json").write_text(json.dumps({"sha": "b" * 40}))
            with self.assertRaises(ValueError):
                link_census.shard_revision(d)

    def test_incomplete_build_cannot_name_a_revision(self):
        import link_census
        for update in ({"shards": 2}, {"files": 1}, {"compiled": 1}, {"compile_errors": 1}, {"shard": True}):
            with self.subTest(update=update), tempfile.TemporaryDirectory() as d:
                self.make(d)
                path = next(Path(d).rglob("shard.json"))
                path.write_text(json.dumps(dict(json.loads(path.read_text()), **update)))
                with self.assertRaises(SystemExit):
                    self.run_main(d, "--revision", SHA, "--sidecar", str(Path(d) / "s.jsonl"))
                self.assertFalse(Path(d, "s.jsonl").exists() or Path(d, "link.json").exists())
        with tempfile.TemporaryDirectory() as d:
            self.make(d)
            path = next(Path(d).rglob("shard.json"))
            path.write_text(json.dumps(dict(json.loads(path.read_text()), shards=2)))
            import shutil
            second = Path(d) / "shard-2"
            shutil.copytree(path.parent, second)
            with self.assertRaisesRegex(ValueError, "distinct shards"):
                link_census.shard_revision(d)
            (second / "shard.json").write_text(json.dumps(dict(json.loads(path.read_text()), shard=1, sha="b"*40)))
            with self.assertRaisesRegex(ValueError, "single commit"):
                link_census.shard_revision(d)

    def test_summary_only_counts_current_checked_providers(self):
        with tempfile.TemporaryDirectory() as d:
            self.make(d)
            out = self.run_main(d, "--sidecar", str(Path(d, "s.jsonl")), "--revision", SHA)
            path = Path(d, "link.json")
            checked = result.read_link(path)
            self.assertEqual(checked["resolution"]["pair"], [2, 3])
            self.assertEqual(checked["revision"], SHA)
            full = dict(CINFO, files=2, compiled=2)
            payload = dict(meta(game_job="skipped", live=False), link=checked)
            report = result.build(full, None, payload)
            self.assertIn("Static providers", result.summary(report))
            prior = result.build(full, None, dict(payload, sha="b" * 40))
            self.assertIsNone(prior["provided_required_symbols"])
            self.assertFalse(prior["linking_measured"]["this_run"])
            out["resolution"]["by_status"]["strong"] = 9
            path.write_text(json.dumps(out))
            self.assertNotIn("resolution", result.read_link(path))
            self.assertEqual(result.read_link(path)["provided"], 2)

    def test_colliding_source_files_are_refused(self):
        import link_census
        with tempfile.TemporaryDirectory() as d:
            Path(d, "judge.jsonl").write_text(json.dumps({"tu": "src/a_b.cpp"}) + "\n"
                                              + json.dumps({"tu": "src/a/b.cpp"}) + "\n")
            with self.assertRaises(ValueError):
                link_census.source_map(d)

    def test_stage2_build_tools_import_in_isolated_interpreter(self):
        tools_dir = NIGHTLY.parents[1] / "tools/judge/runner-tools"
        code = "import os, sys; sys.path.insert(0, os.environ['NIGHTLY_BUILD_TOOLS']); import build; assert callable(build.compiler_environment)"
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code],
                           env={**os.environ, "NIGHTLY_BUILD_TOOLS": str(tools_dir)},
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)



# ----------------------------------------------------------------------------------------------- PR-5: COFF audit
TEXT_COMDAT, TEXT, DATA, RDATA = 0x60501020, 0x60500020, 0xC0300040, 0x40300040
XDATA, CRT, DEBUG_F, DRECTVE = 0x40301040, 0x40300040, 0x42101040, 0x00100A00
DIR32, DIR32NB, REL32 = 6, 7, 0x14


class Obj:
    """A COFF object written byte for byte the way cl.exe lays one out: header, section table, raw data and
    relocations, symbol table (each section's own symbol with its auxiliary record first) and string table."""

    def __init__(self):
        self.sections, self.symbols = [], []

    def section(self, name, chars, data=b"", relocs=(), sel=0, assoc=0, size=None, ovfl=False):
        self.sections.append({"name": name, "chars": chars | (0x01000000 if ovfl else 0), "data": data,
                              "relocs": list(relocs), "sel": sel, "assoc": assoc,
                              "size": len(data) if size is None else size, "ovfl": ovfl})
        return len(self.sections)

    def sym(self, name, sec, value=0, typ=0, cls=2, weak_default=None):
        self.symbols.append({"name": name, "sec": sec, "value": value, "type": typ, "cls": cls,
                             "weak": weak_default})

    def func(self, name, sel=2, relocs=(), cls=2, body=b"\x90" * 8, chars=TEXT_COMDAT):
        sec = self.section(".text", chars, body, relocs, sel)
        self.sym(name, sec, 0, 0x20, cls)
        return sec

    def undef(self, name, func=True):
        self.sym(name, 0, 0, 0x20 if func else 0, 2)

    def build(self):
        import struct
        strtab = bytearray(4)

        def short(name):
            raw = name.encode("latin-1")
            if len(raw) <= 8:
                return raw.ljust(8, b"\0")
            off = len(strtab)
            strtab.extend(raw + b"\0")
            return b"\0\0\0\0" + struct.pack("<I", off)

        entries, index = [], {}
        for i, s in enumerate(self.sections, 1):
            index[("sec", i)] = len(entries)
            entries.append(("section", i, s))
            entries.append(None)
        for sym in self.symbols:
            index.setdefault(sym["name"], len(entries))
            entries.append(("symbol", None, sym))
            if sym["weak"] or sym["cls"] == 105:
                entries.append(None)

        def target(t):
            if isinstance(t, tuple):
                return index[t]
            if t in index:
                return index[t]
            return index[("sec", next(i for i, s in enumerate(self.sections, 1) if s["name"] == t))]

        header_size = 20 + 40 * len(self.sections)
        body = bytearray()
        layout = []
        for s in self.sections:
            raw_ptr = header_size + len(body) if s["data"] else 0
            body.extend(s["data"])
            rel_ptr = header_size + len(body) if s["relocs"] else 0
            relocs = [(len(s["relocs"]) + 1, 0, 0)] if s["ovfl"] else []
            relocs += [(va, target(t), typ) for va, t, typ in s["relocs"]]
            for va, sym, typ in relocs:
                body.extend(struct.pack("<IIH", va, sym, typ))
            layout.append((raw_ptr, rel_ptr, 0xFFFF if s["ovfl"] else len(s["relocs"])))
        symptr = header_size + len(body)
        table = bytearray()
        for e in entries:
            if e is None:
                continue
            kind, i, s = e
            if kind == "section":
                table.extend(short(s["name"]) + struct.pack("<IhHBB", 0, i, 0, 3, 1))
                table.extend(struct.pack("<IHHIHB", s["size"], len(s["relocs"]) & 0xFFFF, 0, 0, s["assoc"], s["sel"])
                             .ljust(18, b"\0"))
            else:
                naux = 1 if s["weak"] or s["cls"] == 105 else 0
                table.extend(short(s["name"]) + struct.pack("<IhHBB", s["value"], s["sec"], s["type"], s["cls"], naux))
                if naux:
                    table.extend(struct.pack("<II", index[s["weak"]], 3).ljust(18, b"\0"))
        struct.pack_into("<I", strtab, 0, len(strtab))
        out = bytearray(struct.pack("<HHIIIHH", 0x14C, len(self.sections), 0, symptr, len(table) // 18, 0, 0))
        for s, (raw_ptr, rel_ptr, nrel) in zip(self.sections, layout):
            name = s["name"].encode()
            if len(name) > 8:
                off = len(strtab)
                strtab.extend(name + b"\0")
                struct.pack_into("<I", strtab, 0, len(strtab))
                name = ("/%d" % off).encode()
            out.extend(name.ljust(8, b"\0") + struct.pack("<IIIIIIHHI", 0, 0, s["size"], raw_ptr, rel_ptr, 0, nrel, 0,
                                                          s["chars"]))
        return bytes(out + body + table + strtab)


def o00137510():
    """src/unk/O00137510.cpp as VC++ 7.1 compiled it (MATCH 3/3, object verified): one non-COMDAT .data holding
    three external member-function pointers at 0, 4 and 8 (the section's own symbol also sits at 0), each a DIR32
    to an inline DX8Caps accessor emitted as a selection-2 COMDAT with an associative .debug$F."""
    o = Obj()
    o.section(".drectve", DRECTVE, b'   /DEFAULTLIB:"stlport_vc7_static.lib" /DEFAULTLIB:"uuid.lib" '
                                   b'/DEFAULTLIB:"MSVCRT" /DEFAULTLIB:"OLDNAMES" ')
    o.section(".debug$S", 0x42100040, b"\0" * 152)
    targets = ("?Support_ModAlphaAddClr@DX8Caps@@QBE_NXZ", "?Is_Fog_Allowed@DX8Caps@@QBE_NXZ",
               "?Get_Vendor@DX8Caps@@QBEIXZ")
    data = o.section(".data", DATA, b"\0" * 12, [(0, targets[0], DIR32), (4, targets[1], DIR32), (8, targets[2], DIR32)])
    for t in targets:
        sec = o.func(t, sel=2, body=b"\x8b\x41\x00\xc3\x90\x90\x90")
        o.section(".debug$F", DEBUG_F, b"\0" * 16, [(0, ("sec", sec), DIR32NB)], sel=5, assoc=sec)
    o.sym("?DX8CapsGetVendor@@3P8DX8Caps@@BEIXZQ1@", data, 8)
    o.sym("?DX8CapsIsFogAllowed@@3P8DX8Caps@@BE_NXZQ1@", data, 4)
    o.sym("?DX8CapsSupportModAlphaAddClr@@3P8DX8Caps@@BE_NXZQ1@", data, 0)
    return o


def caller(name, calls, label="caller", static=False, sel=None):
    """An object whose function `label` calls each of `calls` (REL32); non-COMDAT unless sel is given."""
    o = Obj()
    relocs = [(1 + 5 * k, n, REL32) for k, n in enumerate(calls)]
    if sel is None:
        o.func(label, sel=0, relocs=relocs, cls=3 if static else 2, chars=TEXT)
    else:
        o.func(label, sel=sel, relocs=relocs, cls=3 if static else 2)
    for n in calls:
        o.undef(n)
    return o


def forcer(name="?Pmf@@3P8X@@AEXXZQ1@", target="?f@X@@QAEXXZ", define=True, sel=2, static=False):
    """One object holding the member-function pointer `name` (4 bytes of .data) to `target`, which it defines as
    an inline (selection 2) COMDAT, or only refers to."""
    o = Obj()
    data = o.section(".data", DATA, b"\0" * 4, [(0, target, DIR32)])
    if define:
        o.func(target, sel=sel)
    else:
        o.undef(target)
    o.sym(name, data, 0, 0, 3 if static else 2)
    return o


COMPLETE = {"complete": True, "roots": set(), "incoming": set(), "digest": "c" * 64, "reason": None}


class CoffAudit(unittest.TestCase):
    def audit(self, objects, sources=None, library=(), retail=(), projection=None, profiles=None):
        import coff_audit
        built = [(name, o.build() if isinstance(o, Obj) else o, (profiles or {}).get(name, "p" * 64))
                 for name, o in objects.items()]
        return coff_audit.audit(built, sources or {}, library, retail, projection)

    def by_symbol(self, res):
        return {s: r for r in res["candidates"] for s in r["symbols"]}

    def test_live_o00137510_three_forcers_share_one_data_section(self):
        res = self.audit({"src_unk_O00137510.cpp.obj": o00137510()})
        rows = res["candidates"]
        self.assertEqual([(r["section"], r["offset"], r["size"], r["shape"], r["linkage"]) for r in rows],
                         [(".data", 0, 4, "pointer", "external"), (".data", 4, 4, "pointer", "external"),
                          (".data", 8, 4, "pointer", "external")])
        self.assertEqual([r["symbols"] for r in rows], [["?DX8CapsSupportModAlphaAddClr@@3P8DX8Caps@@BE_NXZQ1@"],
                                                       ["?DX8CapsIsFogAllowed@@3P8DX8Caps@@BE_NXZQ1@"],
                                                       ["?DX8CapsGetVendor@@3P8DX8Caps@@BEIXZQ1@"]])
        for r in rows:          # each accessor is reached only through its forcer: all three hold
            self.assertEqual((r["rebuilt_verdict"], r["classification"]), ("LOAD_BEARING_HOLD", "LOAD_BEARING_HOLD"))
            self.assertEqual([t["reachable"] for t in r["targets"]], [False])
        self.assertEqual(res["counts"], {"REDUNDANT_CANDIDATE": 0, "LOAD_BEARING_HOLD": 3, "DEAD_NOOP": 0})
        self.assertEqual((res["directive_forcers"], res["notes"], res["inventory"]), ([], [], "rebuilt-objects-only"))

    def test_live_objects_when_supplied(self):
        """BFME_NIGHTLY_LIVE_OBJECTS: a folder of VC++ 7.1 objects (src_unk_O00137510.cpp.obj among them) compiled
        from this tree. A skip here proves nothing; the synthetic transcription above always runs."""
        folder = os.environ.get("BFME_NIGHTLY_LIVE_OBJECTS")
        if not folder:
            self.skipTest("no live VC++ 7.1 objects supplied (BFME_NIGHTLY_LIVE_OBJECTS)")
        objs = {p.name: p.read_bytes() for p in sorted(Path(folder).glob("*.obj"))}
        res = self.audit(objs)
        live = [r for r in res["candidates"] if r["object"] == "src_unk_O00137510.cpp.obj"]
        self.assertEqual([(r["offset"], r["classification"]) for r in live],
                         [(0, "LOAD_BEARING_HOLD"), (4, "LOAD_BEARING_HOLD"), (8, "LOAD_BEARING_HOLD")])
        for r in res["candidates"]:              # every candidate is a named source-level pointer, never metadata
            self.assertFalse(any(s.startswith(("??_", "__real@", "$SG")) for s in r["symbols"]), r)

    def test_l8_nonconst_member_pointer_to_selectany_inline_is_held(self):
        res = self.audit({"src_l8.cpp.obj": forcer()}, projection=COMPLETE)
        (row,) = res["candidates"]
        self.assertEqual((row["rebuilt_verdict"], row["classification"]), ("LOAD_BEARING_HOLD", "LOAD_BEARING_HOLD"))
        self.assertIn("?f@X@@QAEXXZ is reached only through the forcers", row["reasons"])
        self.assertEqual(res["inventory"], "bound")

    def test_redundant_only_with_a_complete_projection_and_unreferenced_storage(self):
        objs = {"src_g.cpp.obj": forcer(define=False), "src_x.cpp.obj": caller("x", ["?f@X@@QAEXXZ"]),
                "src_f.cpp.obj": Obj()}
        objs["src_f.cpp.obj"].func("?f@X@@QAEXXZ", sel=2)
        # rebuilt objects alone: the target stays reachable, but the retained base is unknown -> held
        (row,) = self.audit(objs)["candidates"]
        self.assertEqual((row["rebuilt_verdict"], row["classification"]), ("REDUNDANT_CANDIDATE", "LOAD_BEARING_HOLD"))
        self.assertTrue(any(r.startswith("retained reference-base storage unknown") for r in row["reasons"]))
        # bound projection that does not reference the storage -> redundant
        (row,) = self.audit(objs, projection=COMPLETE)["candidates"]
        self.assertEqual((row["classification"], row["reasons"]), ("REDUNDANT_CANDIDATE", []))
        # retained-reference-only storage use -> held, though the target is reachable
        uses = dict(COMPLETE, incoming={"?Pmf@@3P8X@@AEXXZQ1@"})
        (row,) = self.audit(objs, projection=uses)["candidates"]
        self.assertEqual((row["rebuilt_verdict"], row["classification"]), ("REDUNDANT_CANDIDATE", "LOAD_BEARING_HOLD"))
        self.assertIn("the storage is referenced by a retained reference-base object", row["reasons"])

    def test_profile_partitioned_copies_are_never_reachable(self):
        objs = {"src_g.cpp.obj": forcer(), "src_x.cpp.obj": caller("x", ["?f@X@@QAEXXZ"])}
        objs["src_x.cpp.obj"].func("?f@X@@QAEXXZ", sel=2)
        same = self.audit(objs, projection=COMPLETE)
        self.assertEqual(same["candidates"][0]["classification"], "REDUNDANT_CANDIDATE")
        other = self.audit(objs, projection=COMPLETE, profiles={"src_x.cpp.obj": "q" * 64})
        row = other["candidates"][0]
        self.assertEqual(row["classification"], "LOAD_BEARING_HOLD")
        self.assertIn("?f@X@@QAEXXZ has copies compiled under different or unmeasured profiles", row["reasons"])

    def test_dead_static_cycle_does_not_keep_the_target(self):
        cyc = Obj()
        cyc.func("_s1", sel=1, cls=3, relocs=[(1, "_s2", REL32), (6, "?f@X@@QAEXXZ", REL32)])
        cyc.func("_s2", sel=1, cls=3, relocs=[(1, "_s1", REL32)])
        cyc.undef("?f@X@@QAEXXZ")
        objs = {"src_g.cpp.obj": forcer(), "src_c.cpp.obj": cyc}
        (row,) = self.audit(objs, projection=COMPLETE)["candidates"]
        self.assertEqual(row["classification"], "LOAD_BEARING_HOLD")     # the cycle has incoming references only
        cyc.func("_root", sel=1, relocs=[(1, "_s1", REL32)])               # a no-duplicates external reaches it
        (row,) = self.audit(objs, projection=COMPLETE)["candidates"]
        self.assertEqual(row["classification"], "REDUNDANT_CANDIDATE")

    def test_alias_reach_and_alias_storage_use(self):
        alias = Obj()
        alias.func("_user", sel=0, chars=TEXT, relocs=[(1, "_alias", REL32)])
        alias.undef("?f@X@@QAEXXZ")
        alias.sym("_alias", 0, 0, 0x20, 105, weak_default="?f@X@@QAEXXZ")
        objs = {"src_g.cpp.obj": forcer(), "src_a.cpp.obj": alias}
        (row,) = self.audit(objs, projection=COMPLETE)["candidates"]
        self.assertEqual(row["classification"], "REDUNDANT_CANDIDATE")    # reached through the weak default
        # a weak external whose default is the forcer itself references its storage: no candidate
        ref = Obj()
        ref.undef("?Pmf@@3P8X@@AEXXZQ1@", func=False)
        ref.sym("_pmfalias", 0, 0, 0, 105, weak_default="?Pmf@@3P8X@@AEXXZQ1@")
        self.assertEqual(self.audit({"src_g.cpp.obj": forcer(), "src_r.cpp.obj": ref})["candidates"], [])
        # an /alternatename naming the forcer as the default does too
        alt = Obj()
        alt.section(".drectve", DRECTVE, b"/alternatename:_other=?Pmf@@3P8X@@AEXXZQ1@ ")
        self.assertEqual(self.audit({"src_g.cpp.obj": forcer(), "src_t.cpp.obj": alt})["candidates"], [])

    def test_dual_forcers_are_removed_together(self):
        two = {"src_g1.cpp.obj": forcer("?P1@@3P8X@@AEXXZQ1@"), "src_g2.cpp.obj": forcer("?P2@@3P8X@@AEXXZQ1@")}
        rows = self.audit(two, projection=COMPLETE)["candidates"]
        # removed one at a time, each would look redundant (the other still refers to f); together f is gone
        self.assertEqual([r["classification"] for r in rows], ["LOAD_BEARING_HOLD", "LOAD_BEARING_HOLD"])

    def test_associative_xdata_is_neither_root_nor_reference(self):
        o = forcer()
        sec = next(i for i, s in enumerate(o.sections, 1) if s["name"] == ".text")
        o.section(".xdata$x", XDATA, b"\0" * 16, [(0, ("sec", sec), DIR32), (4, "___CxxFrameHandler", DIR32)],
                  sel=5, assoc=sec)
        o.undef("___CxxFrameHandler")
        (row,) = self.audit({"src_g.cpp.obj": o}, projection=COMPLETE)["candidates"]
        self.assertEqual(row["classification"], "LOAD_BEARING_HOLD")

    def test_dead_noop_static_const_member_pointer(self):
        src = ("#include \"X.h\"\n"
               "static void (X::*const DeadEntry)() = &X::f;\n"
               "void (X::*LiveEntry)() = &X::f;\n")
        o = forcer("?LiveEntry@@3P8X@@AEXXZQ1@")                    # the compiler kept LiveEntry, dropped DeadEntry
        res = self.audit({"src_d.cpp.obj": o}, sources={"src_d.cpp.obj": src})
        self.assertEqual(res["dead_noop"], [{"object": "src_d.cpp.obj", "line": 2, "name": "DeadEntry",
                                             "classification": "DEAD_NOOP"}])
        self.assertEqual(res["counts"]["DEAD_NOOP"], 1)
        self.assertEqual(res["lexical_forcers"], 2)
        # a kept internal forcer (VC++ 7.1 keeps `static ... *const` with an initializer as _Name) is not dead
        kept = forcer("_DeadEntry", static=True)
        res = self.audit({"src_d.cpp.obj": kept}, sources={"src_d.cpp.obj": src})
        self.assertEqual(res["dead_noop"], [])
        self.assertEqual(res["candidates"][0]["linkage"], "static")

    def test_unbuilt_fieldparse_is_never_flagged(self):
        src = ("static const FieldParse dataFieldParse[] = {\n  { \"Speed\", INI::parseReal, NULL, 0x10 },\n"
               "  { 0, 0, 0, 0 }\n};\n"
               "void X::build() { void (X::*local)() = &X::f; (this->*local)(); }\n")
        res = self.audit({"src_fp.cpp.obj": Obj()}, sources={"src_fp.cpp.obj": src, "src_unbuilt.cpp.obj": src})
        self.assertEqual((res["candidates"], res["dead_noop"], res["lexical_forcers"]), ([], [], 0))
        # a built table: strings and code in one span is not a forcer
        o = Obj()
        o.section(".rdata", RDATA, b"\0" * 32, [(0, "$SG1", DIR32), (4, "?parseReal@INI@@SAXPAV1@PAXPBX1@Z", DIR32)])
        sg = o.section(".rdata", RDATA, b"Speed\0\0\0")
        o.sym("$SG1", sg, 0, 0, 3)
        o.sym("_dataFieldParse", 1, 0, 0, 3)
        o.undef("?parseReal@INI@@SAXPAV1@PAXPBX1@Z")
        self.assertEqual(self.audit({"src_fp.cpp.obj": o})["candidates"], [])

    def test_section_symbols_are_filtered_before_partitioning(self):
        o = Obj()
        data = o.section(".data", DATA, b"\0" * 8 + b"\x08\0\0\0" + b"\0" * 4,
                         [(0, "?f@X@@QAEXXZ", DIR32)])
        o.sym("?Pmf@@3P8X@@AEXXZQ1@", data, 0)
        o.sym("_state", data, 8, 0, 3)
        # a root refers to `.data`+8 through the section's own symbol (value 0): that is _state, never Pmf
        o.func("_use", sel=0, chars=TEXT, body=b"\xa1\x08\0\0\0\xc3\x90\x90", relocs=[(1, ("sec", data), DIR32)])
        o.func("?f@X@@QAEXXZ", sel=2)
        import coff_audit
        built = o.build()
        unit = coff_audit.Unit(0, coff_audit.Coff(built), "o", None)
        names = [unit.coff.symbols[i]["name"] for i in unit.symbols_at((0, data, 0))]
        self.assertEqual(names, ["?Pmf@@3P8X@@AEXXZQ1@"])
        self.assertEqual(unit.span(data, 8), (0, data, 8))
        rows = self.audit({"src_s.cpp.obj": built})["candidates"]
        self.assertEqual([r["symbols"] for r in rows], [["?Pmf@@3P8X@@AEXXZQ1@"]])
        self.assertEqual((rows[0]["offset"], rows[0]["size"]), (0, 4))    # trailing alignment zeros tolerated

    def test_relocation_overflow_and_directives(self):
        import coff_audit
        o = Obj()
        relocs = [(4 * k, "?f@X@@QAEXXZ", DIR32) for k in range(3)]
        o.section(".data", DATA, b"\0" * 12, relocs, ovfl=True)
        o.undef("?f@X@@QAEXXZ")
        o.section(".drectve", DRECTVE, b'-include:_kept /DEFAULTLIB:"LIBC" /export:_exp /weird:1 ')
        c = coff_audit.Coff(o.build())
        self.assertEqual(len(c.sections[1]["relocs"]), 3)
        self.assertEqual([d[0] for d in c.directives()], ["include", "defaultlib", "export", "weird"])

    def test_directive_roots_hand_forcers_and_template_statics(self):
        g = forcer()
        hand = Obj()
        hand.section(".drectve", DRECTVE, b"/include:?f@X@@QAEXXZ ")
        res = self.audit({"src_g.cpp.obj": g, "src_h.cpp.obj": hand}, projection=COMPLETE)
        self.assertEqual(res["candidates"][0]["classification"], "REDUNDANT_CANDIDATE")    # a directive root
        self.assertEqual(res["directive_forcers"], [{"object": "src_h.cpp.obj", "directive": "/include:?f@X@@QAEXXZ"}])
        tmpl = Obj()
        tmpl.section(".drectve", DRECTVE, b"/include:?s@?$T@H@@2HA ")
        sec = tmpl.section(".data", DATA | 0x1000, b"\0" * 4, sel=2)
        tmpl.sym("?s@?$T@H@@2HA", sec, 0)
        tmpl.section(".CRT$XCU", CRT | 0x1000, b"\0" * 4, [(0, "_init", DIR32)], sel=5, assoc=sec)
        tmpl.func("_init", sel=1, cls=3)
        self.assertEqual(self.audit({"src_t.cpp.obj": tmpl})["directive_forcers"], [])
        odd = Obj()
        odd.section(".drectve", DRECTVE, b"/section:.foo,RW ")
        res = self.audit({"src_g.cpp.obj": forcer(), "src_o.cpp.obj": odd, "src_x.cpp.obj": caller("x", ["?f@X@@QAEXXZ"])},
                         projection=COMPLETE)
        self.assertEqual(res["notes"], ["src_o.cpp.obj: unsupported linker directive /section:.foo,RW"])
        self.assertEqual(res["candidates"][0]["classification"], "LOAD_BEARING_HOLD")

    def test_library_names_never_count_as_references(self):
        lib = {"?Pmf@@3P8X@@AEXXZQ1@", "?f@X@@QAEXXZ"}
        res = self.audit({"src_g.cpp.obj": forcer()}, library=lib, projection=COMPLETE)
        self.assertEqual(len(res["candidates"]), 1)                      # still a candidate: no incoming reference
        self.assertEqual(res["candidates"][0]["classification"], "LOAD_BEARING_HOLD")

    def test_retail_roots_and_incoming_references_exclude_candidates(self):
        self.assertEqual(self.audit({"src_g.cpp.obj": forcer()}, retail={"?Pmf@@3P8X@@AEXXZQ1@"})["candidates"], [])
        user = Obj()
        user.func("_read", sel=0, chars=TEXT, relocs=[(1, "?Pmf@@3P8X@@AEXXZQ1@", DIR32)])
        user.undef("?Pmf@@3P8X@@AEXXZQ1@", func=False)
        self.assertEqual(self.audit({"src_g.cpp.obj": forcer(), "src_u.cpp.obj": user})["candidates"], [])

    def test_zero_false_positives_on_ordinary_objects(self):
        o = Obj()
        vt = o.section(".rdata", RDATA | 0x1000, b"\0" * 8, [(0, "?f@X@@UAEXXZ", DIR32), (4, "?g@X@@UAEXXZ", DIR32)], sel=2)
        o.sym("??_7X@@6B@", vt, 0)
        o.func("?f@X@@UAEXXZ", sel=2)
        o.func("?g@X@@UAEXXZ", sel=2)
        crt = o.section(".CRT$XCU", CRT, b"\0" * 4, [(0, "_$E1", DIR32)])
        o.func("_$E1", sel=1, cls=3)
        o.sym("_$S1", crt, 0, 0, 3)
        lit = o.section(".rdata", RDATA | 0x1000, b"\0\0\x80\x3f", sel=2)
        o.sym("__real@3f800000", lit, 0)
        table = o.section(".data", DATA, b"\0" * 20 + b"\x05\0\0\0" + b"\x07\0\0\0",
                          [(0, "?f@X@@UAEXXZ", DIR32)])
        o.sym("_mixed", table, 0, 0, 3)                     # 24 bytes: a code address and, past 16 bytes, an int
        o.sym("_count", table, 24, 0, 2)                    # a plain counter: no relocation at all
        self.assertEqual(self.audit({"src_o.cpp.obj": o})["candidates"], [])

    def test_retail_exports_of_the_pinned_baseline(self):
        import coff_audit
        import link_census
        sha, names = link_census.read_baseline(REPO / "baseline/game.dat")
        self.assertEqual(sha, link_census.BASELINE_SHA256)
        self.assertGreater(len(names), 1000)
        self.assertEqual(names, sorted(set(names)))
        common = (REPO / "ci/managed-check/common.py")
        if common.is_file():
            self.assertIn(f'"baseline_sha256": "{link_census.BASELINE_SHA256}"', common.read_text())
        with tempfile.TemporaryDirectory() as d:
            Path(d, "game.dat").write_bytes(b"MZ" + b"\0" * 64)
            with self.assertRaises(ValueError):
                link_census.read_baseline(Path(d, "game.dat"))
        self.assertTrue(callable(coff_audit.pe_exports))


# ---------------------------------------------------------------------------------- PR-5: forcer file and roster
def forcer_shards(root, sha=SHA, objects=None):
    """One compile shard with two judged files, real COFF objects and the PR-5 roster fields."""
    d = Path(root) / "nightly-shard-0-a1"
    (d / "obj").mkdir(parents=True)
    objects = objects or {"src/g.cpp": forcer(), "src/x.cpp": caller("x", ["?f@X@@QAEXXZ"])}
    lines = []
    for tu, o in sorted(objects.items()):
        name = tu.replace("/", "_") + ".obj"
        data = o.build()
        (d / "obj" / name).write_bytes(data)
        (d / "obj" / (name + ".compile.json")).write_text(json.dumps({"object_sha256": hashlib.sha256(data).hexdigest()}))
        lines.append(json.dumps({"tu": tu, "rows": [], "blob": hashlib.sha1(tu.encode()).hexdigest(),
                                 "header_deps_sha256": "d" * 64, "compile_profile": "e" * 64}))
    (d / "judge.jsonl").write_text("".join(line + "\n" for line in lines))
    (d / "shard.json").write_text(json.dumps({"sha": sha, "shard": 0, "shards": 1, "files": len(lines),
                                              "compiled": len(lines), "compile_errors": 0}))
    return d


def forcer_doc(root, run_id="77", attempt="2", sources=None):
    import link_census
    d = Path(root)
    objs = link_census.object_set(d)
    source = link_census.source_map(d)
    baseline = (link_census.BASELINE_SHA256, ["?Exported@@3HA"])
    return link_census.forcer_document(objs, d, source, SHA, [], baseline, None, run_id, attempt,
                                       sources=sources if sources is not None else {})


class ForcerFile(unittest.TestCase):
    def test_document_binds_roster_objects_and_inputs(self):
        import link_census
        with tempfile.TemporaryDirectory() as d:
            forcer_shards(d)
            doc = link_census.check_forcers(forcer_doc(d))
        self.assertEqual(doc["schema"], "bfme2-emission-forcers/1")
        self.assertEqual([r[0] for r in doc["measured_roster"]], ["src/g.cpp", "src/x.cpp"])
        self.assertEqual(doc["measured_roster"][0][2:], ["d" * 64, "e" * 64])
        self.assertEqual((doc["run_id"], doc["run_attempt"], doc["nightly_status"]), ("77", "2", None))
        inputs = doc["comparable_inputs"]
        self.assertEqual(sorted(inputs), ["baseline_sha256", "census_policy_version", "compile_profile",
                                          "include_tree", "retail_data_roots_digest",
                                          "retained_ref_projection_digest", "src_tree"])
        self.assertEqual(doc["comparable_input_digest"], link_census.canonical(inputs))
        self.assertNotEqual(doc["comparable_input_digest"], doc["object_set_sha256"])
        self.assertNotEqual(doc["comparable_input_digest"], doc["measured_roster_digest"])
        self.assertEqual(doc["inventory"], "rebuilt-objects-only")
        self.assertEqual(doc["candidates"][0]["rebuilt_verdict"], "REDUNDANT_CANDIDATE")
        self.assertEqual(doc["candidates"][0]["classification"], "LOAD_BEARING_HOLD")   # fail-safe hold
        self.assertEqual(doc["candidates"][0]["tu"], "src/g.cpp")
        # the run fields stay outside the content digest; anything else changes it
        self.assertEqual(link_census.forcer_content(dict(doc, run_attempt="3", nightly_status="pass")),
                         doc["content_sha256"])
        for bad in (dict(doc, counts=dict(doc["counts"], LOAD_BEARING_HOLD=0)),
                    dict(doc, measured_roster=doc["measured_roster"][:1]), dict(doc, schema="x"),
                    dict(doc, comparable_inputs=dict(inputs, baseline_sha256="0" * 64))):
            with self.assertRaises(ValueError):
                link_census.check_forcers(bad)

    def test_an_unmeasured_profile_leaves_the_compile_profile_unbound(self):
        import link_census
        with tempfile.TemporaryDirectory() as d:
            shard = forcer_shards(d)
            rows = [json.loads(l) for l in (shard / "judge.jsonl").read_text().splitlines()]
            rows[0]["compile_profile"] = None
            (shard / "judge.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            doc = forcer_doc(d)
        self.assertIsNone(doc["comparable_inputs"]["compile_profile"])
        self.assertEqual(link_census.measured_roster({"a": {"blob": "zz"}}), [["a", None, None, None]])

    def test_command_writes_the_file_and_names_it_without_touching_the_sidecar(self):
        import link_census
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            forcer_shards(d)
            Path(d, "names.txt").write_text("_lib\n")
            Path(d, "game.dat").write_bytes(b"not the retail image")
            base = ["link_census.py", str(Path(d) / "nightly-shard-0-a1"), "--names", str(Path(d, "names.txt")),
                    "--out", str(Path(d, "link.json")), "--revision", SHA, "--sidecar", str(Path(d, "s.jsonl"))]
            env = dict(os.environ, NIGHTLY_SHA=SHA, GITHUB_RUN_ID="77", GITHUB_RUN_ATTEMPT="2")
            with mock.patch.object(sys, "argv", base + ["--forcers-out", str(Path(d, "f.json"))]), \
                    mock.patch.dict(os.environ, env, clear=True):
                with self.assertRaises(SystemExit):           # --forcers-out needs --baseline
                    link_census.main()
            with mock.patch.object(sys, "argv", base + ["--baseline", str(Path(d, "game.dat")),
                                                        "--forcers-out", str(Path(d, "f.json"))]), \
                    mock.patch.dict(os.environ, env, clear=True):
                with self.assertRaises(SystemExit) as stop:    # a different image is refused outright
                    link_census.main()
            self.assertIn("expected the pinned retail image", str(stop.exception))
            with mock.patch.object(sys, "argv", base + ["--baseline", str(REPO / "baseline/game.dat"),
                                                        "--forcers-out", str(Path(d, "f.json"))]), \
                    mock.patch.object(link_census, "revision_sources", lambda rev, paths: {}), \
                    mock.patch.dict(os.environ, env, clear=True):
                link_census.main()
            out = json.loads(Path(d, "link.json").read_text())
            data = Path(d, "f.json").read_bytes()
            doc = link_census.check_forcers(json.loads(data))
            side = link_census.read_sidecar(Path(d, "s.jsonl"))
        self.assertEqual(out["emission_forcers"]["file_sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual((doc["run_id"], doc["run_attempt"]), ("77", "2"))
        self.assertEqual(out["sidecar"]["schema"], "bfme2-link-sidecar/1")
        self.assertEqual(side["header"]["schema"], "bfme2-link-sidecar/1")
        self.assertEqual(out["sidecar"]["object_set_sha256"], doc["object_set_sha256"])
        self.assertEqual(link_census.STATUSES, ("missing", "multiply_defined", "ambiguous", "strong", "comdat",
                                                "common", "library", "alias", "weak_default"))
        self.assertEqual(link_census.SIDECAR_SCHEMA, "bfme2-link-sidecar/1")


class CompileEvidence(unittest.TestCase):
    def test_blob_ids_come_from_one_batched_ls_tree(self):
        import compile_main
        import types
        calls = []
        listing = (b"100644 blob " + b"1" * 40 + b"\tsrc/a.cpp\0" + b"100644 blob " + b"2" * 40 + b"\tsrc/Code/TARGA.CPP\0"
                   + b"040000 tree " + b"3" * 40 + b"\tsrc/unk\0")

        def run(*args):
            calls.append(args)
            return types.SimpleNamespace(stdout=listing)
        ids = compile_main.blob_ids(types.SimpleNamespace(run=run), SHA)
        self.assertEqual(ids, {"src/a.cpp": "1" * 40, "src/Code/TARGA.CPP": "2" * 40})
        self.assertEqual(calls, [("ls-tree", "-rz", SHA, "--", "src")])

    def test_header_dependencies_match_the_state_normalization(self):
        import compile_main
        with tempfile.TemporaryDirectory() as d:
            job = Path(d) / "batch-0"
            (job / "obj").mkdir(parents=True)
            receipt = job / "obj" / "a.obj.compile.json"
            receipt.write_text(json.dumps({"headers": {str(job / "include/A.h"): "x", "/opt/sdk/windows.h": "y"}}))
            got = compile_main.header_dependencies(receipt, job)
            other = Path(d) / "batch-8"
            (other / "obj").mkdir(parents=True)
            moved = other / "obj" / "a.obj.compile.json"
            moved.write_text(json.dumps({"headers": {str(other / "include/A.h"): "x", "/x/windows.h": "y"}}))
            self.assertEqual(compile_main.header_dependencies(moved, other), got)   # folder-independent
            self.assertEqual(got, compile_main.canonical_sha256([["include/A.h", "x"], ["sealed/windows.h", "y"]]))
            self.assertIsNone(compile_main.header_dependencies(job / "missing.json", job))

    def test_profile_and_the_compile_loop_record_every_field(self):
        import compile_main
        self.assertIsNone(compile_main.compile_profile({"tu": "a"}))
        a = compile_main.compile_profile({"flags": ["-O1"], "env": {}})
        self.assertEqual(a, compile_main.compile_profile({"flags": ["-O1"], "env": {}, "tu": "b", "source": "s"}))
        self.assertNotEqual(a, compile_main.compile_profile({"flags": ["-O2"], "env": {}}))
        text = (NIGHTLY / "compile_main.py").read_text()
        self.assertIn("keep.update(blob=blobs.get(tu), header_deps_sha256=deps, compile_profile=profiles.get(tu))",
                      text)
        self.assertLess(text.index("deps = header_dependencies("), text.index("shutil.rmtree(job"))
        self.assertIn("3,242 nightly files against 3,241 state", text)


# --------------------------------------------------------------------------------- PR-5: result, branch, alarms
def bound_result(d, forcers=True, odr=True, link=True, run="77", attempt="2"):
    """Run result.py's main over a compile run's publish inputs; returns (nightly.json, alarms, out folder)."""
    import link_census
    from unittest import mock
    root = Path(d)
    shards = root / "shards"
    write_shard(shards, 0, 1, ["a.cpp"])
    fd = root / "census"
    forcer_shards(fd)
    doc = forcer_doc(fd, run, attempt)
    data = (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()
    (root / "f.json").write_bytes(data)
    lj = {"objects": 1, "needed": 3, "missing": 1, "provided": 2, "duplicates": 0, "revision": SHA,
          "emission_forcers": link_census.forcer_binding(doc, data)}
    if link:
        (root / "link.json").write_text(json.dumps(lj))
    census = {"schema": "bfme2-odr-census/1", "revision": SHA, "files": 10, "definitions": 20,
              "collisions": [{"name": "ErrorCode", "kind": "enum", "definitions": 2, "files": []}]}
    (root / "odr.json").write_text(json.dumps(census))
    argv = ["result.py", str(shards), str(root / "none"), str(root / "out"), "--compile-job", "success",
            "--game-job", "skipped", "--game-live", "external", "--shards-expected", "1",
            "--link", str(root / "link.json")]
    if forcers:
        argv += ["--forcers", str(root / "f.json")]
    if odr:
        argv += ["--odr", str(root / "odr.json")]
    env = dict(os.environ, GITHUB_SHA=SHA, GITHUB_RUN_ID=run, GITHUB_RUN_ATTEMPT=attempt)
    env.pop("NIGHTLY_SHA", None)
    env.pop("NIGHTLY_RUN_ATTEMPT", None)
    env.pop("NIGHTLY_RUN_ID", None)
    with mock.patch.object(sys, "argv", argv), mock.patch.dict(os.environ, env, clear=True), \
            mock.patch("builtins.print"):
        result.main()
    out = root / "out"
    return json.loads((out / "nightly.json").read_text()), json.loads((out / "alarms.json").read_text()), out


class CensusResult(unittest.TestCase):
    def test_bound_files_are_published_with_the_night(self):
        with tempfile.TemporaryDirectory() as d:
            n, alarms_, out = bound_result(d)
            data = (out / "emission-forcers.json").read_bytes()
            ef = n["link_census"]["emission_forcers"]
            self.assertEqual(ef["file_sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual((ef["nightly_status"], json.loads(data)["nightly_status"]), (n["result"], n["result"]))
            self.assertEqual(n["odr_census"]["names"], ["ErrorCode"])
            self.assertEqual(n["odr_census"]["file_sha256"],
                             hashlib.sha256((out / "odr-census.json").read_bytes()).hexdigest())
            self.assertEqual(alarms_["nightly-census"]["failed"], False)
            summary = (out / "summary.md").read_text()
            self.assertIn("| Emission forcers | 0 redundant candidates, 1 held", summary)
            self.assertIn("| One-definition census | 1 names defined differently", summary)

    def test_seal_pass_with_a_failed_census_raises_the_census_alarm(self):
        for kwargs, why in (({"link": False}, "the link census did not measure"),
                            ({"forcers": False}, "expected the emission-forcer audit link_census.py wrote"),
                            ({"odr": False}, "expected this commit's ODR census")):
            with tempfile.TemporaryDirectory() as d:
                n, alarms_, out = bound_result(d, **kwargs)
                self.assertTrue(alarms_["nightly-census"]["failed"], kwargs)
                self.assertIn(why, alarms_["nightly-census"]["detail"])
                if "forcers" in kwargs or "link" in kwargs:
                    self.assertFalse((out / "emission-forcers.json").exists())
                    self.assertNotIn("emission_forcers", n.get("link_census") or {})
        self.assertIn("nightly-census", alarms.KINDS)
        sys.path.insert(0, str(REPO / "ci/alarms"))
        import alarm
        self.assertIn("nightly-census", alarm.KINDS)

    def test_another_attempts_forcer_file_is_never_published(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.dict(os.environ, {}, clear=False):
                n, alarms_, out = bound_result(d, attempt="2")
            # the same file presented by attempt 3 of the run: refused, never carried by commit alone
            bad = result.read_forcers(Path(d, "f.json"), dict(n["link_census"]["emission_forcers"], run_attempt="3",
                                                              file_sha256=hashlib.sha256(Path(d, "f.json").read_bytes()).hexdigest()))
            self.assertIsNone(bad[0])

    def test_fold_in_carries_forcers_only_for_the_same_run_and_attempt(self):
        with tempfile.TemporaryDirectory() as d:
            n, _, _ = bound_result(d, run="77", attempt="2")
        previous = dict(n, run_id="77")
        link = result.carried_link(previous, SHA, "77", "2")
        self.assertEqual(link["emission_forcers"]["file_sha256"], n["link_census"]["emission_forcers"]["file_sha256"])
        for run_id, attempt in (("77", "3"), ("78", "2"), (None, None)):
            link = result.carried_link(previous, SHA, run_id, attempt)
            self.assertNotIn("emission_forcers", link, (run_id, attempt))
            self.assertEqual(link["provided"], 2)                          # the linking figure itself stays
        self.assertIsNone(result.carried_link(previous, "b" * 40, "77", "2"))
        self.assertEqual(result.carried_odr(previous, SHA, "77"), n["odr_census"])
        self.assertIsNone(result.carried_odr(previous, SHA, "78"))

    def test_alarm_file_missing_raises_the_build_alarm(self):
        with tempfile.TemporaryDirectory() as d:
            got = alarms.read(Path(d, "missing.json"))
            self.assertTrue(got["nightly-build"]["failed"])
            Path(d, "bad.json").write_text("[1]")
            self.assertTrue(alarms.read(Path(d, "bad.json"))["nightly-build"]["failed"])


def nightly_branch(d, files):
    """A bare remote whose nightly branch holds `files` ({path: bytes})."""
    remote = Path(d) / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    env = dict(os.environ, GIT_INDEX_FILE=str(Path(d) / "seed-index"), GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@e",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@e")
    for path, data in files.items():
        blob = subprocess.run(["git", "--git-dir", str(remote), "hash-object", "-w", "--stdin"], input=data,
                              capture_output=True, check=True).stdout.decode().strip()
        subprocess.run(["git", "--git-dir", str(remote), "update-index", "--add", "--cacheinfo",
                        f"100644,{blob},{path}"], env=env, check=True)
    tree = subprocess.run(["git", "--git-dir", str(remote), "write-tree"], env=env, capture_output=True,
                          check=True).stdout.decode().strip()
    commit = subprocess.run(["git", "--git-dir", str(remote), "commit-tree", tree], input=b"seed\n", env=env,
                            capture_output=True, check=True).stdout.decode().strip()
    subprocess.run(["git", "--git-dir", str(remote), "update-ref", "refs/heads/nightly", commit], check=True)
    return remote


def branch_file(remote, path):
    r = subprocess.run(["git", "--git-dir", str(remote), "cat-file", "blob", f"nightly:{path}"], capture_output=True)
    return r.stdout if r.returncode == 0 else None


class BoundPublish(unittest.TestCase):
    def publish(self, remote, res):
        env = dict(os.environ, NIGHTLY_PUSH_TOKEN="t", GITHUB_REPOSITORY="o/r", NIGHTLY_PUSH_URL=str(remote))
        return subprocess.run([sys.executable, "-B", str(NIGHTLY / "publish_branch.py"), str(res)], env=env,
                              capture_output=True, text=True)

    def test_same_run_fold_in_keeps_the_file_and_anything_else_removes_it(self):
        with tempfile.TemporaryDirectory() as d:
            n, _, out = bound_result(d)
            remote = nightly_branch(d, {"latest.json": b"{}", "emission-forcers.json": b"stale prior day\n",
                                        "odr-census.json": b"stale\n"})
            r = self.publish(remote, out)                                  # the compile run: its own files
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(branch_file(remote, "emission-forcers.json"), (out / "emission-forcers.json").read_bytes())
            kept = branch_file(remote, "emission-forcers.json")
            # the fold-in of that very run and attempt: nightly.json carries the binding, no file -> kept
            fold = Path(d) / "fold"
            fold.mkdir()
            folded = dict(n, result="pass")
            (fold / "nightly.json").write_text(json.dumps(folded))
            (fold / "summary.md").write_text("s\n")
            self.assertEqual(self.publish(remote, fold).returncode, 0)
            self.assertEqual(branch_file(remote, "emission-forcers.json"), kept)
            self.assertIsNotNone(branch_file(remote, "odr-census.json"))
            # a fold-in of another attempt (binding dropped by result.py) or a failed night: removed
            for record in (dict(folded, link_census={k: v for k, v in n["link_census"].items()
                                                     if k != "emission_forcers"}, odr_census=None),
                           dict(folded, link_census=None, odr_census=None)):
                remote2 = nightly_branch(Path(d) / str(len(record)), {"emission-forcers.json": kept,
                                                                     "odr-census.json": b"x"})
                (fold / "nightly.json").write_text(json.dumps(record))
                self.assertEqual(self.publish(remote2, fold).returncode, 0)
                self.assertIsNone(branch_file(remote2, "emission-forcers.json"))
                self.assertIsNone(branch_file(remote2, "odr-census.json"))
            # a forcer file in RESULT_DIR that nightly.json does not name is refused
            (fold / "nightly.json").write_text(json.dumps(folded))
            (fold / "emission-forcers.json").write_bytes(b"forged\n")
            self.assertNotEqual(self.publish(remote, fold).returncode, 0)

    def test_a_retry_settles_the_bound_files_on_the_new_tip(self):
        import publish_branch
        with tempfile.TemporaryDirectory() as d:
            n, _, out = bound_result(d)
            remote = nightly_branch(d, {"emission-forcers.json": b"stale\n"})
            idx = dict(os.environ, GIT_INDEX_FILE=str(Path(d) / "idx"))
            tip = subprocess.run(["git", "--git-dir", str(remote), "rev-parse", "nightly"], capture_output=True,
                                 text=True, check=True).stdout.strip()
            subprocess.run(["git", "--git-dir", str(remote), "read-tree", tip], env=idx, check=True)
            files = {"latest.json": b"{}"}
            stale = dict(n, link_census=None, odr_census=None)
            self.assertEqual(publish_branch.settle_bound(remote, tip, files, stale, idx), [])
            listed = subprocess.run(["git", "--git-dir", str(remote), "ls-files"], env=idx, capture_output=True,
                                    text=True, check=True).stdout.split()
            self.assertNotIn("emission-forcers.json", listed)


class ProgressExport(unittest.TestCase):
    def test_only_the_named_forcer_file_reaches_the_card_inputs(self):
        sys.path.insert(0, str(REPO / "ci/progress"))
        sys.path.insert(0, str(REPO / "ci/state"))
        import branch
        import store
        with tempfile.TemporaryDirectory() as d:
            n, _, out = bound_result(d)
            good = (out / "emission-forcers.json").read_bytes()
            latest = json.dumps(n).encode()
            for case, (files, expect) in enumerate((({"latest.json": latest, "emission-forcers.json": good}, True),
                                  ({"latest.json": latest, "emission-forcers.json": good + b" "}, False),
                                  ({"latest.json": json.dumps(dict(n, link_census=None)).encode(),
                                    "emission-forcers.json": good}, False))):
                where = Path(d) / f"case{case}"
                where.mkdir()
                remote = nightly_branch(where, files)
                git = store.Git(remote, str(remote), "")
                tip = git.value("rev-parse", "nightly")
                target = where / "in"
                target.mkdir()
                branch.export_nightly(git, tip, target)
                self.assertEqual((target / "emission-forcers.json").is_file(), expect, files.keys())
                self.assertTrue((target / "nightly.json").is_file())


# ------------------------------------------------------------------------------------ PR-5: ODR census
class OdrCensus(unittest.TestCase):
    TREE = {
        "include/A.h": "#pragma once\nenum Code { ONE, TWO };\nclass Clean { int a; };\n"
                       "template <class T, typename U> class Box { T t; };\nnamespace ns { struct In { int x; }; }\n",
        "include/Draft/A2.h": "class Clean { int a; };  // an identical copy is no collision\n"
                              "namespace ns { struct In { float x; }; }\n",
        "src/a.cpp": "#include \"A.h\"\nenum Code { ONE };\nnamespace { struct Local { int q; }; }\n"
                     "void f() { struct Local { char c; }; class Clean { double d; }; }\n"
                     "class Fwd;\n#if 0\nclass Box { };\n#endif\ntypedef struct { int a; } Tag;\n",
        "src/b.cpp": "namespace { struct Local { long q; }; }\ntypedef struct { short a; } Tag;\n"
                     "class Outer { class Inner { int a; }; };\n",
        "src/c.cpp": "class Outer { class Inner { int b; }; };\nstruct X : public Clean { void g(enum Code c); };\n",
        "src/Code/Tools/tool.cpp": "class Clean { char z; };\n",
        "src/zlib-1.1.4/z.c": "struct Clean { int z; };\n",
    }

    def census(self, tree):
        import odr_census
        return odr_census.census({p: t for p, t in tree.items() if odr_census.in_scope(p)})

    def test_only_real_collisions_and_no_noise(self):
        names = {c["name"]: c for c in self.census(self.TREE)["collisions"]}
        self.assertEqual(sorted(names), ["Code", "Outer", "Outer::Inner", "Tag", "ns::In"])
        self.assertEqual([f[0] for f in names["Code"]["files"]], ["include/A.h", "src/a.cpp"])

    def test_diff_fails_only_on_new_or_grown_collisions(self):
        import odr_census
        base = dict(self.census(self.TREE), revision="b" * 40)
        same = dict(self.census(self.TREE), revision="c" * 40)
        d = odr_census.diff(base, same)
        self.assertEqual((d["new"], d["grown"], d["resolved"], len(d["unchanged"])), ([], [], [], 5))
        grown = dict(self.TREE, **{"src/d.cpp": "enum Code { THREE };\n"})
        d = odr_census.diff(base, dict(self.census(grown), revision="c" * 40))
        self.assertEqual([c["name"] for c in d["grown"]], ["Code"])
        added = dict(self.TREE, **{"src/e.cpp": "class Clean { int different; };\n"})
        d = odr_census.diff(base, dict(self.census(added), revision="c" * 40))
        self.assertEqual([c["name"] for c in d["new"]], ["Clean"])
        fixed = {k: v for k, v in self.TREE.items() if k != "src/c.cpp"}
        d = odr_census.diff(base, dict(self.census(fixed), revision="c" * 40))
        self.assertEqual((d["new"], d["resolved"]), ([], ["Outer", "Outer::Inner"]))

    def test_diff_command_between_two_commits(self):
        import odr_census
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@e", GIT_COMMITTER_NAME="t",
                       GIT_COMMITTER_EMAIL="t@e")
            subprocess.run(["git", "init", "-q", d], check=True)
            shas = []
            for tree in (self.TREE, dict(self.TREE, **{"src/e.cpp": "class Clean { int different; };\n"})):
                for path, text in tree.items():
                    Path(d, path).parent.mkdir(parents=True, exist_ok=True)
                    Path(d, path).write_text(text)
                subprocess.run(["git", "-C", d, "add", "-A"], check=True)
                subprocess.run(["git", "-C", d, "commit", "-qm", "x"], env=env, check=True)
                shas.append(subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True, text=True,
                                           check=True).stdout.strip())
            cwd = os.getcwd()
            os.chdir(d)
            try:
                from unittest import mock
                with mock.patch("builtins.print"):
                    self.assertEqual(odr_census.main(["diff", shas[0], shas[0]]), 0)
                    self.assertEqual(odr_census.main(["diff", shas[0], shas[1], "--out", "diff.json"]), 1)
                    self.assertEqual(odr_census.main(["tree", shas[1], "--out", "tree.json"]), 0)
                self.assertEqual([c["name"] for c in json.loads(Path("diff.json").read_text())["new"]], ["Clean"])
                self.assertEqual(json.loads(Path("tree.json").read_text())["revision"], shas[1])
            finally:
                os.chdir(cwd)

    def test_the_three_live_collisions_on_head(self):
        import odr_census
        r = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--verify", "HEAD"], capture_output=True, text=True)
        if r.returncode:
            self.skipTest("no Git checkout beside the package")
        cwd = os.getcwd()
        os.chdir(REPO)
        try:
            res = odr_census.measure("HEAD")
        finally:
            os.chdir(cwd)
        names = {c["name"]: sorted({f[0] for f in c["files"]}) for c in res["collisions"]}
        expected = {
            "ErrorCode": ["include/Common/Errors.h", "src/Code/GameEngine/Source/Common/INI/inihelp.cpp",
                          "src/Code/GameEngine/Source/GameClient/InGameUI.cpp",
                          "src/Code/GameEngine/Source/GameLogic/ScriptEngine/Scripts.cpp"],
            "Rva005EE816": ["include/Draft/Rva005D9CD5.h", "include/GameLogic/AISpellBookPower.h"],
            "W3DRadarResetSurface": ["include/GameClient/W3DRadar.h", "include/WW3D2/W3DRadarResetSurface.h"],
        }
        # PR-2a..c unify these; each unification removes its row here, and zero new collisions may appear.
        self.assertLessEqual(set(names), set(expected))
        for sym, files in names.items():
            self.assertEqual(files, expected[sym])
        self.assertGreater(res["definitions"], 5000)


# ----------------------------------------------------------------------------- PR-5: seals and the workflows
SEALED_RUNTIME = ("odr_census.py", "coff_audit.py", "publish_branch.py", "tests/test_nightly.py",
                  "../../tools/local_check/setup_toolchain.py", "../../tools/local_check/verify_toolchain.py")


def manifest(path):
    rows = {}
    for line in Path(path).read_text().splitlines():
        digest, name = line.split("  ", 1)
        rows[name] = digest
    return rows


class Seals(unittest.TestCase):
    def test_manifests_list_every_runtime_file_with_its_digest(self):
        rows = manifest(NIGHTLY / "files.sha256")
        for name in SEALED_RUNTIME:
            self.assertIn(name, rows)
        for name, digest in rows.items():
            self.assertRegex(digest, r"\A[0-9a-f]{64}\Z")
            self.assertEqual(hashlib.sha256((NIGHTLY / name).read_bytes()).hexdigest(), digest, name)
        for bundle, names in ((REPO / "ci/alarms/bundle.sha256", ("alarm.py",)),
                              (REPO / "ci/progress/bundle.sha256", ("branch.py",))):
            rows = manifest(bundle)
            for name in names:
                self.assertEqual(hashlib.sha256((bundle.parent / name).read_bytes()).hexdigest(), rows[name])
            self.assertNotIn(b"\r", bundle.read_bytes())

    def test_reachable_imports_are_sealed_and_stdlib(self):
        import ast
        rows = manifest(NIGHTLY / "files.sha256")
        local = {Path(n).stem: n for n in rows if n.endswith(".py") and "/" not in n}
        local.update({Path(n).stem: n for n in rows if n.startswith("planner/")})
        local.update({"setup_toolchain": "../../tools/local_check/setup_toolchain.py",
                      "verify_toolchain": "../../tools/local_check/verify_toolchain.py"})
        stdlib = set(getattr(sys, "stdlib_module_names", ()))
        # the workflow and local.py run setup_toolchain.py as a program; it imports verify_toolchain.py
        pending = ["link_census.py", "result.py", "publish_branch.py", "alarms.py", "odr_census.py", "coff_audit.py",
                   "compile_main.py", "local.py", "../../tools/local_check/setup_toolchain.py"]
        seen = set()
        while pending:
            name = pending.pop()
            if name in seen:
                continue
            seen.add(name)
            tree = ast.parse((NIGHTLY / name).read_text())
            for node in ast.walk(tree):
                mods = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                    [node.module] if isinstance(node, ast.ImportFrom) and node.module and not node.level else []
                for mod in mods:
                    top = mod.split(".")[0]
                    if top in local:
                        pending.append(local[top])
                    elif name == "../../tools/local_check/setup_toolchain.py" and top == "backends":
                        continue                            # only on Windows with WSL; checked below
                    elif name != "compile_main.py" and not name.startswith("planner/"):
                        # the compile shard imports the sealed check engine; the vendored planner (sealed here,
                        # never edited) runs inside the judge's environment
                        self.assertIn(top, stdlib, f"{name} imports {mod}")
        for name in ("odr_census.py", "coff_audit.py", "../../tools/local_check/verify_toolchain.py"):
            self.assertIn(name, seen)
        self.assertIn('str(REPO / "tools/local_check/setup_toolchain.py")', (NIGHTLY / "local.py").read_text())
        setup = (NIGHTLY / "../../tools/local_check/setup_toolchain.py").read_text()
        guard = setup.index('wsl = which("wsl.exe") or which("wsl")')
        self.assertLess(guard, setup.index("if not (wsl and source.is_file()):"))
        self.assertLess(setup.index("if not (wsl and source.is_file()):"), setup.index("import backends"))
        self.assertEqual(setup.count("import backends"), 1)


class Expression:
    """The subset of GitHub's expression language the nightly workflow uses, with its implicit success()."""
    TOKEN = re.compile(r"\s*(?:(?P<op>&&|\|\||==|!=|!|\(|\)|,)|'(?P<str>(?:[^']|'')*)'|(?P<num>\d+)|"
                       r"(?P<id>[A-Za-z_][\w-]*(?:\.[A-Za-z_][\w-]*)*))")

    def __init__(self, text, context, ok):
        self.toks = [(m.lastgroup, m.group(m.lastgroup)) for m in self.TOKEN.finditer(text)
                     if m.lastgroup and m.group().strip()]
        self.i, self.context, self.ok = 0, context, ok
        self.status = any(k == "id" and v in ("always", "success", "failure", "cancelled") for k, v in self.toks)

    def value(self):
        v = self.disjunction()
        return v if self.status else (self.ok and self.truth(v))

    @staticmethod
    def truth(v):
        return bool(v) and v != 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else (None, None)

    def take(self):
        self.i += 1
        return self.toks[self.i - 1]

    def disjunction(self):
        v = self.conjunction()
        while self.peek() == ("op", "||"):
            self.take()
            w = self.conjunction()
            v = v if self.truth(v) else w
        return v

    def conjunction(self):
        v = self.unary()
        while self.peek() == ("op", "&&"):
            self.take()
            w = self.unary()
            v = w if self.truth(v) else v
        return v

    def unary(self):
        if self.peek() == ("op", "!"):
            self.take()
            return not self.truth(self.unary())
        return self.comparison()

    def comparison(self):
        v = self.primary()
        if self.peek() in (("op", "=="), ("op", "!=")):
            _, op = self.take()
            w = self.primary()
            same = str(v).lower() == str(w).lower()
            return same if op == "==" else not same
        return v

    def primary(self):
        kind, tok = self.take()
        if kind == "op" and tok == "(":
            v = self.disjunction()
            self.take()
            return v
        if kind == "str":
            return tok.replace("''", "'")
        if kind == "num":
            return int(tok)
        if self.peek() == ("op", "("):
            self.take()
            while self.peek() != ("op", ")"):
                self.take()
            self.take()
            return {"always": True, "success": self.ok, "failure": not self.ok, "cancelled": False}.get(tok, "")
        node = self.context
        for part in tok.split("."):
            node = node.get(part, "") if isinstance(node, dict) else ""
        return node


def substitute(text, context, ok=True):
    return re.sub(r"\$\{\{(.*?)\}\}", lambda m: str(Expression(m.group(1), context, ok).disjunction()), text)


PY_STUB = """#!/bin/bash
echo "python3 $*" >> "$STUB_LOG"
case "$*" in
  *select_shards.py*) prev=""; for a in "$@"; do [ "$prev" = --dst ] && mkdir -p "$a"; prev="$a"; done
    exit "${SELECT_RC:-0}" ;;
  *link_census.py*) exit "${CENSUS_RC:-0}" ;;
  *odr_census.py*) exit "${ODR_RC:-0}" ;;
  *"hybrid_link.py report"*) mkdir -p "$(dirname "$4")"; : > "$4"; exit 0 ;;
  *fold_in.py*)
    mkdir -p "$3"
    [ -n "${FOLD_FRESH:-}" ] && echo "fresh=$FOLD_FRESH" >> "$GITHUB_OUTPUT"
    [ "${FOLD_FRESH:-}" != true ] && echo '{}' > "$3/alarms.json"
    exit "${FOLD_RC:-0}" ;;
  *result.py*) mkdir -p "$5"; echo '{}' > "$5/alarms.json"; echo '{"result": "partial"}' > "$5/nightly.json"
    echo s > "$5/summary.md"; exit "${RESULT_RC:-0}" ;;
  *"-c "*) echo partial; exit 0 ;;
esac
exit 0
"""


@unittest.skipIf(os.name == "nt" or not os.path.exists("/bin/bash"), "needs bash, as the runner has")
class SealedJobs(unittest.TestCase):
    """Each nightly job run step by step the way the runner does (its `if:` conditions, `bash -eo pipefail`, step
    outcomes and outputs), every program but the shell tools and sha256sum replaced by a logging stub, over a copy
    of the sealed files: a broken seal runs no Python at all."""

    def setUp(self):
        import shutil
        import yaml
        wf = REPO / ".github/workflows/nightly.yml"
        if not wf.exists():
            self.skipTest("workflow not beside the package")
        self.jobs = yaml.safe_load(wf.read_text())["jobs"]
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.tree = self.root / "tree"
        shutil.copytree(NIGHTLY, self.tree / "ci/nightly", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(REPO / "ci/alarms", self.tree / "ci/alarms", ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("setup_toolchain.py", "verify_toolchain.py"):
            (self.tree / "tools/local_check").mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / "tools/local_check" / name, self.tree / "tools/local_check" / name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        stubs = dict(STUBS, python3=PY_STUB, curl='#!/bin/bash\nexit 1\n')
        for name, text in stubs.items():
            (self.bin / name).write_text(text)
            os.chmod(self.bin / name, 0o755)

    def tearDown(self):
        self.tmp.cleanup()

    def run_job(self, name, **env):
        """Returns ({step id or name: outcome}, the stub call log)."""
        job = self.jobs[name]
        temp = self.root / "runner"
        temp.mkdir(exist_ok=True)
        log = self.root / "calls.log"
        log.write_text("")
        context = {"github": {"sha": SHA, "run_attempt": "1", "run_id": "9", "repository": "o/r",
                              "server_url": "https://x", "token": "t"},
                   "runner": {"temp": str(temp)}, "vars": {}, "secrets": {}, "inputs": {}, "steps": {},
                   "matrix": {}, "needs": {}}
        ok, outcomes = True, {}
        for step in job["steps"]:
            cond = step.get("if", "success()")
            run_it = Expression(str(cond), context, ok).value() if cond is not True else ok
            key = step.get("id") or step["name"]
            if not run_it:
                outcomes[key] = "skipped"
                context["steps"][key] = {"outcome": "skipped", "outputs": {}}
                continue
            outputs = {}
            if "uses" in step:
                outcome = "success"
                where = (step.get("with") or {}).get("path")
                if "download-artifact" in step["uses"] and where:
                    Path(substitute(str(where), context, ok)).mkdir(parents=True, exist_ok=True)
            else:
                out_file = self.root / "output"
                out_file.write_text("")
                full = {"PATH": f"{self.bin}:/usr/bin:/bin", "RUNNER_TEMP": str(temp), "SHARDS": "2",
                        "GITHUB_SHA": SHA, "GITHUB_OUTPUT": str(out_file), "GITHUB_STEP_SUMMARY": str(self.root / "s"),
                        "GITHUB_API_URL": "https://api.invalid", "GITHUB_REPOSITORY": "o/r", "GITHUB_RUN_ID": "9",
                        "STUB_LOG": str(log), "HOME": str(temp), **env}
                for k, v in (step.get("env") or {}).items():
                    full[k] = substitute(str(v), context, ok)
                script = self.root / "step.sh"
                script.write_text(substitute(step["run"], context, ok))
                done = subprocess.run(["/bin/bash", "--noprofile", "--norc", "-eo", "pipefail", str(script)],
                                      capture_output=True, text=True, env=full, cwd=self.tree, timeout=60)
                outcome = "success" if done.returncode == 0 else "failure"
                for line in out_file.read_text().splitlines():
                    if "=" in line:
                        k, v = line.split("=", 1)
                        outputs[k] = v
            outcomes[key] = outcome
            context["steps"][key] = {"outcome": outcome, "outputs": outputs}
            if outcome == "failure" and not step.get("continue-on-error"):
                ok = False
        return outcomes, [c for c in log.read_text().splitlines() if c.startswith("python3")]

    def reset(self):
        self.tearDown()
        self.setUp()

    def tamper(self, path, data=b"tampered\n"):
        if data is None:
            (self.tree / path).unlink()
        else:
            (self.tree / path).write_bytes(data)

    def test_publish_runs_no_python_on_a_broken_seal(self):
        for path in ("ci/nightly/result.py", "ci/nightly/coff_audit.py", "ci/alarms/alarm.py", "ci/nightly/odr_census.py"):
            self.reset()
            self.tamper(path)
            outcomes, calls = self.run_job("publish")
            self.assertEqual((outcomes["seal"], calls), ("failure", []), path)
            self.assertEqual(outcomes["Raise or clear the nightly alarms"], "skipped")

    def test_publish_raises_alarms_when_the_census_fails_after_a_good_seal(self):
        outcomes, calls = self.run_job("publish", CENSUS_RC="1", RESULT_RC="1")
        self.assertEqual(outcomes["seal"], "success")
        self.assertEqual(outcomes["Write nightly.json and the summary"], "failure")
        self.assertEqual(outcomes["Raise or clear the nightly alarms"], "success")
        self.assertTrue(any("ci/nightly/alarms.py" in c for c in calls))
        self.assertLess(next(i for i, c in enumerate(calls) if "link_census.py" in c),
                        next(i for i, c in enumerate(calls) if "alarms.py" in c))
        census = next(c for c in calls if "link_census.py" in c)
        self.assertIn("--baseline baseline/game.dat --forcers-out", census)
        self.assertTrue(any("odr_census.py tree " + SHA in c for c in calls))

    def test_hybrid_link_runs_no_python_without_both_toolchain_seals(self):
        for path, data in (("tools/local_check/setup_toolchain.py", None),
                           ("tools/local_check/verify_toolchain.py", b"# changed\n"),
                           ("tools/local_check/setup_toolchain.py", b"# changed\n"),
                           ("tools/local_check/verify_toolchain.py", None),
                           ("ci/nightly/hybrid_link.py", b"x\n")):
            self.reset()
            self.tamper(path, data)
            outcomes, calls = self.run_job("hybrid-link", SELECT_RC="1")
            self.assertEqual((outcomes["verify"], calls), ("failure", []), path)
            self.assertEqual(outcomes["Record that nothing was measured when no record was written"], "skipped")
        self.reset()
        outcomes, calls = self.run_job("hybrid-link", SELECT_RC="1")   # sealed: the fallback record is written
        self.assertEqual(outcomes["Record that nothing was measured when no record was written"], "success")
        self.assertTrue(any("hybrid_link.py report" in c and "stopped early" in c for c in calls), calls)

    def test_fold_in_runs_no_python_on_a_broken_seal(self):
        for path in ("ci/nightly/fold_in.py", "ci/alarms/bundle.sha256", "ci/nightly/files.sha256"):
            self.reset()
            self.tamper(path)
            outcomes, calls = self.run_job("fold-in", FOLD_FRESH="false")
            self.assertEqual((outcomes["seal"], calls), ("failure", []), path)
            for step in ("Raise or clear the nightly alarms", "Raise the alarm when no fresh game result arrived"):
                self.assertEqual(outcomes[step], "skipped")
        self.reset()
        outcomes, calls = self.run_job("fold-in", FOLD_FRESH="false", FOLD_RC="1")   # seal good, fold step broke
        self.assertEqual(outcomes["Raise the alarm when no fresh game result arrived"], "failure")
        self.assertTrue(any("ci/nightly/alarms.py" in c for c in calls), calls)
        outcomes, calls = self.run_job("fold-in", FOLD_FRESH="true", RESULT_RC="1")
        self.assertEqual(outcomes["Raise or clear the nightly alarms"], "success")
        self.assertTrue(any("ci/nightly/alarms.py" in c for c in calls), calls)

    def test_every_python_step_waits_for_the_seal(self):
        for name, seal in (("publish", "seal"), ("fold-in", "seal"), ("hybrid-link", "verify")):
            steps = self.jobs[name]["steps"]
            first = next(i for i, s in enumerate(steps) if s.get("id") == seal)
            for i, step in enumerate(steps):
                if "python3" not in step.get("run", ""):
                    continue
                self.assertGreater(i, first, (name, step["name"]))
                cond = str(step.get("if", ""))
                if "always()" in cond:
                    self.assertIn(f"steps.{seal}.outcome == 'success'", cond, (name, step["name"]))


class CiTestsWorkflow(unittest.TestCase):
    def test_odr_census_job_on_main_pushes(self):
        import yaml
        wf = REPO / ".github/workflows/ci-tests.yml"
        if not wf.exists():
            self.skipTest("workflow not beside the package")
        doc = yaml.safe_load(wf.read_text())
        on = doc.get("on", doc.get(True))
        self.assertIn("src/**", on["push"]["paths"])
        self.assertIn("include/**", on["push"]["paths"])
        self.assertNotIn("src/**", on["pull_request"]["paths"])
        jobs = doc["jobs"]
        self.assertEqual(jobs["odr-census"]["needs"], ["classify"])
        self.assertIn("needs.classify.outputs.odr != 'false'", jobs["odr-census"]["if"])
        self.assertIn("needs.classify.outputs.units != 'false'", jobs["unit-tests"]["if"])
        run = "\n".join(s.get("run", "") for s in jobs["odr-census"]["steps"])
        self.assertIn('python3 -B ci/nightly/odr_census.py diff "$base" "$GITHUB_SHA"', run)
        self.assertIn("sha256sum -c --quiet files.sha256", run)
        classify = "\n".join(s.get("run", "") for s in jobs["classify"]["steps"])
        self.assertIn("every job runs", classify)


if __name__ == "__main__":
    unittest.main()
