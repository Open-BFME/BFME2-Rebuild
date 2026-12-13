"""Stage both protected sides using the actual Git reader and hosted ledger checks."""
from collections import Counter
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_merge_queue import Git, commit_queue, make_repo

import base_cache
import compare
import config_reads
from gitrepo import GitFailure
import measure
import wide


class CountingGit(Git):
    def __init__(self, *args, **options):
        self.reads = Counter()
        super().__init__(*args, **options)

    def run(self, *args, **options):
        if args[0] == "cat-file":
            self.reads[args[1:]] += 1
        return super().run(*args, **options)


class PairedLedgerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.files = {f"config/{name}": name.encode() for name in (*measure.CONFIG, "asm_allowlist.json")}
        self.files.update({"expected/f.cpp.json": b"{}", "src/f.cpp": b"int f();"})
        work, self.remote, self.base = make_repo(self.root, self.files)
        self.head = commit_queue(work, self.remote, {"config/map.json": b"different"})
        self.git = self.build(compare.shard_repository, "one", self.base)

    def build(self, factory, path, base):
        git = factory(CountingGit, self.root / path, base)
        (git.path / "objects/info/alternates").write_text(str(self.remote / "objects") + "\n")
        git.run("update-ref", "refs/heads/main", self.base)
        return git

    def test_both_routes_preserve_files_and_size_checks(self):
        for git in (self.git, self.build(wide.shard_repository, "two", self.base)):
            with compare._with_asm_allowance(git, self.base):
                self.assertIn("asm_allowlist.json", measure.CONFIG)
                for side, stage in (("base", base_cache.data_entry), ("head", measure.data_entry)):
                    job = self.root / "jobs" / git.path.name / side
                    for name, content in self.files.items():
                        stage(git, self.base, name, job)
                        self.assertEqual((job / name).read_bytes(), content)
                        (job / name).write_bytes(b"mutated in one stage")
            for name in self.files:
                key = f"{self.base}:{name}"
                self.assertEqual(git.reads["-s", key], 2)
                expected = 1 if name in {f"config/{f}" for f in measure.CONFIG} else 2
                self.assertEqual(git.reads["blob", key], expected, name)
            with self.assertRaisesRegex(ValueError, "cap"):
                measure.data_entry(git, self.base, "config/map.json", self.root, max_size=1)

    def test_release_stops_reuse_and_frees_entries(self):
        key = f"{self.base}:config/map.json"
        self.git.run("cat-file", "blob", key)
        self.assertIn(key, self.git.blobs)
        self.git.release_ledgers()
        for _ in range(2):
            self.git.run("cat-file", "blob", key)
        self.assertFalse(self.git.blobs)
        self.assertEqual(self.git.reads["blob", key], 3)

    def test_other_commit_or_moving_ref_is_always_read_fresh(self):
        git = self.build(compare.shard_repository, "symbolic", "main")
        for sha, expected in ((self.base, b"map.json"), (self.head, b"different")):
            git.run("update-ref", "refs/heads/main", sha)
            self.assertEqual(git.run("cat-file", "blob", "main:config/map.json").stdout, expected)
            self.assertEqual(self.git.run("cat-file", "blob", f"{sha}:config/map.json").stdout, expected)
        self.assertFalse(git.blobs)
        self.assertEqual(set(self.git.blobs), {f"{self.base}:config/map.json"})

    def test_budget_is_shared_across_names_and_never_truncates(self):
        with patch.object(config_reads, "MAX_BYTES", len(b"map.json")):
            git = self.build(wide.shard_repository, "small", self.base)
        for _ in range(2):
            for name in ("map.json", "symbols.json"):
                data = git.run("cat-file", "blob", f"{self.base}:config/{name}").stdout
                self.assertEqual(data, name.encode())
        self.assertEqual(git.remaining, 0)
        self.assertEqual(git.reads["blob", f"{self.base}:config/symbols.json"], 2)

    def test_missing_blob_does_not_populate_cache(self):
        git = self.build(compare.shard_repository, "missing", "e" * 40)
        key = "e" * 40 + ":config/map.json"
        for _ in range(2):
            with self.assertRaises(GitFailure):
                git.run("cat-file", "blob", key)
        self.assertEqual(git.reads["blob", key], 2)
        self.assertFalse(git.blobs)
