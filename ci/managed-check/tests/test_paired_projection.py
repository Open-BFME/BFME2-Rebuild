"""Paired planning, compile preparation and the progress census share exact Git inputs."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_merge_queue import Git, commit_queue, make_repo

import base_cache
import compare
import measure
import pool_compare
from header_definitions import global_class_defs
from pool_protocol import ProtocolError


class PairedProjectionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.files = {"src/Foo.cpp": '#include "Foo.h"\nint f() { return 1; }\n',
                      "include/Foo.h": "class Foo {};\n", "include/Extra.inc": "int extra;\n"}
        work, repo, self.base = make_repo(self.root, self.files)
        self.head = commit_queue(work, repo, {"src/Foo.cpp": self.files["src/Foo.cpp"].replace("1", "2")})
        self.git = Git(repo)
        self.judge = SimpleNamespace(effective_source=lambda path, text: text,
                                     compile_settings=lambda text: (["-O1"], {}, ()),
                                     compiler_base=lambda text: ["-c"],
                                     compilation_contract=lambda flags, env, base: "")

    def test_one_archive_per_revision_for_narrow_and_wide(self):
        sides = {"base": self.base, "head": self.head}
        paths = ["src/Foo.cpp"]
        expected = {side: compare.native_commands(self.git, self.judge, rev, paths, {})
                    for side, rev in sides.items()}
        self.assertNotEqual(expected["base"][0]["source"], expected["head"][0]["source"])
        for narrow in (True, False):
            with self.subTest(narrow=narrow), patch.object(self.git, "run", wraps=self.git.run) as run:
                with compare.memoized_projection(keep_archives=narrow) as archives:
                    commands = {side: compare.native_commands(self.git, self.judge, rev, paths, {})
                                for side, rev in sides.items()}
                    self.assertEqual(commands, expected)
                    plan = dict(historical_base=self.base, historical_head=self.head,
                                request_paths=paths, changed_paths=paths, compile=commands)
                    cached_base = base_cache.projection(self.git, self.base)
                    for side in sides:
                        prepared = measure.prepare_compile_side(self.git, side, plan)
                        if side == "base":
                            self.assertIs(prepared[0], cached_base[0])
                        self.assertIs(measure.prepare_compile_side(self.git, side, plan)[3], prepared[3])
                    commands["head"][0]["source"] = commands["base"][0]["source"]
                    with self.assertRaisesRegex(ValueError, "TU source differs"):
                        measure.prepare_compile_side(self.git, "head", plan)
                if narrow:
                    for rev in sides.values():
                        headers = compare._LazyRealHeaders(self.git, rev, global_class_defs, archives=archives)
                        self.assertEqual(set(headers.includes), {"src/Foo.cpp", "include/Foo.h"})
                        self.assertTrue(headers.ready("src/Foo.cpp", "?bar@Foo@@QAEXXZ"))
                    self.assertEqual(archives, {})
                else:
                    self.assertIsNone(archives)
                self.assertEqual([c.args[2] for c in run.call_args_list if c.args[0] == "archive"],
                                 [self.base, self.head])

    def test_repository_attributes_and_moving_refs_are_not_interchangeable(self):
        other = self.root / "other"
        other.mkdir()
        _, repo, same = make_repo(other, self.files)
        self.assertEqual(same, self.base)
        attrs = "include/Foo.h export-ignore\n"
        (repo / "info").mkdir(exist_ok=True)
        (self.git.path / "info").mkdir(exist_ok=True)
        (repo / "info/attributes").write_text(attrs)
        with compare.memoized_projection(keep_archives=True) as archives:
            original = measure.projection(self.git, self.base)
            self.assertIn("include/Foo.h", original[0])
            self.assertNotIn("include/Foo.h", measure.projection(Git(repo), same)[0])
            before = measure.projection(self.git, "refs/heads/main")
            self.git.run("update-ref", "refs/heads/main", self.head)
            after = measure.projection(self.git, "refs/heads/main")
            self.assertNotEqual(before, after)
            (self.git.path / "info/attributes").write_text(attrs)
            headers = compare._LazyRealHeaders(self.git, self.base, global_class_defs, archives=archives)
            self.assertNotIn("include/Foo.h", headers.includes)
            self.assertNotIn("include/Foo.h", measure.projection(self.git, self.base)[0])

    def test_census_receives_the_original_archive_even_when_compiler_filter_differs(self):
        source_path = pool_compare.source_path
        with compare.memoized_projection(keep_archives=True) as archives, \
             patch.object(pool_compare, "source_path", lambda path: path != "include/Foo.h" and source_path(path)):
            sources, _ = measure.projection(self.git, self.base)
            self.assertNotIn("include/Foo.h", sources)
        with patch.object(self.git, "run", side_effect=AssertionError("unexpected second archive")):
            headers = compare._LazyRealHeaders(self.git, self.base, global_class_defs, archives=archives)
            self.assertIn("include/Foo.h", headers.includes)

    def test_failed_projection_cannot_seed_either_cache_or_skip_the_census_limit(self):
        with compare.memoized_projection(keep_archives=True) as archives:
            with patch.object(pool_compare, "MAX_FILE", 1), self.assertRaisesRegex(ProtocolError, "unsupported entry"):
                measure.projection(self.git, self.base)
            self.assertEqual(archives, {})
            self.assertIn("src/Foo.cpp", measure.projection(self.git, self.base)[0])
        with patch.object(compare, "_FI_MAX_ARCHIVE", 1), self.assertRaisesRegex(ValueError, "census limit"):
            compare._LazyRealHeaders(self.git, self.base, global_class_defs, archives=archives)

    def test_nonstandard_archive_call_does_not_seed_reuse(self):
        def custom_projection(git, rev):
            return pool_compare.projection(SimpleNamespace(run=lambda *args: git.run(*args, env={})), rev)

        with patch.object(measure, "projection", custom_projection), \
             patch.object(self.git, "run", wraps=self.git.run) as run, \
             compare.memoized_projection(keep_archives=True) as archives:
            measure.projection(self.git, self.base)
            measure.projection(self.git, self.base)
            self.assertEqual(run.call_count, 2)
            self.assertEqual(archives, {})


if __name__ == "__main__":
    unittest.main()
