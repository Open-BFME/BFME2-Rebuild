"""Tests for ci/header-witness/h5_layout.py. fixtures/layout-vc71.json holds the base header, each changed header and
the recorded VC7.1 compiles of their layout probes (see vc71.py)."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import h5_layout as layout  # noqa: E402
import h5_witness as witness  # noqa: E402
import vc71  # noqa: E402

FIXTURE = json.loads((Path(__file__).parent / "fixtures/layout-vc71.json").read_text())
STORE = vc71.store("layout-vc71.json")
FLAGS = [flag for flag in FIXTURE["probe_flags"] if flag not in ("-nologo", "-c")]
H = "include/Foo.h"


def probe_object(text, header=H, name="Foo", *, abstract_safe=False, flags=FLAGS, unit=None):
    """Compile the layout probe the way the bridge hosts it: standalone, or appended to a unit that includes the
    header (the forward declaration ahead of its first line)."""
    friended, source, inv = layout.probe(text, header, name, abstract_safe=abstract_safe)
    if unit is None:
        files, main = {header: friended, "t.cpp": source}, "t.cpp"
    else:
        files, main = {header: friended, "src/t.cpp": layout.host_unit(unit, source)}, "src/t.cpp"
    return STORE.object(files, main, flags), inv


def side(text, name="Foo", header=H, **options):
    obj, inv = probe_object(text.encode() if isinstance(text, str) else text, header, name, **options)
    return inv, layout.measure(obj, header, name, inv, abstract_safe=options.get("abstract_safe", False))


def judge(case):
    data = FIXTURE["cases"][case]
    before_inv, before = side(FIXTURE["base"])
    after_inv, after = side(data["head"])
    return layout.atoms(H, "Foo", before_inv, before, after_inv, after)


class RealCompiler(unittest.TestCase):
    def test_the_base_layout_is_measured_from_constants(self):
        _, measured = side(FIXTURE["base"])
        self.assertEqual((measured["size"], measured["align"]), (24, 4))
        self.assertEqual({name: (m["offset"], m["width"]) for name, m in measured["members"].items()},
                         {"pub": (4, 4), "a": (8, 4), "b": (12, 2), "c": (14, 2), "m_unk0x10": (16, 8)})
        self.assertEqual(measured["members"]["m_unk0x10"]["type"], "char[8]")
        self.assertEqual({name: (m["kind"], m["tid"]) for name, m in measured["members"].items()},
                         {"pub": (1, "H"), "a": (1, "H"), "b": (1, "F"), "c": (1, "F"), "m_unk0x10": (8, "$$BY07D")})

    def test_every_case_gives_the_expected_atoms(self):
        for case, data in FIXTURE["cases"].items():
            if data["expected"] == "held":
                continue
            with self.subTest(case=case):
                record = judge(case)
                if data["expected"] == "compatible":
                    self.assertEqual(record, {"complete": True, "compatible_shape": True, "atoms": []})
                else:
                    got = sorted([a["kind"], a["identity"]] for a in record["atoms"])
                    self.assertEqual(got, sorted(data["expected"]))
                    self.assertFalse(record["compatible_shape"])

    def test_renamed_and_split_storage_is_compatible_shape(self):
        for case in ("rename", "split", "comment-only"):
            self.assertTrue(judge(case)["compatible_shape"], case)

    def test_a_member_atom_carries_before_and_after_offsets(self):
        swap = {a["identity"]: a for a in judge("swap")["atoms"]}
        self.assertEqual((swap["a"]["before"]["offset"], swap["a"]["after"]["offset"]), (8, 12))
        self.assertEqual(swap["a"]["after"]["width"], 4)

    def test_an_unreadable_changed_statement_holds(self):
        with self.assertRaisesRegex(layout.Held, "cannot read may change layout"):
            before_inv = layout.inventory(FIXTURE["base"].encode(), "Foo")
            after_inv = layout.inventory(FIXTURE["cases"]["macro"]["head"].encode(), "Foo")
            fake = {"size": 24, "align": 4, "members": {}}
            layout.atoms(H, "Foo", before_inv, fake, after_inv, fake)

    def test_a_probe_object_of_another_class_is_held(self):
        obj, inv = probe_object(FIXTURE["base"].encode())
        with self.assertRaises(layout.Held):
            layout.measure(obj, "include/Other.h", "Foo", inv)

    def test_a_retype_of_the_same_name_or_an_equal_interval_rename_is_an_atom(self):
        base = FIXTURE["base"]
        for head, identity, kinds in ((base.replace("    short c;", "    unsigned short c;"), "c", (1, 2)),
                                      (base.replace("    short c;", "    unsigned short count;"), "count", (1, 2)),
                                      (base.replace("    int pub;", "    float pub;"), "pub", (1, 4))):
            with self.subTest(identity=identity):
                before_inv, before = side(base)
                after_inv, after = side(head)
                record = layout.atoms(H, "Foo", before_inv, before, after_inv, after)
                self.assertEqual([(a["kind"], a["identity"]) for a in record["atoms"]], [("retype", identity)])
                atom = record["atoms"][0]
                self.assertEqual((atom["before"]["kind"], atom["after"]["kind"]), kinds)
                self.assertEqual((atom["before"]["offset"], atom["before"]["width"]),
                                 (atom["after"]["offset"], atom["after"]["width"]))

    def test_a_typed_split_holds_while_the_byte_array_carve_out_stays_compatible(self):
        base = FIXTURE["base"]
        before_inv, before = side(base)
        head = base.replace("    int a;", "    short a_low;\n    short a_high;")
        after_inv, after = side(head)
        with self.assertRaisesRegex(layout.Held, "typed member a is split"):
            layout.atoms(H, "Foo", before_inv, before, after_inv, after)
        self.assertTrue(judge("split")["compatible_shape"])

    def test_tid_equality_never_suppresses_the_offset_and_size_remeasure(self):
        record = judge("widen")
        self.assertIn(["size", "Foo"], [[a["kind"], a["identity"]] for a in record["atoms"]])
        self.assertIn(["member", "c"], [[a["kind"], a["identity"]] for a in record["atoms"]])


class Probe(unittest.TestCase):
    def test_the_probe_befriends_the_class_through_the_global_scope_and_measures_every_member(self):
        header, source, inv = layout.probe(FIXTURE["base"].encode(), H, "Foo")
        self.assertEqual(header.count(b"friend struct ::__bfme_layout_"), 1)
        start = header.index(b" friend")
        self.assertEqual(header[:start] + header[header.index(b";", start) + 1:], FIXTURE["base"].encode())
        self.assertEqual(header.count(b"\n"), FIXTURE["base"].encode().count(b"\n"))
        for name, _ in inv["members"]:
            self.assertIn(f"&reinterpret_cast<const volatile char&>((((Foo*)0)->{name}))".encode(), source)
            self.assertIn(f"__bfme_tid_of(&Foo::{name})".encode(), source)
            self.assertIn(f"__bfme_kind_of(&Foo::{name})".encode(), source)
        first, second = source.split(b"\n")[:2]
        self.assertRegex(first, rb"\Astruct __bfme_layout_[0-9a-f]{12};\Z")
        self.assertEqual(second, b'#include "Foo.h"')
        self.assertIn(b"void (*(*__bfme_keep_", source)
        self.assertNotIn(b"const void (*(*", source)

    def test_host_unit_puts_the_forward_declaration_first_and_keeps_a_byte_order_mark_at_byte_zero(self):
        _, source, _ = layout.probe(FIXTURE["base"].encode(), H, "Foo")
        declaration = source.split(b"\n")[0]
        for unit in (b'// FUNCTION: x\n#include "Foo.h"\nint f();\n', b'\xef\xbb\xbf// FUNCTION: y\n#include "Foo.h"\n'):
            hosted = layout.host_unit(unit, source)
            bom = unit.startswith(b"\xef\xbb\xbf")
            self.assertEqual(hosted.startswith(b"\xef\xbb\xbf"), bom)
            self.assertEqual(hosted.count(b"\xef\xbb\xbf"), 1 if bom else 0)
            body = hosted[3:] if bom else hosted
            self.assertTrue(body.startswith(declaration + b"\n"))
            self.assertLess(hosted.index(declaration), hosted.index(b'#include "Foo.h"'))
            self.assertEqual(hosted.count(b'#include "Foo.h"'), 1)
        with self.assertRaises(layout.Held):
            layout.host_unit(b"int x;\n", b'#include "Foo.h"\nint y;\n')

    def test_methods_typedefs_and_constructors_are_not_layout_risks(self):
        for statement in ("void f(int x);", "int getA() const { return a; }", "typedef int T;", "Foo();",
                          "~Foo();", "static int count;", "friend class Bar;", "class Fwd;", "enum E { A, B };"):
            self.assertFalse(layout._layout_risk(statement, "Foo"), statement)
        for statement in ("DECLARE_STORAGE(x);", "int a : 3;", "int a, b;", "void (*fn)(int);"):
            self.assertTrue(layout._layout_risk(statement, "Foo"), statement)

    def test_classes_it_cannot_read_are_held(self):
        for text, name in ((b"struct Foo { int a; int a; };", "Foo"), (b"struct Bar { int a; };", "Foo"),
                           (b"struct Foo { int a; };", "Outer::Foo"), (b"template <class T> struct Foo { T a; };",
                                                                       "Foo"),
                           (b"union Foo { int a; float b; };", "Foo")):
            with self.assertRaises(layout.Held):
                layout.inventory(text, name)


SCOPED = b"""#ifndef SCOPED_H
#define SCOPED_H
namespace Outer {
namespace Inner {
class C { public: C(); int m_x; float m_y; };
}
class Holder {
    struct Hidden { int m_a; short m_b; };
public:
    Holder();
    Hidden m_hidden;
};
}
namespace {
struct Anon { int m_z; char m_w[3]; };
}
#endif
"""
SCOPED_UNIT = b'\xef\xbb\xbf// FUNCTION: BFME2 0x00001000 size=1 name=?f@@YAXXZ\n#include "Scoped.h"\nvoid f() {}\n'


class Scopes(unittest.TestCase):
    """Namespace-qualified, private nested and anonymous-namespace classes, measured live by VC7.1 (rc=0)."""

    def test_namespaced_private_nested_and_anonymous_classes_are_measured(self):
        expected = {"Outer::Inner::C": {"m_x": (0, 4, 1, "H"), "m_y": (4, 4, 4, "M")},
                    "Outer::Holder::Hidden": {"m_a": (0, 4, 1, "H"), "m_b": (4, 2, 1, "F")},
                    "Anon": {"m_z": (0, 4, 1, "H"), "m_w": (4, 3, 8, "$$BY02D")}}
        for name, members in expected.items():
            with self.subTest(name=name):
                inv, measured = side(SCOPED, name, "include/Scoped.h", unit=SCOPED_UNIT)
                self.assertEqual({k: (v["offset"], v["width"], v["kind"], v["tid"])
                                  for k, v in measured["members"].items()}, members)

    def test_every_enclosing_class_of_a_private_nested_target_is_befriended(self):
        friended, _, _ = layout.probe(SCOPED, "include/Scoped.h", "Outer::Holder::Hidden")
        self.assertEqual(friended.count(b"friend struct ::__bfme_layout_"), 2)
        self.assertEqual(friended.count(b"\n"), SCOPED.count(b"\n"))

    def test_the_changed_classes_are_qualified_through_their_namespaces(self):
        import h5_evidence
        head = SCOPED.replace(b"int m_a; short m_b;", b"int m_a; unsigned short m_b;")
        head = head.replace(b"char m_w[3];", b"char m_w[3]; int m_v;")
        self.assertEqual(h5_evidence.changed_classes(SCOPED, head), ["Anon", "Outer::Holder", "Outer::Holder::Hidden"])
        self.assertEqual(witness.resolve_class(witness._mask(SCOPED.decode()), "Outer::Inner::C")[0], "class")


class SafeOff(unittest.TestCase):
    def measure_text(self, text, name="S"):
        return side(text, name, "include/S.h")[1]

    def test_a_member_of_a_virtual_base_fails_closed(self):
        text = b"struct V { int v; };\nstruct S : virtual V { int s; };\n"
        with self.assertRaisesRegex(layout.Held, "virtual inheritance"):
            self.measure_text(text)
        # An offset that is not a compile-time constant is caught in the object as well: a dynamic initializer in
        # .text$yc writes it through a relocation and its storage is .bss.
        unit = (b"struct V { int v; };\nstruct S : virtual V { int s; };\n"
                b"struct __bfme_layout_q { static const unsigned o0, o1; };\n"
                b"const unsigned __bfme_layout_q::o0 = " + layout.safe_off_expr("S", "s").encode() + b";\n"
                b"const unsigned __bfme_layout_q::o1 = " + layout.safe_off_expr("S", "v").encode() + b";\n")
        obj = STORE.object({"t.cpp": unit}, "t.cpp", FLAGS)
        with self.assertRaisesRegex(layout.Held, "not a compile-time constant|dynamic initializer"):
            layout._constants(obj, "__bfme_layout_q", "S")
        stable = (b"struct S2 { int a; int s; };\nstruct __bfme_layout_r { static const unsigned o0; };\n"
                  b"const unsigned __bfme_layout_r::o0 = " + layout.safe_off_expr("S2", "s").encode() + b";\n")
        self.assertEqual(layout._constants(STORE.object({"t.cpp": stable}, "t.cpp", FLAGS), "__bfme_layout_r", "S2"),
                         {"o0": 4})

    def test_hex_named_members_must_sit_at_the_offset_their_name_states(self):
        base = self.measure_text(b"struct S { int m_unk0x0; int m_unk0x4; };\n")
        good = self.measure_text(b"struct S { int m_unk0x0; short m_unk0x4; short m_unk0x6; };\n")
        bad = self.measure_text(b"struct S { int m_unk0x0; short m_unk0x6; short m_unk0x4; };\n")
        self.assertEqual(layout.safe_off("include/S.h", "S", base, good, {}), [])
        found = layout.safe_off("include/S.h", "S", base, bad, {})
        self.assertTrue(any("not the 0x6 its name states" in item for item in found), found)

    def test_table_rows_check_both_offset_and_width_and_skip_absent_names(self):
        base = self.measure_text(b"struct S { int m_unk0x0; int m_unk0x4; };\n")
        head = self.measure_text(b"struct S { int m_unk0x0; int m_health; };\n")
        table = {("S", "m_health"): (4, 4), ("S", "m_never"): (8, 4)}
        self.assertEqual(layout.safe_off("include/S.h", "S", base, head, table), [])
        wrong_width = {("S", "m_health"): (4, 2)}
        self.assertTrue(layout.safe_off("include/S.h", "S", base, head, wrong_width))
        wrong_offset = {("S", "m_health"): (0, 4)}
        self.assertTrue(layout.safe_off("include/S.h", "S", base, head, wrong_offset))
        self.assertTrue(any("without a member-name table row" in item
                            for item in layout.safe_off("include/S.h", "S", base, head, {})))

    def test_a_union_alias_over_a_typed_offset_member_is_refused(self):
        base = self.measure_text(b"struct S { int m_unk0x0; int m_unk0x4; };\n")
        speed = dict(base["members"]["m_unk0x4"], tid="M", kind=4, type="float")
        aliased = dict(base, members=dict(base["members"], m_speed=speed))
        found = layout.safe_off("include/S.h", "S", base, aliased, {("S", "m_speed"): (4, 4)})
        self.assertTrue(any("overlaps the typed offset member m_unk0x4" in item for item in found), found)
        union = b"struct S { int m_unk0x0; union { int m_unk0x4; float m_speed; }; };\n"
        before_inv = layout.inventory(b"struct S { int m_unk0x0; int m_unk0x4; };\n", "S")
        with self.assertRaisesRegex(layout.Held, "cannot read may change layout"):
            layout.atoms("include/S.h", "S", before_inv, base, layout.inventory(union, "S"), base)

    def test_a_byte_array_padding_carve_out_is_not_a_typed_exit(self):
        base = self.measure_text(b"struct S { int m_a; char m_unk0x4[8]; };\n")
        head = self.measure_text(b"struct S { int m_a; int m_first; float m_second; };\n")
        self.assertEqual(layout.safe_off("include/S.h", "S", base, head, {}), [])

    def test_the_member_name_table_reader_rejects_duplicates_and_malformed_rows(self):
        header = b"declaring_qualified_class\tderived_name\toffset\twidth\tsource_kind\tlocator\n"
        good = header + b"NS::S\tm_health\t0x4\t4\tharvest\tx\n"
        self.assertEqual(layout.read_table(good), {("NS::S", "m_health"): (4, 4)})
        self.assertEqual(layout.read_table(None), {})
        for bad in (good + b"NS::S\tm_health\t0x8\t4\tharvest\ty\n", header + b"NS::S\tm_health\t4\n",
                    header + b"NS::S\tm_health\tzz\t4\th\tx\n", good + b"NS::S\tm_other\t0x4\t4\th\tx\n"):
            with self.assertRaises(layout.Held):
                layout.read_table(bad)


class Abstract(unittest.TestCase):
    def test_abstract_safe_measures_abstract_and_rejects_indirect_vbase(self):
        abs_hdr = b"class Base { public: virtual void draw() = 0; int b; };\nclass AbsSub : public Base { int x; };\n"
        _, psrc, _ = layout.probe(abs_hdr, "include/AbsSub.h", "AbsSub", abstract_safe=True)
        self.assertNotIn(b"__alignof", psrc)
        self.assertIn(b"#pragma pack(push)", psrc)
        _, measured = side(abs_hdr, "AbsSub", "include/AbsSub.h", abstract_safe=True)
        self.assertEqual((measured["size"], measured["align"]), (12, 4))
        pack_hdr = b"class Base { public: virtual void draw() = 0; int b; };\nclass AbsPack : public Base { char c; };\n"
        _, m_pack = side(pack_hdr, "AbsPack", "include/AbsPack.h", abstract_safe=True)
        self.assertEqual((m_pack["size"], m_pack["align"]), (12, 4))
        with self.assertRaises(layout.Held):
            layout.probe(b"struct V { double d; };\nclass DirectV : virtual V { virtual void f() = 0; };\n",
                         "include/DirectV.h", "DirectV", abstract_safe=True)
        v_hdr = (b"struct V { double d; };\nstruct M : virtual V {};\n"
                 b"class AbsV : public M { public: virtual void draw() = 0; };\n")
        with self.assertRaises(layout.Held):
            side(v_hdr, "AbsV", "include/AbsV.h", abstract_safe=True)

    def test_the_plain_probe_of_an_abstract_class_does_not_compile(self):
        abs_hdr = b"class Base { public: virtual void draw() = 0; int b; };\nclass AbsSub : public Base { int x; };\n"
        friended, source, _ = layout.probe(abs_hdr, "include/AbsSub.h", "AbsSub")
        result = STORE.compile({"include/AbsSub.h": friended, "t.cpp": source}, "t.cpp", FLAGS)
        self.assertIsNone(result["object"])
        self.assertIn("C2259", result["output"])

    def test_abstract_safe_witness_evaluates_member_use(self):
        import hashlib
        header = b"class AbsW { public: virtual void f() = 0; int pad; int a; };\n"
        unit = b'#include "AbsW.h"\nint use_a(AbsW *p) { return p->a; }\n'
        flags = FLAGS
        head = STORE.object({"include/AbsW.h": header, "src/t.cpp": unit}, "src/t.cpp", flags)
        control, moved = witness.plan(header, "AbsW", "member", "a", "include/AbsW.h", abstract_safe=True)
        ctrl = STORE.object({"include/AbsW.h": control, "src/t.cpp": unit}, "src/t.cpp", flags)
        mv = STORE.object({"include/AbsW.h": moved, "src/t.cpp": unit}, "src/t.cpp", flags)
        _, syms, _ = witness._coff(head)
        sym = next(s[1] for s in syms if s[1].startswith("?use_a@@") and s[3] > 0)
        atom = {"header": "include/AbsW.h", "qualified_class": "AbsW", "kind": "member", "identity": "a",
                "after": {"offset": 8, "width": 4}}
        row = {"rva": 0x1000, "path": "src/t.cpp", "symbol": sym, "head_object": hashlib.sha256(head).hexdigest(),
               "before": {"credited": False}, "after": {"credited": True, "proof": True, "status": "MATCH"}}
        record = witness.evaluate(atom, row, head, ctrl, mv, sym)
        self.assertEqual((record["witness"]["size"], record["witness"]["align"]), (16, 4))


class Kept(unittest.TestCase):
    def test_vslot_real_vc71_proves_primary_secondary_stdcall_and_rejects_nonvirtual(self):
        base_hdr = (
            b"struct S1 { virtual void s0(); virtual void refresh(int *p); virtual int __stdcall tick(int a); };\n"
            b"struct S2 { virtual void init(); virtual void reset(); };\n"
            b"class Sub : public S1, public S2 { public: int x; };\n"
        )
        head_hdr = (
            b"struct S1 { virtual void s0(); virtual void refresh(int *p); virtual int __stdcall tick(int a); };\n"
            b"struct S2 { virtual void init(); virtual void reset(); };\n"
            b"class Sub : public S1, public S2 { public: virtual void refresh(int *p); virtual int __stdcall tick(int a); virtual void reset(); int x; };\n"
        )
        b_inv = layout.inventory(base_hdr, "Sub")
        h_inv = layout.inventory(head_hdr, "Sub")
        added = layout.added_virtual_overrides(b_inv, h_inv)
        self.assertEqual(added, [
            "virtual void refresh(int *p);",
            "virtual int __stdcall tick(int a);",
            "virtual void reset();",
        ])
        parsed = [layout.parse_virtual_override(s) for s in added]
        self.assertTrue(all(parsed))
        # Verify vslot_probe puts __stdcall inside the PMF parentheses
        _, probe_src = layout.vslot_probe(head_hdr, "include/Sub.h", "Sub", parsed)
        self.assertIn(b"int (__stdcall Sub::**out)(int a)", probe_src)

        b_slots = layout.measure_vslots(bytes.fromhex("4c010b00009a036b3a03000022000000000000002e6472656374766500000000000000002a000000cc010000000000000000000000000000000a10002e6465627567245300000000000000006c000000f6010000000000000000000000000000400010422e6461746100000000000000000000000c000000620200006e0200000000000003000000400030c02e746578740000000000000000000000050000008c020000000000000000000000000000201010602e7465787400000000000000000000000900000091020000000000000000000000000000201010602e746578740000000000000000000000110000009a020000ab0200000000000001000000201010602e64656275672446000000000000000010000000b5020000c50200000000000001000000401010422e74657874000000000000000000000011000000cf020000e00200000000000001000000201010602e64656275672446000000000000000010000000ea020000fa0200000000000001000000401010422e7465787400000000000000000000001200000004030000160300000000000001000000201010602e6465627567244600000000000000001000000020030000300300000000000001000000401010422f44454641554c544c49423a224c49424322202f44454641554c544c49423a224f4c444e414d45532220020000002c00090000000000255a3a5c746d705c76635f76736c6f745f686e6a37377478715c7375625f626173652e6f626a380013100102000006000d000a00050c0d000a00050c214d6963726f736f667420285229204f7074696d697a696e6720436f6d70696c6572000000000000000000000000000000000000150000000600040000001a0000000600080000001f00000006008b01ff60048b4424048b00ff60088b442404b90000000033d28908895004c3050000000f000000060000000000110000000000000001000000000000001500000007008b442404b90000000033d28908895004c30500000012000000060000000000110000000000000001000000000000001a00000007008b4424046a04b9000000005a8908895004c3070000000f000000060000000000120000000000000001000000000000001f00000007002e66696c6500000000000000feff000067017375625f626173652e63707000000000000040636f6d702e6964050c6000ffff0000030040666561742e303001000000ffff000003002e64726563747665000000000100000003012a00000000000000000000000000000000002e64656275672453000000000200000003016c00000000000000000000000000000000002e64617461000000000000000300000003010c0000000300000000000000000000000000000000000400000008000000030000000200000000003e000000040000000300000002000000000079000000000000000300000002002e74657874000000000000000400000003010500000000000000b57d82a200000200000000000000b6000000000000000400200002002e74657874000000000000000500000003010900000000000000e75b3cfa00000200000000000000c1000000000000000500200002002e7465787400000000000000060000000301110000000100000095bae76a00000200000000000000cc000000000000000600200002002e64656275672446000000000700000003011000000001000000000000000600050000002e7465787400000000000000080000000301110000000100000095bae76a0000020000000000000002010000000000000800200002002e64656275672446000000000900000003011000000001000000000000000800050000002e74657874000000000000000a000000030112000000010000003be012570000020000000000000036010000000000000a00200002002e64656275672446000000000b00000003011000000001000000000000000a0005000000690100003f5f5f62666d655f76736c6f745f6b6565705f3065656437636430646534655f3240403350364158504150385375624040414558585a405a41003f5f5f62666d655f76736c6f745f6b6565705f3065656437636430646534655f314040335036415850415038537562404041474848405a405a41003f5f5f62666d655f76736c6f745f6b6565705f3065656437636430646534655f3040403350364158504150385375624040414558504148405a405a41003f3f5f39402442334145003f3f5f39402442374147003f7630405f5f62666d655f76736c6f745f3065656437636430646534654040534158504150385375624040414558504148405a405a003f7631405f5f62666d655f76736c6f745f306565643763643064653465404053415850415038537562404041474848405a405a003f7632405f5f62666d655f76736c6f745f3065656437636430646534654040534158504150385375624040414558585a405a00"), "include/Sub.h", "Sub", 3)
        h_slots = layout.measure_vslots(bytes.fromhex("4c010b00009a036b3a03000022000000000000002e6472656374766500000000000000002a000000cc010000000000000000000000000000000a10002e6465627567245300000000000000006c000000f6010000000000000000000000000000400010422e6461746100000000000000000000000c000000620200006e0200000000000003000000400030c02e746578740000000000000000000000050000008c020000000000000000000000000000201010602e7465787400000000000000000000000900000091020000000000000000000000000000201010602e746578740000000000000000000000110000009a020000ab0200000000000001000000201010602e64656275672446000000000000000010000000b5020000c50200000000000001000000401010422e74657874000000000000000000000011000000cf020000e00200000000000001000000201010602e64656275672446000000000000000010000000ea020000fa0200000000000001000000401010422e7465787400000000000000000000001200000004030000160300000000000001000000201010602e6465627567244600000000000000001000000020030000300300000000000001000000401010422f44454641554c544c49423a224c49424322202f44454641554c544c49423a224f4c444e414d45532220020000002c00090000000000255a3a5c746d705c76635f76736c6f745f686e6a37377478715c7375625f686561642e6f626a380013100102000006000d000a00050c0d000a00050c214d6963726f736f667420285229204f7074696d697a696e6720436f6d70696c6572000000000000000000000000000000000000150000000600040000001a0000000600080000001f00000006008b01ff60048b4424048b00ff60088b442404b90000000033d28908895004c3050000000f000000060000000000110000000000000001000000000000001500000007008b442404b90000000033d28908895004c30500000012000000060000000000110000000000000001000000000000001a00000007008b4424046a04b9000000005a8908895004c3070000000f000000060000000000120000000000000001000000000000001f00000007002e66696c6500000000000000feff000067017375625f686561642e63707000000000000040636f6d702e6964050c6000ffff0000030040666561742e303001000000ffff000003002e64726563747665000000000100000003012a00000000000000000000000000000000002e64656275672453000000000200000003016c00000000000000000000000000000000002e64617461000000000000000300000003010c0000000300000000000000000000000000000000000400000008000000030000000200000000003e000000040000000300000002000000000079000000000000000300000002002e74657874000000000000000400000003010500000000000000b57d82a200000200000000000000b6000000000000000400200002002e74657874000000000000000500000003010900000000000000e75b3cfa00000200000000000000c1000000000000000500200002002e7465787400000000000000060000000301110000000100000095bae76a00000200000000000000cc000000000000000600200002002e64656275672446000000000700000003011000000001000000000000000600050000002e7465787400000000000000080000000301110000000100000095bae76a0000020000000000000002010000000000000800200002002e64656275672446000000000900000003011000000001000000000000000800050000002e74657874000000000000000a000000030112000000010000003be012570000020000000000000036010000000000000a00200002002e64656275672446000000000b00000003011000000001000000000000000a0005000000690100003f5f5f62666d655f76736c6f745f6b6565705f3065656437636430646534655f3240403350364158504150385375624040414558585a405a41003f5f5f62666d655f76736c6f745f6b6565705f3065656437636430646534655f314040335036415850415038537562404041474848405a405a41003f5f5f62666d655f76736c6f745f6b6565705f3065656437636430646534655f3040403350364158504150385375624040414558504148405a405a41003f3f5f39402442334145003f3f5f39402442374147003f7630405f5f62666d655f76736c6f745f3065656437636430646534654040534158504150385375624040414558504148405a405a003f7631405f5f62666d655f76736c6f745f306565643763643064653465404053415850415038537562404041474848405a405a003f7632405f5f62666d655f76736c6f745f3065656437636430646534654040534158504150385375624040414558585a405a00"), "include/Sub.h", "Sub", 3)
        self.assertTrue(layout.verify_vslots(b_slots, h_slots))
        fake = {"size": 12, "align": 4, "members": {"x": {"offset": 8, "width": 4, "type": "int"}}}
        rec = layout.atoms("include/Sub.h", "Sub", b_inv, fake, h_inv, fake, verified_overrides=True)
        self.assertTrue(rec["compatible_shape"])
        self.assertEqual(rec["atoms"], [])

        # Without verified_overrides, still emits slot atom
        rec_unv = layout.atoms("include/Sub.h", "Sub", b_inv, fake, h_inv, fake, verified_overrides=False)
        self.assertEqual([a["kind"] for a in rec_unv["atoms"]], ["slot"])

        # Negative control: non-virtual base -> virtual head MUST fail verify_vslots
        nv_b = layout.measure_vslots(bytes.fromhex("4c010500009a036bae01000011000000000000002e6472656374766500000000000000002a000000dc000000000000000000000000000000000a10002e6465627567245300000000000000006b00000006010000000000000000000000000000400010422e6461746100000000000000000000000400000071010000750100000000000001000000400030c02e7465787400000000000000000000000b0000007f0100008a0100000000000001000000201010602e6465627567244600000000000000001000000094010000a40100000000000001000000401010422f44454641554c544c49423a224c49424322202f44454641554c544c49423a224f4c444e414d45532220020000002b00090000000000245a3a5c746d705c76635f76736c6f745f686e6a37377478715c6e765f626173652e6f626a380013100102000006000d000a00050c0d000a00050c214d6963726f736f667420285229204f7074696d697a696e6720436f6d70696c6572000000000000000000000d00000006008b442404c70000000000c3060000000e0000000600000000000b0000000000000001000000000000000d00000007002e66696c6500000000000000feff000067016e765f626173652e6370700000000000000040636f6d702e6964050c6000ffff0000030040666561742e303001000000ffff000003002e64726563747665000000000100000003012a00000000000000000000000000000000002e64656275672453000000000200000003016b00000000000000000000000000000000002e64617461000000000000000300000003010400000001000000000000000000000000000000000004000000000000000300000002002e74657874000000000000000400000003010b000000010000005bfa1193000002000000000000003d00000000000000040020000200000000006f000000000000000000200002002e64656275672446000000000500000003011000000001000000000000000400050000007e0000003f5f5f62666d655f76736c6f745f6b6565705f3031656231316138383635385f3040403350364158504150384e564040414558585a405a41003f7630405f5f62666d655f76736c6f745f3031656231316138383635384040534158504150384e564040414558585a405a003f666f6f4042404051414558585a00"), "include/NV.h", "NV", 1)
        nv_h = layout.measure_vslots(bytes.fromhex("4c010600019a036bdb01000013000000000000002e6472656374766500000000000000002a00000004010000000000000000000000000000000a10002e6465627567245300000000000000006b0000002e010000000000000000000000000000400010422e64617461000000000000000000000004000000990100009d0100000000000001000000400030c02e74657874000000000000000000000005000000a7010000000000000000000000000000201010602e7465787400000000000000000000000b000000ac010000b70100000000000001000000201010602e64656275672446000000000000000010000000c1010000d10100000000000001000000401010422f44454641554c544c49423a224c49424322202f44454641554c544c49423a224f4c444e414d45532220020000002b00090000000000245a3a5c746d705c76635f76736c6f745f686e6a37377478715c6e765f686561642e6f626a380013100102000006000d000a00050c0d000a00050c214d6963726f736f667420285229204f7074696d697a696e6720436f6d70696c6572000000000000000000001000000006008b01ff60048b442404c70000000000c3060000000d0000000600000000000b0000000000000001000000000000001000000007002e66696c6500000000000000feff000067016e765f686561642e6370700000000000000040636f6d702e6964050c6000ffff0000030040666561742e303001000000ffff000003002e64726563747665000000000100000003012a00000000000000000000000000000000002e64656275672453000000000200000003016b00000000000000000000000000000000002e64617461000000000000000300000003010400000001000000000000000000000000000000000004000000000000000300000002002e74657874000000000000000400000003010500000000000000b57d82a2000002000000000000003d000000000000000400200002002e74657874000000000000000500000003010b000000010000005bfa11930000020000000000000048000000000000000500200002002e64656275672446000000000600000003011000000001000000000000000500050000007a0000003f5f5f62666d655f76736c6f745f6b6565705f3031656231316138383635385f3040403350364158504150384e564040414558585a405a41003f3f5f39402442334145003f7630405f5f62666d655f76736c6f745f3031656231316138383635384040534158504150384e564040414558585a405a00"), "include/NV.h", "NV", 1)
        self.assertFalse(layout.verify_vslots(nv_b, nv_h))

        # Negative parser controls: pure virtual, inline body, destructor, default arg
        for bad in ("virtual void f() = 0;", "virtual void f() {}", "virtual ~Sub();", "virtual void f(int x = 0);"):
            self.assertIsNone(layout.parse_virtual_override(bad), bad)

        # Removed or reordered virtual returns None from added_virtual_overrides
        self.assertIsNone(layout.added_virtual_overrides(h_inv, b_inv))
        reordered = dict(h_inv, virtuals=list(reversed(h_inv["virtuals"])))
        self.assertIsNone(layout.added_virtual_overrides(h_inv, reordered))

    def test_base_clause_with_substring_name_and_inline_virtual_and_head_only_change(self):
        import h5_evidence
        # Sol P1 #1: Widget : public ParentWidget must NOT truncate bases at substring 'Widget'
        w_a = b"class Widget : public ParentWidget { public: int x; };\n"
        w_b = b"class Widget : public OtherWidget { public: int x; };\n"
        inv_a = layout.inventory(w_a, "Widget")
        inv_b = layout.inventory(w_b, "Widget")
        self.assertEqual(inv_a["bases"], ": public ParentWidget")
        self.assertEqual(inv_b["bases"], ": public OtherWidget")
        self.assertEqual(h5_evidence.changed_classes(w_a, w_b), ["Widget"])
        fake = {"size": 4, "align": 4, "members": {"x": {"offset": 0, "width": 4, "type": "int"}}}
        rec = layout.atoms("include/W.h", "Widget", inv_a, fake, inv_b, fake, verified_overrides=True)
        self.assertIn("base", [a["kind"] for a in rec["atoms"]])

        # Opus P2 #1: inline virtual must be recorded in virtuals (never silently dropped)
        iv_a = layout.inventory(b"class C { public: virtual void a(); };\n", "C")
        iv_b = layout.inventory(b"class C { public: virtual void a(); inline virtual void b() {} };\n", "C")
        self.assertEqual(len(iv_b["virtuals"]), 2)
        rec_iv = layout.atoms("include/C.h", "C", iv_a, fake, iv_b, fake, verified_overrides=False)
        self.assertIn("slot", [a["kind"] for a in rec_iv["atoms"]])


if __name__ == "__main__":
    unittest.main()
