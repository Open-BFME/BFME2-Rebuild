"""Exercise nightly ledger reuse through the managed check's real staging and pin functions."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import compile_main as nightly  # noqa: E402
import measure  # noqa: E402

SHA = "a" * 40
NAME = "config/map.json"


class Blobs:
    def __init__(self, path, *, initialize=False):
        self.path = path
        self.reads = []
        if initialize:
            (path / "objects/info").mkdir(parents=True)

    def value(self, verb, flag, key):
        assert (verb, flag) == ("cat-file", "-s")
        return str(len(key))

    def run(self, *args, **options):
        if args == ("update-ref", "refs/heads/main", SHA):
            return
        assert args[:2] == ("cat-file", "blob")
        self.reads.append(args[2])
        return SimpleNamespace(stdout=args[2].encode(), returncode=0)


class NightlyConfig(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)
        self.git = nightly.shard_repository(Blobs, self.work / "source.git", SHA, measure.CONFIG)

    def test_copies_are_private(self):
        first, second = self.work / "first", self.work / "second"
        measure.data_entry(self.git, SHA, NAME, first)
        (first / NAME).write_bytes(b"changed")
        measure.data_entry(self.git, SHA, NAME, second)
        self.assertEqual((second / NAME).read_bytes(), f"{SHA}:{NAME}".encode())
        self.assertEqual((first / NAME).read_bytes(), b"changed")
        self.assertEqual(self.git.reads, [f"{SHA}:{NAME}"])

    def test_only_full_default_requests_in_this_shard_are_reused(self):
        other = nightly.shard_repository(Blobs, self.work / "other.git", SHA, measure.CONFIG)
        for _ in range(2):
            measure.data_entry(self.git, SHA, NAME, self.work)
            measure.data_entry(self.git, "b" * 40, NAME, self.work)
            self.git.run("cat-file", "blob", f"{SHA}:{NAME}", check=False)
            for name in ("expected/foo.cpp.json", "src/foo.cpp", "config/asm_allowlist.json"):
                measure.data_entry(self.git, SHA, name, self.work)
        measure.data_entry(other, SHA, NAME, self.work)
        self.assertEqual(other.reads, [f"{SHA}:{NAME}"])
        self.assertEqual(self.git.reads.count(f"{SHA}:{NAME}"), 3)
        self.assertEqual(len(self.git.reads), 11)

    def test_caps_apply_on_fill_and_on_hit(self):
        with patch.object(self.git, "value", return_value=str(128 * 1024**2 + 1)):
            with self.assertRaisesRegex(ValueError, "exceeds its cap"):
                measure.data_entry(self.git, SHA, NAME, self.work)
        self.assertFalse(self.git.reads)
        measure.data_entry(self.git, SHA, NAME, self.work)
        with self.assertRaisesRegex(ValueError, "exceeds its cap"):
            measure.data_entry(self.git, SHA, NAME, self.work, max_size=1)

    def test_failed_reads_and_oversize_blobs_are_not_saved(self):
        with patch.object(Blobs, "run", side_effect=ValueError("bad blob")):
            with self.assertRaisesRegex(ValueError, "bad blob"):
                measure.data_entry(self.git, SHA, NAME, self.work)
        self.git.remaining = 1
        for _ in range(2):
            measure.data_entry(self.git, SHA, NAME, self.work)
        self.assertEqual(len(self.git.reads), 2)
        self.assertFalse(self.git.blobs)

    def test_result_mutations_are_private(self):
        key = f"{SHA}:{NAME}"
        for _ in range(3):
            result = self.git.run("cat-file", "blob", key)
            self.assertEqual(result.stdout, key.encode())
            result.stdout = b"mutated"
        self.assertEqual(self.git.reads, [key])

    def test_compile_loop_stages_each_ledger_once_per_shard(self):
        files = [f"src/file{i:02d}.cpp" for i in range(2 * nightly.BATCH + 1)]
        checkout = Blobs(self.work / "checkout", initialize=True)
        state = dict(sha=SHA, PIN={}, Git=Blobs, audit=lambda pin: {}, checkout=checkout,
                     built={}, baseline=None, config=measure.CONFIG, protected_judge=lambda *args: SimpleNamespace(),
                     native_commands=lambda *args: [{"tu": tu} for tu in files])
        calls = []

        def batch(git, judge, side, plan, tools, job, *, timing):
            calls.append(git)
            for name in measure.CONFIG:
                key = "config/" + name
                measure.data_entry(git, SHA, key, job)
                self.assertEqual((job / key).read_bytes(), f"{SHA}:{key}".encode())
            return {tu: {"error": "fixture"} for tu in plan["request_paths"]}

        out = self.work / "out"
        with patch.object(nightly, "prepare", return_value=dict(state, measure_batch=batch)):
            counts, seconds = nightly.compile_files(files, out, "fixture")
        self.assertEqual(len(seconds), 3)
        self.assertEqual(calls, [calls[0]] * 3)
        self.assertEqual(calls[0].reads, [f"{SHA}:config/{name}" for name in measure.CONFIG])
        self.assertEqual(counts["compile_errors"], len(files))
        self.assertEqual([json.loads(line)["tu"] for line in (out / "judge.jsonl").read_text().splitlines()], files)
