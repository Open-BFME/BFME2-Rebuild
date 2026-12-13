"""Ordered, bounded Git reads for cold source and header planning."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_merge_queue import Git, commit_queue, intake, make_repo


class IntakeBatchTests(unittest.TestCase):
    def test_both_trees_share_sizes_and_read_distinct_blobs_in_batches(self):
        files = {"include/X.h": "int x;", "include/Wrap.h": '#include "X.h"\n',
                 "src/a.cpp": '#include "Wrap.h"\n', "src/b.cpp": "int b;",
                 "src/alias.c": "int b;", "src/large.c": " " * 70000 + '#include "X.h"\n'}
        with tempfile.TemporaryDirectory() as td, patch.object(intake, "_BLOB_BATCH", 2):
            work, remote, base = make_repo(Path(td), files)
            head = commit_queue(work, remote, {"src/a.cpp": "int b;", "src/b.cpp": '#include "X.h"\n',
                                               "include/X.h": "int changed;"})
            git = Git(remote)
            new_oid = git.value("rev-parse", f"{head}:include/X.h").encode()
            with patch.object(git, "run", wraps=git.run) as run:
                affected = intake.affected_revisions(git, base, head, ["include/X.h"])
            self.assertEqual(affected, {"src/a.cpp", "src/b.cpp", "src/large.c"})
            calls = run.call_args_list
            self.assertEqual(["-l" in c.args for c in calls if c.args[0] == "ls-tree"], [True, False])
            self.assertEqual([c.kwargs["data"] for c in calls if c.args[:2] == ("cat-file", "--batch-check")],
                             [new_oid + b"\n"])
            groups = [c.kwargs["data"].splitlines() for c in calls if c.args == ("cat-file", "--batch", "--buffer")]
            self.assertEqual(sorted(map(len, groups)), [2, 2, 2])
            self.assertEqual(len({oid for group in groups for oid in group}), 6)

    def test_blob_batches_preserve_order_and_reject_bad_frames(self):
        a, b, c = (letter * 40 for letter in (b"a", b"b", b"c"))
        keys = [(a, 0), (b, 1), (c, 1)]
        first, second, last = a + b" blob 0\n\n", b + b" blob 1\nx\n", c + b" blob 1\ny\n"
        git = Mock()
        with patch.object(intake, "_BLOB_BATCH", 2):
            def read(*args, data):
                return Mock(stdout={a + b"\n" + b + b"\n": first + second, c + b"\n": last}[data])

            git.run.side_effect = read
            self.assertEqual(list(intake._read_blobs(git, [])), [])
            git.run.assert_not_called()
            self.assertEqual(list(map(bytes, intake._read_blobs(git, keys))), [b"", b"x", b"y"])
            for oid in (a + b"\n" + b, a + b"\0"):
                with self.assertRaises(intake.GitFailure):
                    list(intake._read_blobs(git, [(oid, 1)]))
            for bad in (b"", second + first, first + second[:-1], first + second + last,
                        first + b + b" missing\n", first + b + b" tree 1\nx\n", first + b + b" blob 2\nxx\n"):
                with self.subTest(reply=bad), self.assertRaises(intake.GitFailure):
                    git.run.side_effect = lambda *args, data: Mock(stdout=last if data == c + b"\n" else bad)
                    intake._blob_includes(git, keys)

    def test_new_sizes_require_exact_order_and_count_and_keep_archive_limits(self):
        a, b, c = (letter * 40 for letter in (b"a", b"b", b"c"))
        roots = b"040000 tree " + b"d" * 40 + b"\tinclude\0" + b"040000 tree " + b"e" * 40 + b"\tsrc\0"
        tree = roots + b"100644 blob " + b + b"\tinclude/x.h\0" + b"100644 blob " + c + b"\tsrc/notes.txt\0"
        first, second = b + b" blob 1\n", c + b" blob 3\n"
        git = Mock()

        def plain(reply):
            git.run.side_effect = [Mock(stdout=tree), Mock(stdout=reply)]
            return intake._plain_tree(git, "head", {b"src/a.c": ("src/a.c", a, b"2")})

        with patch.object(intake, "_BLOB_BATCH", 1):
            self.assertEqual(plain(first + second), {"include/x.h": (b, 1)})
            for bad in (second + first, first, first + second[:-1], first + second * 2,
                        first + c + b" tree 3\n", first + c + b" blob -1\n"):
                with self.subTest(reply=bad), self.assertRaises(intake.GitFailure):
                    plain(bad)
            self.assertIsNone(plain(first + c + b" missing\n"))
            self.assertIsNone(plain(first + c + b" blob 90000000\n"))
            self.assertIsNone(plain(b + b" blob 1048577\n" + second))

    def test_attribute_source_in_config_requires_git_projection(self):
        files = {"include/X.h": "int x;", "src/a.c": '#include "X.h"\n'}
        with tempfile.TemporaryDirectory() as td:
            work, remote, base = make_repo(Path(td), files)
            head = commit_queue(work, remote, {"include/X.h": "int y;"})
            git = Git(remote)
            git.run("config", "attr.tree", base)
            with patch.object(intake, "projection", wraps=intake.projection) as project:
                self.assertEqual(intake.affected_revisions(git, base, head, ["include/X.h"]), {"src/a.c"})
                self.assertEqual([c.args[1] for c in project.call_args_list], [base, head])

    def test_head_attributes_and_external_directory_attributes_force_projection(self):
        files = {"include/X.h": "int x;", "src/a.c": '#include "X.h"\n', "src/sub/b.cpp": "int b;"}
        with tempfile.TemporaryDirectory() as td, patch.object(intake, "_BLOB_BATCH", 2):
            work, remote, base = make_repo(Path(td), files)
            head = commit_queue(work, remote, {"src/sub/b.cpp": '#include "X.h"\n'})
            git = Git(remote)
            self.assertEqual(intake.affected_revisions(git, base, head, ["include/X.h"]), {"src/a.c", "src/sub/b.cpp"})
            attrs = remote / "info/attributes"
            attrs.parent.mkdir(exist_ok=True)
            attrs.write_text("src/sub export-ignore\n", encoding="ascii")
            with patch.object(intake, "_blob_includes", side_effect=AssertionError):
                self.assertEqual(intake.affected_revisions(git, base, head, ["include/X.h"]), {"src/a.c"})
                attrs.unlink()
                tracked = commit_queue(work, remote, {"src/sub/.gitattributes": "b.cpp export-ignore\n"})
                self.assertEqual(intake.affected_revisions(git, base, tracked, ["include/X.h"]), {"src/a.c"})


if __name__ == "__main__":
    unittest.main()
