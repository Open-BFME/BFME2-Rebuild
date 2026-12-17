"""H5 in the composed header status (ci/header/compose.py from_h5): the SAFE_OFF attestation runs before the
unchanged-layout fast path, and retyped members pass only by their one disposition."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import compose  # noqa: E402

H = "include/Foo.h"


def atom(kind="retype", before_kind=9, after_kind=3, identity="m_ptr"):
    return {"header": H, "qualified_class": "Foo", "kind": kind, "identity": identity,
            "before": {"offset": 4, "width": 4, "kind": before_kind, "tid": "PAX"},
            "after": {"offset": 4, "width": 4, "kind": after_kind, "tid": "PAUBar@@"}}


def read(item, *, credit="new", disposition=None, steps=("1", "2", "3"), branch="A", changed=True):
    kinds = [item["before"]["kind"], item["after"]["kind"]]
    return {"header": H, "qualified_class": "Foo", "kind": item["kind"], "identity": item["identity"],
            "observed": item["after"], "operation": "access", "transition": kinds,
            "disposition": disposition or compose.retype_disposition(*kinds), "credit": credit,
            "witness": {"steps": list(steps), "branch": branch, "counterfactual_changed": changed}}


def doc(atoms, reads=(), *, safe_off=True, complete=True, held=()):
    return {"held": [], "headers": {H: {"layout": {"complete": complete, "compatible_shape": complete and not atoms,
                                                   "safe_off": safe_off, "atoms": list(atoms)},
                                        "access": {"reads": list(reads)}, "held": list(held)}}}


class SafeOff(unittest.TestCase):
    def test_an_unchanged_layout_passes_only_after_the_offset_check(self):
        self.assertEqual(compose.from_h5(doc([]), [H])["state"], "pass")
        found = compose.from_h5(doc([], safe_off=False), [H])
        self.assertEqual(found["state"], "held")
        self.assertIn("offsets and widths", found["message"])
        legacy = doc([])
        del legacy["headers"][H]["layout"]["safe_off"]
        self.assertEqual(compose.from_h5(legacy, [H])["state"], "held")


class Retype(unittest.TestCase):
    def test_dispositions_are_mutually_exclusive_in_precedence_order(self):
        flips = {(1, 2), (2, 1), (2, 7), (2, 10), (10, 2), (1, 10), (10, 1)}
        refinements = {(9, 3), (11, 5), (1, 3), (2, 3), (1, 7), (1, 4), (2, 4), (1, 6), (2, 6), (3, 3)}
        for before in range(1, 12):
            for after in range(1, 12):
                expected = "flip" if (before, after) in flips else "refine" if (before, after) in refinements \
                    else "degrade"
                self.assertEqual(compose.retype_disposition(before, after), expected, (before, after))
        for degradation in ((3, 9), (5, 11), (3, 1), (4, 2), (7, 1), (8, 2), (3, 4), (4, 3), (8, 3), (3, 8),
                            (1, 1), (4, 4)):
            self.assertEqual(compose.retype_disposition(*degradation), "degrade", degradation)

    def test_a_refinement_passes_with_a_new_or_already_proven_witness_through_steps_one_to_three(self):
        item = atom()
        for credit in ("new", "proven"):
            self.assertEqual(compose.from_h5(doc([item], [read(item, credit=credit)]), [H])["state"], "pass", credit)
        self.assertEqual(compose.from_h5(doc([item], [read(item, steps=("1", "2"))]), [H])["state"], "held")
        self.assertEqual(compose.from_h5(doc([item], [read(item, branch="flip")]), [H])["state"], "held")
        self.assertEqual(compose.from_h5(doc([item], []), [H])["state"], "held")

    def test_a_flip_passes_only_with_a_newly_credited_witness_whose_bytes_change(self):
        item = atom(before_kind=1, after_kind=2, identity="m_count")
        self.assertEqual(compose.from_h5(doc([item], [read(item, steps=("1", "2"), branch="flip")]), [H])["state"],
                         "pass")
        self.assertEqual(compose.from_h5(doc([item], [read(item, credit="proven", branch="flip")]), [H])["state"],
                         "held")
        self.assertEqual(compose.from_h5(doc([item], [read(item, changed=False, branch="flip")]), [H])["state"],
                         "held")

    def test_a_degradation_always_holds_even_with_a_witness(self):
        item = atom(before_kind=4, after_kind=1, identity="m_f")
        found = compose.from_h5(doc([item], [read(item, disposition="refine")]), [H])
        self.assertEqual(found["state"], "held")
        self.assertIn("degradation", found["message"])

    def test_a_read_must_match_the_atom_transition_and_observation(self):
        item = atom()
        wrong = dict(read(item), transition=[1, 3])
        self.assertEqual(compose.from_h5(doc([item], [wrong]), [H])["state"], "held")
        moved = dict(read(item), observed={"offset": 8, "width": 4})
        self.assertEqual(compose.from_h5(doc([item], [moved]), [H])["state"], "held")

    def test_member_atoms_keep_their_rule(self):
        item = atom(kind="member")
        plain = {"header": H, "qualified_class": "Foo", "kind": "member", "identity": "m_ptr",
                 "observed": item["after"], "operation": "access"}
        self.assertEqual(compose.from_h5(doc([item], [plain]), [H])["state"], "pass")
        self.assertEqual(compose.from_h5(doc([atom(kind="size")]), [H])["state"], "held")


if __name__ == "__main__":
    unittest.main()
