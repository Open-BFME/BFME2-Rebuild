"""Bound repeated reads in state carry without changing the permitted transitions."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch, call

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ci/managed-state"))
sys.path.insert(0, str(ROOT / "ci/managed-check"))
import state_delta as delta


def diff(*paths):
    return b"".join(b":100644 100644 " + b"a"*40 + b" " + b"b"*40
                    + b" M\0" + path.encode() + b"\0" for path in paths)


class StateGraphReads(unittest.TestCase):
    def test_reads_each_pair_once_and_never_keeps_a_result_between_calls(self):
        first = {"a": ("a1", "a2")}
        longest = {**first, "b": (None, "b2")}
        values = {("old", "a"): "a1", ("new", "a"): "a2",
                  ("old", "b"): None, ("new", "b"): "b2"}
        with patch.object(delta, "GRAPH_CHANGES", [first, longest]), \
                patch.object(delta, "graph_blob", side_effect=lambda _, r, p: values[r, p]) as read:
            self.assertIs(delta.graph_change(".", "old", "new"), longest)
            self.assertEqual(read.call_args_list, [call(".", r, p) for r, p in values])
            values["new", "a"] = "different"
            self.assertIsNone(delta.graph_change(".", "old", "new"))
            self.assertEqual(read.call_count, 6)

    def test_required_paths_and_read_errors_still_refuse(self):
        with patch.object(delta, "GRAPH_CHANGES", [{"a": ("old", "new")}]), \
                patch.object(delta, "graph_blob", side_effect=ValueError("wrong mode")) as read:
            self.assertIsNone(delta.graph_change(".", "old", "new", {"a", "b"}))
            read.assert_not_called()
            self.assertIsNone(delta.graph_change(".", "old", "new"))
            self.assertEqual(read.call_count, 1)

    def test_ordinary_diff_never_opens_the_historical_graph_or_tu_ledgers(self):
        with patch.object(delta, "git", return_value=diff("src/A.cpp", "include/B.h")) as run:
            self.assertEqual(delta.source_changes(".", "old", "new"), {"src/a.cpp", "include/b.h"})
            self.assertEqual(run.call_count, 1)
            run.return_value = diff("src/A.cpp", "config/map.json")
            self.assertIsNone(delta._direct_transition(".", "old", "new"))

    def test_unchanged_required_inputs_are_still_authenticated(self):
        pair = {"a": ("x", "x"), "b": ("y", "z")}
        move = {"files": pair, "old_tus": set(), "new_tus": set()}
        with patch.object(delta, "TU_MOVE_MIGRATIONS", [move]), \
                patch.object(delta, "git", return_value=diff("b")), \
                patch.object(delta, "graph_blob", return_value="tamper") as read:
            self.assertIsNone(delta._direct_transition(".", "old", "new"))
            self.assertIn(call(".", "old", "a"), read.call_args_list)

    def test_precheck_executable_requires_exact_mode_and_registered_bytes_on_both_sides(self):
        path = "tools/local_check/precheck.py"
        pair = {path: ("before", "after")}
        raw = diff(path).replace(b"100644", b"100755")
        with patch.object(delta, "GRAPH_CHANGES", [pair]), \
                patch.object(delta, "git", return_value=raw) as run, \
                patch.object(delta, "graph_change", return_value=pair) as match:
            self.assertEqual(delta._direct_transition(".", "old", "new")[0], set())
            for changed in (raw.replace(b":100755", b":100644"), raw.replace(b" 100755", b" 100644"),
                            raw.replace(b" M\0", b" A\0"), raw.replace(b"100755", b"120000")):
                run.return_value = changed
                self.assertIsNone(delta._direct_transition(".", "old", "new"))
            run.return_value = raw
            match.return_value = None
            self.assertIsNone(delta._direct_transition(".", "old", "new"))
        with patch.object(delta, "git", return_value=b"100644 blob 1\tprecheck.py\n") as run:
            with self.assertRaises(ValueError):
                delta.graph_blob(".", "old", path)
            run.return_value = b"100755 blob 1\tother.py\n"
            with self.assertRaises(ValueError):
                delta.graph_blob(".", "new", "tools/local_check/other.py")

    def test_all_files_must_be_explained_by_one_transition(self):
        pair = {"a": ("x", "y"), "b": ("n", "m")}
        with patch.object(delta, "GRAPH_PATHS", {"a", "b", "c"}), \
                patch.object(delta, "GRAPH_CHANGES", [pair]), \
                patch.object(delta, "git", return_value=diff("a", "b")) as run, \
                patch.object(delta, "graph_change", return_value=pair) as select:
            self.assertEqual(delta.source_changes(".", "old", "new"), set())
            select.assert_called_once()
            run.return_value = diff("a", "b", "c")
            self.assertIsNone(delta._direct_transition(".", "old", "new"))
            self.assertEqual(select.call_count, 2)


if __name__ == "__main__":
    unittest.main()
