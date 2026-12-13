"""Keep Draft include counting equivalent to the complete three-path lookup."""
from pathlib import Path, PurePosixPath
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import progress_delta as pd


class Listing:
    def __init__(self, paths, lines, status=0):
        self.paths = b"\0".join(paths) + b"\0"
        self.lines = b"\n".join(lines)
        self.status = status
        self.calls = []

    def run(self, cmd, *args, **kwargs):
        self.calls.append(cmd)
        if cmd == "ls-tree":
            return SimpleNamespace(stdout=self.paths)
        assert cmd == "grep" and kwargs == {"check": False}
        return SimpleNamespace(returncode=self.status, stdout=self.lines)


def hit(owner, target):
    return b"rev:" + owner + b'\0 # include "' + target + b'"'


class DraftCount(unittest.TestCase):
    def test_lookup_forms_and_component_normalization(self):
        drafts = (b"include/Draft/Title.h", b"include/Draft/Nested/Case.HPP",
                  b"include/Draft/Nested/Bad\xfe.inl", b"include/Draft/Title.h/next.h")
        owners = (b"src/a.cpp", b"include/Draft/List.h", b"include/Draft/Nested/Game.CC",
                  b"include/Draft/Title.h/Game.cxx")
        targets = (b"Title.h", b"./Title.h", b"Title.h/", b"Title.h/.", b"Title.h//./",
                   b"title.h", b"Draft/Title.h", b"include/Draft/Title.h", b"Case.HPP",
                   b"Nested//./Case.HPP", b"./Nested/Case.HPP/.", b"Bad\xfe.inl", b"next.h",
                   b"../Title.h", b"/Title.h", b"Title.h\\x", b".", b"..", b"//", b"./.")
        names = {p.decode("utf-8", "surrogateescape") for p in drafts}
        for owner in owners:
            for raw in targets:
                with self.subTest(owner=owner, target=raw):
                    target = raw.decode("utf-8", "surrogateescape")
                    full = str(PurePosixPath(owner.decode()).parent / target)
                    expected = any(p in names for p in (target, "include/" + target, full))
                    self.assertEqual(pd.drafts_in_use(Listing(drafts, [hit(owner, raw)]), "rev"),
                                     int(expected))

    def test_duplicate_filenames_still_resolve_by_full_path_and_order(self):
        paths = (b"include/Draft/Title.h", b"include/Draft/F/Title.h",
                 b"include/Draft/F/Draft/Title.h", b"include/Draft/F/Title.txt")
        rows = [hit(b"include/Draft/F/Game.h", b"Draft/Title.h"),
                hit(b"include/Draft/F/Game.h", b"Title.h"),
                hit(b"src/Game.cpp", b"include/Draft/Title.h"),
                hit(b"include/Draft/F/Game.txt", b"Draft/Title.h"),
                hit(b"include/Draft/F/Game.h", b"Title.txt"), b"no separator"]
        git = Listing(paths, rows * 2)
        self.assertEqual(pd.drafts_in_use(git, "rev"), 2)
        self.assertEqual(git.calls, ["ls-tree", "grep"])

    def test_unrelated_names_skip_path_construction(self):
        git = Listing([b"include/Draft/Title.h"], [hit(b"src/Game.cpp", b"Common/Other.h")])
        with patch.object(pd, "PurePosixPath", side_effect=AssertionError):
            self.assertEqual(pd.drafts_in_use(git, "rev"), 0)

    def test_grep_failures_are_checked_even_without_drafts(self):
        self.assertEqual(pd.drafts_in_use(Listing([], [], 1), "rev"), 0)
        with self.assertRaises(ValueError):
            pd.drafts_in_use(Listing([], [], 2), "rev")
