"""Tests for ci/header-witness/h5_evidence.py. fixtures/evidence-vc71.json holds the header, the unit and the cases,
with the recorded VC7.1 compiles every case makes (the unit hosting a layout probe, and the unit itself, with each
header variant standing in for the header); see vc71.py."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import h5_evidence as evidence  # noqa: E402
import h5_layout as layout  # noqa: E402
import h5_witness as witness  # noqa: E402
import vc71  # noqa: E402

FIXTURE = json.loads((Path(__file__).parent / "fixtures/evidence-vc71.json").read_text())
STORE = vc71.store("evidence-vc71.json")
FLAGS = [flag for flag in FIXTURE["flags"] if flag not in ("-nologo", "-c")]
H, TU = "include/Foo.h", "src/t.cpp"
BASE, SOURCE = FIXTURE["base"].encode(), FIXTURE["source"].encode()


def compiled(header, unit, name=H):
    return STORE.object({name: header, TU: unit}, TU, FLAGS)


def probe_compile(side, header, probe, name=H, unit=SOURCE):
    return compiled(header, layout.host_unit(unit, probe), name)


def symbol_of(obj, name):
    _, symbols, _ = witness._coff(obj)
    return next(item[1] for item in symbols if item[1].startswith(f"?{name}@@") and item[3] > 0)


def run(case):
    head = FIXTURE["cases"][case]["head"].encode()
    head_obj = compiled(head, SOURCE)
    rows = [{"rva": 0x1000 + i, "path": TU, "symbol": symbol_of(head_obj, name),
             "head_object": hashlib.sha256(head_obj).hexdigest(),
             "before": {"credited": False}, "after": {"credited": True, "proof": True, "status": "MATCH"}}
            for i, name in enumerate(FIXTURE["cases"][case]["credited"])]
    return evidence.evidence(H, BASE, head, rows, {TU: head_obj}, probe_compile=probe_compile,
                             tu_compile=lambda header, paths: {p: compiled(header, SOURCE) for p in paths})


class RealCompiler(unittest.TestCase):
    def test_a_split_of_storage_is_compatible_shape_with_no_witness_needed(self):
        result = run("split (compatible)")
        self.assertEqual(result["layout"], {"complete": True, "compatible_shape": True, "safe_off": True,
                                            "atoms": []})
        self.assertEqual(result["access"]["reads"], [])

    def test_a_swap_used_by_both_new_functions_has_a_witness_for_each_member(self):
        result = run("swap a/b, both used")
        self.assertEqual(sorted(a["identity"] for a in result["layout"]["atoms"]), ["a", "b"])
        self.assertEqual(sorted((r["identity"], r["rva"]) for r in result["access"]["reads"]),
                         [("a", 0x1000), ("b", 0x1001)])
        self.assertFalse(result["layout"]["compatible_shape"])
        self.assertTrue(result["layout"]["safe_off"])

    def test_a_swap_with_one_member_unused_leaves_that_member_unwitnessed(self):
        result = run("swap a/b, only a used")
        self.assertEqual([r["identity"] for r in result["access"]["reads"]], ["a"])

    def test_records_carry_the_layout_atom_offsets(self):
        reads = {r["identity"]: r for r in run("swap a/b, both used")["access"]["reads"]}
        atoms = {a["identity"]: a for a in run("swap a/b, both used")["layout"]["atoms"]}
        self.assertEqual(reads["a"]["observed"], atoms["a"]["after"])
        self.assertEqual((atoms["a"]["after"]["kind"], atoms["a"]["after"]["tid"]), (1, "H"))


ABSTRACT_BASE = (b"#ifndef ABS_H\n#define ABS_H\nclass Abs\n{\npublic:\n    virtual void f() = 0;\n"
                 b"    int a;\n    int b;\n};\n#endif\n")
ABSTRACT_HEAD = ABSTRACT_BASE.replace(b"    int a;\n    int b;\n", b"    int b;\n    int a;\n")
ABSTRACT_UNIT = b'#include "Abs.h"\nint useA(Abs *p) { return p->a + 1; }\n'


class AbstractRetry(unittest.TestCase):
    """The abstract-class retry must survive across loop iterations on every Python (3.13 made locals() a snapshot,
    which silently dropped the old locals().setdefault bookkeeping): the witness of an abstract class must be planned
    in its abstract-safe form from the start."""

    def test_an_abstract_class_is_measured_and_witnessed_in_its_abstract_safe_form(self):
        name = "include/Abs.h"
        head_obj = compiled(ABSTRACT_HEAD, ABSTRACT_UNIT, name)
        row = {"rva": 0x1000, "path": TU, "symbol": symbol_of(head_obj, "useA"),
               "head_object": hashlib.sha256(head_obj).hexdigest(),
               "before": {"credited": False}, "after": {"credited": True, "proof": True, "status": "MATCH"}}
        probes, planned = [], []

        def probe(side, header, source):
            probes.append(b"__alignof" in source)
            return probe_compile(side, header, source, name, ABSTRACT_UNIT)

        def tu_compile(header, paths):
            planned.append(b"#pragma pack(push)" in header)
            return {p: compiled(header, ABSTRACT_UNIT, name) for p in paths}

        result = evidence.evidence(name, ABSTRACT_BASE, ABSTRACT_HEAD, [row], {TU: head_obj}, probe, tu_compile)
        self.assertEqual(probes[:2], [True, False])        # the plain probe fails with C2259, the retry is abstract-safe
        self.assertTrue(planned and all(planned), planned)  # every witness compile used the abstract-safe variants
        self.assertEqual(sorted(a["identity"] for a in result["layout"]["atoms"]), ["a", "b"])
        self.assertEqual([r["identity"] for r in result["access"]["reads"]], ["a"])
        self.assertEqual(result["access"]["reads"][0]["witness"]["size"], 16)   # with the appended slot

    def test_the_bookkeeping_is_an_explicit_set_not_locals(self):
        source = Path(evidence.__file__).read_text()
        self.assertNotIn("locals()", source)
        self.assertIn("abstract_classes = set()", source)


class Selection(unittest.TestCase):
    def test_only_classes_whose_text_changed_are_measured(self):
        other = b"struct Other { int z; };\n"
        self.assertEqual(evidence.changed_classes(BASE + other, BASE.replace(b"int a;", b"int a; ") + other), [])
        self.assertEqual(evidence.changed_classes(BASE, BASE.replace(b"int b;", b"short b;")), ["Foo"])

    def test_too_many_changed_classes_hold(self):
        many = b"".join(b"struct C%d { int x; };\n" % i for i in range(6))
        changed = many.replace(b"int x;", b"long x;")
        result = evidence.evidence(H, many, changed, [], {}, lambda *a: None, lambda *a: {})
        self.assertFalse(result["layout"]["complete"])
        self.assertTrue(result["held"])

    def test_a_new_or_removed_class_holds(self):
        result = evidence.evidence(H, None, BASE, [], {}, lambda *a: None, lambda *a: {})
        self.assertFalse(result["layout"]["complete"])
        self.assertFalse(result["layout"]["safe_off"])

    def test_nested_and_namespaced_classes_are_probed_by_their_qualified_names(self):
        nested_base = (b"namespace LW {\nclass LivingWorldBattle {\npublic:\n    struct BattlePlayer {\n"
                       b"        int m_player;\n    };\n    int m_id;\n};\n}\n")
        nested_head = nested_base.replace(b"int m_player;\n", b"int m_player;\n        void SwapArmies(int a, int b);\n")
        self.assertEqual(evidence.changed_classes(nested_base, nested_head),
                         ["LW::LivingWorldBattle", "LW::LivingWorldBattle::BattlePlayer"])
        probed = []

        def record(side, header, probe):
            probed.append(probe.decode("ascii"))
            raise witness.Held("not recorded")
        result = evidence.evidence(H, nested_base, nested_head, [], {}, record, lambda *a: {})
        self.assertFalse(result["layout"]["complete"])
        self.assertTrue(any("sizeof(LW::LivingWorldBattle::BattlePlayer)" in src for src in probed))
        self.assertFalse(any("sizeof(BattlePlayer)" in src for src in probed))

    def test_an_edit_outside_a_class_that_can_change_layout_holds(self):
        typedef_base = b"typedef int Count;\nstruct Foo { Count n; };\n"
        for head in (b"typedef short Count;\nstruct Foo { Count n; };\n",
                     b"#pragma pack(push, 1)\ntypedef int Count;\nstruct Foo { Count n; };\n#pragma pack(pop)\n",
                     b"#define EXTRA 1\ntypedef int Count;\nstruct Foo { Count n; };\n"):
            with self.subTest(head=head):
                self.assertTrue(evidence.outside_class_edits(typedef_base, head))
                result = evidence.evidence(H, typedef_base, head, [], {}, lambda *a: None, lambda *a: {})
                self.assertTrue(any("outside a class" in item for item in result["held"]), result["held"])
        self.assertEqual(evidence.outside_class_edits(typedef_base, b"// note\ntypedef int Count;\n"
                                                                  b"struct Foo { Count n; };\nint helper();\n"), [])

    def test_dispositions_are_mutually_exclusive(self):
        self.assertEqual(evidence.disposition(1, 2), "flip")
        self.assertEqual(evidence.disposition(2, 10), "flip")
        self.assertEqual(evidence.disposition(9, 3), "refine")
        self.assertEqual(evidence.disposition(1, 7), "refine")
        self.assertEqual(evidence.disposition(7, 1), "degrade")
        self.assertEqual(evidence.disposition(3, 9), "degrade")
        self.assertEqual(evidence.disposition(8, 3), "degrade")
        self.assertEqual(evidence.disposition(4, 3), "degrade")
        self.assertEqual(evidence.disposition(1, 1), "degrade")
        self.assertEqual(evidence.disposition(3, 3), "refine")

    def test_downstream_classes_that_embed_or_derive_are_found(self):
        texts = {"include/User.h": b"struct Embeds { Foo foo; };\nstruct Points { Foo *foo; };\n"
                                   b"class Derived : public Foo { int x; };\n"}
        self.assertEqual(evidence.downstream(texts, ["Foo"]),
                         [("include/User.h", "Derived"), ("include/User.h", "Embeds")])


if __name__ == "__main__":
    unittest.main()
