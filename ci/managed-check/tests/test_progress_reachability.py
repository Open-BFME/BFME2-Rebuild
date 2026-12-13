"""Reachable-header indexing must preserve the exact FINISHED census."""
import io
from pathlib import Path
import sys
import tarfile
from types import SimpleNamespace
import unittest
import weakref

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "ci/managed-check"), str(ROOT / "ci/managed-nt2")]

import compare
from finished_index import RealHeaders
from header_definitions import global_class_defs
from progress_delta import progress


def archive(entries):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as out:
        for name, data in entries:
            info = tarfile.TarInfo(name)
            if data is None:
                info.type = tarfile.SYMTYPE
                info.linkname = "Game.h"
                out.addfile(info)
            else:
                info.size = len(data)
                out.addfile(info, io.BytesIO(data))
    return buf.getvalue()


class ReachableHeadersTests(unittest.TestCase):
    owner = "src/UI/Widget.cpp"
    other = "src/Other.cpp"
    member = "?refresh@Widget@@QAEXXZ"
    free = "?refresh@@YAXXZ"

    def setUp(self):
        self.entries = [
            (self.owner, b'#include "Draft\\Bridge.h"' + b'\r\n#include <Missing.h>\n#include "\xff.h"\n'),
            (self.other, b'#include "Unused.h"\n'),
            ("src/unk/O00000300.cpp", b'#include "Game.h"\n'),
            ("include/Draft/Bridge.h", b'#include "../UI/A.hh"\nclass Widget {};\n'),
            ("include/UI/A.hh", b'#include "B.inl"\n#include "Linked.h"\n'),
            ("include/UI/B.inl", b'#include "A.hh"\n#include <include/Game.h>\n'),
            ("include/Game.h", b"class Widget {};\n"),
            ("include/Unused.h", b'#include "Game.h"\nclass Unused {};\n'),
            ("include/Linked.h", None),
            ("include/Bad.inc", b"class Widget {};\n"),
        ]

    @staticmethod
    def trees(entries, sources):
        raw = archive(entries)
        git = SimpleNamespace(run=lambda *args: SimpleNamespace(stdout=raw))
        return (RealHeaders(git, "rev", global_class_defs),
                compare._LazyRealHeaders(git, "rev", global_class_defs, sources=sources))

    def test_only_traverse_reachable_files_for_member_queries(self):
        eager, lazy = self.trees(self.entries, {self.owner, "src/unk/O00000300.cpp"})
        self.assertNotIn(self.other, lazy.includes)
        self.assertNotIn("include/Linked.h", lazy.includes)
        self.assertNotIn("include/Bad.inc", lazy.includes)
        self.assertIn("include/Unused.h", lazy.includes)
        self.assertTrue(lazy.ready(self.owner, self.free))
        self.assertFalse(lazy.ready("src/unk/O00000300.cpp", self.member))
        self.assertFalse(lazy.ready("src/Missing.cpp", self.free))
        self.assertEqual(lazy.includes._labels, {})
        self.assertTrue(lazy.ready(self.owner, self.member))
        self.assertEqual(lazy.ready(self.owner, self.member), eager.ready(self.owner, self.member))
        self.assertEqual(lazy.closure(self.owner), eager.closure(self.owner))
        self.assertEqual(set(lazy.includes._labels), eager.closure(self.owner) | {self.owner})
        self.assertEqual(lazy.includes[self.owner], eager.includes[self.owner])
        self.assertIs(lazy.includes[self.owner], lazy.includes[self.owner])
        self.assertNotIn("include/Draft/Bridge.h", lazy._classes)
        with self.assertRaises(KeyError):
            lazy.includes["include/Absent.h"]

    def test_duplicate_names_ambiguity_and_resolution_precedence(self):
        for paths, expected in [
            ([("include/Game.h", b"class Other {};\n")], False),
            ([("include/B.inl", b"class Other {};\n")], False),
            ([("include/UI/A.hh", b'#include "B.inl"\nclass Widget {};\n')], False),
            ([("include/UI/A.hh", b"class Widget {};\n")], True),
        ]:
            with self.subTest(paths=paths):
                eager, lazy = self.trees(self.entries + paths, None)
                self.assertEqual(dict(lazy.includes), eager.includes)
                self.assertEqual(lazy.ready(self.owner, self.member), expected)
                self.assertEqual(lazy.ready(self.owner, self.member), eager.ready(self.owner, self.member))

    def test_progress_filters_foreign_rows_and_keeps_revisions_separate(self):
        def result(*rvas):
            return {"rows": {rva: ("MATCH", 100) for rva in rvas}, "proven": set(rvas)}
        before = {self.other: result("0x1", "0x2")}
        after = {self.owner: result("0x1", "0x2", "0x3")}
        after[self.owner]["proven"].remove("0x3")
        owners = {1: self.owner, 2: self.other, 3: self.owner}
        old = self.trees(self.entries + [("include/Game.h", b"class Old {};\n")], before)
        new = self.trees(self.entries, after)
        def report(a, b):
            def finished(address, after):
                return (b if after else a).ready(owners[address], self.member)
            return progress(before, after, owners.get, finished, 1, 1)
        self.assertEqual(report(old[0], new[0]), report(old[1], new[1]))
        self.assertEqual(report(old[1], new[1]), dict(
            matched=2, proven=1, finished=1, lost=1, drafts_before=1, drafts_after=1))
        self.assertNotIn(self.owner, old[1].includes)
        self.assertNotIn(self.other, new[1].includes)

    def test_closure_cache_does_not_hold_previous_revision(self):
        _, lazy = self.trees(self.entries, {self.owner})
        self.assertTrue(lazy.ready(self.owner, self.member))
        saved = weakref.ref(lazy)
        del lazy
        self.assertIsNone(saved())


if __name__ == "__main__":
    unittest.main()
