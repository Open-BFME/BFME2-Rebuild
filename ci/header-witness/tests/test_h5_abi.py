"""The exact MSVC member encodings, calling conventions and receiver binding of h5_witness.py, and the instruction
forms the retype counterfactual reads."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import h5_layout as layout  # noqa: E402
import h5_witness as witness  # noqa: E402
from h5_witness import Held  # noqa: E402


class Encodings(unittest.TestCase):
    def test_member_encodings_bind_this_and_the_calling_convention(self):
        cases = {
            "?get@Q@@QBEHXZ": ("__thiscall", "ECX", "const"),            # QBE public const __thiscall
            "?run@Q@@UAEXXZ": ("__thiscall", "ECX", ""),                 # UAE public virtual
            "?set@Q@@IAEXH@Z": ("__thiscall", "ECX", ""),                # IAE protected
            "?put@Q@@AAEXH@Z": ("__thiscall", "ECX", ""),                # AAE private
            "?add@Q@@MAEXH@Z": ("__thiscall", "ECX", ""),                # MAE protected virtual
            "?old@Q@@EAEXXZ": ("__thiscall", "ECX", ""),                 # EAE private virtual
            "?fast@Q@@QAIXHH@Z": ("__fastcall", "ECX", ""),              # QAI public __fastcall
            "?vfast@Q@@UAIXH@Z": ("__fastcall", "ECX", ""),              # UAI public virtual __fastcall
            "?std@Q@@QAGXH@Z": ("__stdcall", ("stack", 0), ""),          # QAG stack this
            "?cdl@Q@@QAAXH@Z": ("__cdecl", ("stack", 0), ""),            # QAA stack this
            "?vol@Q@@QCEXXZ": ("__thiscall", "ECX", "volatile"),
            "?cv@Q@@QDEXXZ": ("__thiscall", "ECX", "const volatile"),
        }
        for symbol, (call, this, cv) in cases.items():
            with self.subTest(symbol=symbol):
                abi = witness.function_abi(symbol)
                self.assertEqual((abi["call"], abi["this"], witness.CV[abi["this_cv"]]), (call, this, cv))
                self.assertTrue(abi["member"])

    def test_static_far_and_unknown_encodings_hold(self):
        for symbol in ("?s@Q@@SAXXZ", "?k@Q@@KAXXZ", "?c@Q@@CAXXZ", "?far@Q@@RAEXXZ", "?bad@Q@@QAZXXZ",
                       "?v@Q@@QAEXHZ", "??1Q@@QAE@XZ", "??4Q@@QAEAAV0@ABV0@@Z", "?x@@3HA", "plain"):
            with self.subTest(symbol=symbol), self.assertRaises(Held):
                witness.function_abi(symbol)

    def test_constructors_and_template_instances_are_named_for_their_sinks(self):
        abi = witness.function_abi("??0Sink@@QAE@PAUBar@@@Z")
        self.assertEqual((witness.undecorated("??0Sink@@QAE@PAUBar@@@Z"), abi["this"], abi["result"]),
                         ("Sink::Sink", "ECX", None))
        self.assertEqual(witness.encode(abi["params"][0]), "PAUBar@@")
        self.assertEqual(witness.undecorated("??$take@H@@YAXPAUBar@@@Z"), "take<int>")
        self.assertEqual(witness._base_name("NS::Box<Pair<int,char> >::put"), "NS::Box::put")
        self.assertEqual(witness._plain_callee("Sink::Sink(Bar *)"), "Sink::Sink")
        self.assertEqual(witness._plain_callee("void __thiscall Box<int>::put(Bar *)"), "Box::put")
        relocs = ((1, 20, "??0Sink@@QAE@PAUBar@@@Z"), (6, 20, "??$take@H@@YAXPAUBar@@@Z"))
        entry = ("src/t.cpp", 3, "C2664", "'Sink::Sink(Bar *)' : cannot convert parameter 1 from 'void *' to 'Bar *'")
        self.assertEqual(witness.bind_sink(entry, "?f@@YAXXZ", relocs, "PAUBar@@", 3),
                         {"kind": "param", "callee": "??0Sink@@QAE@PAUBar@@@Z", "index": 0})
        entry = ("src/t.cpp", 3, "C2664", "'take' : cannot convert parameter 1 from 'void *' to 'Bar *'")
        self.assertEqual(witness.bind_sink(entry, "?f@@YAXXZ", relocs, "PAUBar@@", 3)["callee"],
                         "??$take@H@@YAXPAUBar@@@Z")
        for code, message in (("C2665", "'take' : none of the 2 overloads can convert"),
                              ("C2039", "'get' : is not a member of 'Bar'"),
                              ("C2440", "'=' : cannot convert from 'void *' to 'Bar *'")):
            with self.subTest(code=code), self.assertRaises(Held):
                witness.bind_sink(("src/t.cpp", 3, code, message), "?f@@YAXXZ", relocs, "PAUBar@@", 3)
        base_only = ((1, 20, "?take@@YAXPAUBase2@@@Z"),)
        entry = ("src/t.cpp", 3, "C2664", "'take' : cannot convert parameter 1 from 'void *' to 'Sub *'")
        with self.assertRaisesRegex(Held, "exact head type"):
            witness.bind_sink(entry, "?f@@YAXXZ", base_only, "PAUSub@@", 3)

    def test_fastcall_parameters_take_ecx_then_edx_when_register_eligible(self):
        abi = witness.function_abi("?f@@YIXNPAVQ@@@Z")               # void __fastcall f(double, Q*)
        self.assertEqual(abi["slots"], (("stack", 0), ("reg", "ECX")))
        abi = witness.function_abi("?g@@YIXHPAVQ@@H@Z")              # void __fastcall g(int, Q*, int)
        self.assertEqual(abi["slots"], (("reg", "ECX"), ("reg", "EDX"), ("stack", 0)))
        abi = witness.function_abi("?h@@YIX_JHH@Z")                  # __int64 skips to the stack
        self.assertEqual(abi["slots"], (("stack", 0), ("reg", "ECX"), ("reg", "EDX")))
        abi = witness.function_abi("?m@Q@@QAIXHH@Z")                 # QAI: this ECX, first eligible EDX
        self.assertEqual((abi["this"], abi["slots"]), ("ECX", (("reg", "EDX"), ("stack", 0))))
        abi = witness.function_abi("?c@@YAXHN_NPAX@Z")               # __cdecl: dword stack slots
        self.assertEqual(abi["slots"], (("stack", 0), ("stack", 1), ("stack", 3), ("stack", 4)))

    def test_hidden_return_pointers_are_bound_or_held(self):
        abi = witness.function_abi("?r@Q@@QAE?AVBar@@XZ")             # __thiscall: sret on the stack, this in ECX
        self.assertEqual((abi["sret"], abi["this"]), (True, "ECX"))
        abi = witness.function_abi("?r@Q@@QAE?AVBar@@H@Z")
        self.assertEqual(abi["slots"], (("stack", 1),))
        for symbol in ("?r@Q@@QAI?AVBar@@XZ", "?r@Q@@UAI?AUBar@@H@Z", "?r@@YI?AVBar@@H@Z"):
            with self.subTest(symbol=symbol), self.assertRaisesRegex(Held, "by value"):
                witness.function_abi(symbol)

    def test_type_identities_spell_back_as_declarators(self):
        cases = {"H": "int x", "$$BY03H": "int x[4]", "$$BY112M": "float x[2][3]", "PAX": "void * x",
                 "PBX": "const void * x", "QAX": "void * const x", "P6AXH@Z": "void (* x)(int)",
                 "P6GHHN@Z": "int (__stdcall * x)(int, double)", "P8Ty@NS@@BEHH@Z": "int (NS::Ty::* x)(int) const",
                 "PQTy@NS@@H": "int NS::Ty::* x", "W4E@NS@@": "enum NS::E x", "$$BY02PAUTy@NS@@":
                 "struct NS::Ty * x[3]", "PAPAUPlain@@": "struct Plain * * x", "_N": "bool x",
                 "PAV?$Holder@H@@": "class Holder<int> * x"}
        for tid, expected in cases.items():
            with self.subTest(tid=tid):
                self.assertEqual(witness.spell(witness.decode_type(tid), "x"), expected)
        self.assertEqual(witness.spell(witness.decode_type("PAUPlain@@"), "x", tags=False), "Plain * x")
        for unnameable in ("PAUAnon@?A0x@@", "PAU<unnamed-tag>@@", "PAU__unnamed@@", "PAV?$Holder@?A0x12345678@@"):
            with self.subTest(tid=unnameable), self.assertRaises(Held):
                witness.decode_type(unnameable)
        self.assertEqual(witness.normal_tid("PAUAnon@?A0x6d8b2f2e@@"), "PAUAnon@?A0x@@")


class Declarators(unittest.TestCase):
    def test_one_function_or_member_function_pointer_is_a_data_member(self):
        named = {"void (*m_cb)(int);": "m_cb", "int (__stdcall *m_cb)(int, double);": "m_cb",
                 "void (__fastcall *m_cb)(Plain *);": "m_cb", "int (NS::Ty::*m_pmf)(int) const;": "m_pmf",
                 "int NS::Ty::*m_pdm;": "m_pdm", "void *const m_p;": "m_p"}
        for statement, name in named.items():
            with self.subTest(statement=statement):
                self.assertEqual(witness._declared_name(statement), name)
        for statement in ("void f(int x);", "virtual void g();", "Foo();", "int (*fn(int))(int);",
                          "void (*a)(int), (*b)(int);", "static void (*s)(int);", "void (*m)(void (*)(int));",
                          "int a : 3;", "int a, b;"):
            with self.subTest(statement=statement):
                self.assertIsNone(witness._declared_name(statement))


def code(*parts):
    return bytes.fromhex("".join(parts))


class Instructions(unittest.TestCase):
    def test_the_decoder_reads_lengths_operands_and_branch_targets(self):
        found = witness.decode(code("8b4c2404", "d94108", "f30f114110", "8d4108", "e800000000", "75f0", "c3"))
        self.assertEqual([(i.at, i.size) for i in found], [(0, 4), (4, 3), (7, 5), (12, 3), (15, 5), (20, 2), (22, 1)])
        self.assertEqual((found[0].base, found[0].disp, found[1].base, found[1].disp), ("ESP", 4, "ECX", 8))
        self.assertEqual(found[5].target, 22 - 16)
        with self.assertRaises(Held):
            witness.decode(code("0f0b0f"))

    def test_only_the_exact_float_forms_count(self):
        allowed = ["d94108", "d95908", "dd4108", "d84108", "dc4108", "f30f104108", "f20f584108", "660f2e4108",
                   "0f2e4108", "0f284108", "f30f2c4108"]
        refused = ["d94908", "da4108", "db4108", "de4108", "df4108", "f30f2a4108", "0f5b4108", "0f6f4108",
                   "8b4108", "d9c1", "660f6f4108"]
        for hexed in allowed:
            with self.subTest(allowed=hexed):
                self.assertTrue(witness.float_access(witness.decode(code(hexed))[0]))
        for hexed in refused:
            with self.subTest(refused=hexed):
                self.assertFalse(witness.float_access(witness.decode(code(hexed))[0]))

    def test_a_stack_receiver_is_bound_only_through_its_exact_slot(self):
        symbol = "?f@@YAMPAVQ@@@Z"                                   # float __cdecl f(Q *)
        control = code("8b442404", "d94008", "c3")
        moved = code("8b442404", "d94010", "c3")
        self.assertEqual(witness.float_sites(control, moved, symbol, "Q", 8, 4), 1)
        pushed = code("56", "8b742408", "d94608", "5e", "c3")       # one push: the slot is [esp+8]
        self.assertEqual(witness.float_sites(pushed, pushed[:7] + b"\x10" + pushed[8:], symbol, "Q", 8, 4), 1)
        wrong = code("8b442408", "d94008", "c3")                    # the second stack slot is not the receiver
        with self.assertRaisesRegex(Held, "unbound register"):
            witness.float_sites(wrong, wrong[:6] + b"\x10" + wrong[7:], symbol, "Q", 8, 4)
        stack_this = "?g@Q@@QAGMXZ"                                 # QAG: this on the stack
        self.assertEqual(witness.float_sites(control, moved, stack_this, "Q", 8, 4), 1)

    def test_lea_immediates_integer_forms_and_foreign_offsets_hold(self):
        symbol = "?f@Q@@QBEMXZ"
        with self.assertRaisesRegex(Held, "LEA"):
            witness.float_sites(code("8d4108c3"), code("8d4110c3"), symbol, "Q", 8, 4)
        with self.assertRaisesRegex(Held, "non-float"):
            witness.float_sites(code("8b4108c3"), code("8b4110c3"), symbol, "Q", 8, 4)
        with self.assertRaisesRegex(Held, "outside"):
            witness.float_sites(code("d94114c3"), code("d9411cc3"), symbol, "Q", 8, 4)
        with self.assertRaisesRegex(Held, "immediate"):
            witness.float_sites(code("c7410800000000c3"), code("c7410800000001c3"), symbol, "Q", 8, 4)
        with self.assertRaisesRegex(Held, "no float access"):
            witness.float_sites(code("c3"), code("c3"), symbol, "Q", 8, 4)

    def test_a_value_flows_only_inside_one_basic_block_into_the_exact_slot(self):
        symbol = "?s@Q@@QAEXXZ"                                       # __thiscall
        callee = "?take@@YAXPAUBar@@@Z"
        body = code("8b4104", "50", "e800000000", "83c404", "c3")
        relocs = ((5, 20, callee),)
        sink = {"kind": "param", "callee": callee, "index": 0}
        self.assertEqual(witness.value_sink(body, relocs, symbol, "Q", 4, 4, sink), 4)
        clobbered = code("8b4104", "b801000000", "50", "e800000000", "83c404", "c3")
        with self.assertRaises(Held):
            witness.value_sink(clobbered, ((10, 20, callee),), symbol, "Q", 4, 4, sink)
        joined = code("8b4104", "7400", "50", "e800000000", "83c404", "c3")   # a branch target splits the block
        with self.assertRaises(Held):
            witness.value_sink(joined, ((7, 20, callee),), symbol, "Q", 4, 4, sink)
        self.assertEqual(witness.value_sink(code("8b4104c3"), (), "?r@Q@@QAEPAUBar@@XZ", "Q", 4, 4,
                                            {"kind": "return"}), 3)
        member = "?get@Bar@@QBEHXZ"
        self.assertEqual(witness.value_sink(code("8b4904", "e900000000"), ((4, 20, member),), "?v@Q@@QAEHXZ", "Q", 4,
                                            4, {"kind": "this", "callee": member}), 3)

    def test_cfg_receiver_does_not_leak_across_ret_and_8bit_high_regs_clobber_enclosing_gpr(self):
        # 8-bit AH/CH/DH/BH must clobber EAX/ECX/EDX/EBX, never ESP/EBP/ESI/EDI.
        mov_ch_dl = witness.decode(code("88d5"))[0]
        self.assertEqual(witness._writes(mov_ch_dl), {"ECX"})
        setne_bh = witness.decode(code("0f95c7"))[0]
        self.assertEqual(witness._writes(setne_bh), {"EBX"})
        # 16-bit MOV (0x66 prefix) does not copy a 32-bit pointer receiver.
        ins16 = witness.decode(code("668bc1", "8b4010", "c3"))
        states16 = witness.receiver_states(ins16, witness.function_abi("?f@Q@@QAEHXZ"), "Q")
        self.assertNotIn("EAX", states16[1])
        # CFG leak across `ret 4` (Neon P0-4): branch 1 copies this->EAX then `ret 4`;
        # branch 2 is jumped to from entry (where EAX is NOT this) and loads [eax+0x10] into Sink.
        callee = "?Sink@@YAHPAUTarget@@@Z"
        # 0x00: 85c0 (test eax,eax); 0x02: 74 05 (jz +5 -> 0x09);
        # 0x04: 8bc1 (mov eax,ecx); 0x06: c2 04 00 (ret 4);
        # 0x09: 8b4010 (mov eax,[eax+0x10]); 0x0c: 50 (push eax); 0x0d: e8 00000000 (call Sink); 0x12: 83c404; 0x15: c3
        spoof = code("85c0", "7405", "8bc1", "c20400", "8b4010", "50", "e800000000", "83c404", "c3")
        relocs = ((0x0e, 20, callee),)
        sink = {"kind": "param", "callee": callee, "index": 0}
        with self.assertRaises(Held):
            witness.value_sink(spoof, relocs, "?f@Q@@QAEHH@Z", "Q", 0x10, 4, sink)
        # Coupling to shifted_sites: even with valid ECX load at 0x00, an allowed_loads set excluding 0x00 holds.
        good = code("8b4104", "50", "e800000000", "83c404", "c3")
        self.assertEqual(witness.value_sink(good, ((5, 20, callee),), "?s@Q@@QAEXXZ", "Q", 4, 4, sink,
                                            allowed_loads=frozenset({0})), 4)
        with self.assertRaises(Held):
            witness.value_sink(good, ((5, 20, callee),), "?s@Q@@QAEXXZ", "Q", 4, 4, sink,
                               allowed_loads=frozenset({0x20}))

    def test_elaborated_data_members_and_layout_risk_and_outside_edits(self):
        import h5_evidence as evidence
        self.assertEqual(witness._declared_name("struct RealType *m_unk0x10;"), "m_unk0x10")
        self.assertEqual(witness._declared_name("class GameWindow *m_tabButton;"), "m_tabButton")
        self.assertEqual(witness._declared_name("enum RealEnum m_unk0x14;"), "m_unk0x14")
        self.assertIsNone(witness._declared_name("struct RealType;"))
        self.assertIsNone(witness._declared_name("enum RealEnum;"))
        self.assertFalse(layout._layout_risk("struct RealType;", "Foo"))
        self.assertFalse(layout._layout_risk("enum RealEnum { A = 1 };", "Foo"))
        self.assertTrue(layout._layout_risk("enum RealEnum { A = 1 } m_var;", "Foo"))
        self.assertTrue(layout._layout_risk("struct RealType m_a, m_b;", "Foo"))
        self.assertTrue(layout._layout_risk("enum RealEnum m_bits : 3;", "Foo"))
        self.assertFalse(layout._layout_risk("struct RealType *getPtr();", "Foo"))
        # Top-level enum / static const and CRLF splices outside class bodies trigger outside_class_edits.
        self.assertTrue(evidence.outside_class_edits(b"enum { N = 4 };\nstruct S { int a[N]; };\n",
                                                     b"enum { N = 8 };\nstruct S { int a[N]; };\n"))
        self.assertTrue(evidence.outside_class_edits(b"static const int N = 4;\nstruct S { int a[N]; };\n",
                                                     b"static const int N = 8;\nstruct S { int a[N]; };\n"))
        self.assertTrue(evidence.outside_class_edits(b"#define N \\\r\n 4\r\nstruct S { int a; };\r\n",
                                                     b"#define N \\\r\n 8\r\nstruct S { int a; };\r\n"))
        # Phase-3 block comments before `#` and inside `#` directives are still layout directives.
        self.assertTrue(evidence.outside_class_edits(b"struct S { char a; int b; };\n",
                                                     b"/* */ #pragma pack(1)\nstruct S { char a; int b; };\n"))
        self.assertTrue(evidence.outside_class_edits(b"/* */ #define SZ 4\nstruct S { int a[SZ]; };\n",
                                                     b"/* */ #define SZ 100\nstruct S { int a[SZ]; };\n"))
        self.assertTrue(evidence.outside_class_edits(b"struct S { int a; };\n",
                                                     b'/* */ #include "Other.h"\nstruct S { int a; };\n'))
        self.assertTrue(evidence.outside_class_edits(b"#define SZ /*\n*/ 4\nstruct S { int a; };\n",
                                                     b"#define SZ /*\n*/ 8\nstruct S { int a; };\n"))
        self.assertEqual(witness._mask("/* */ #define FAKE class Derived : public Unrelated {\nstruct S {};\n").strip(),
                         "struct S {};")


class DeclarationUnit(unittest.TestCase):
    def test_only_preprocessor_lines_of_the_unit_are_kept_with_their_line_numbers(self):
        unit = (b'\xef\xbb\xbf// FUNCTION: x\n#include "A.h"\n#define TWO \\\n    2\nint f() { return TWO; }\n'
                b'#include "B.h"\n')
        _, source, _ = layout.probe(b"struct S { int a; };\n", "include/S.h", "S")
        hosted = layout.declaration_unit(unit, source)
        self.assertTrue(hosted.startswith(b"\xef\xbb\xbfstruct __bfme_layout_"))
        lines = hosted[3:].split(b"\n")
        self.assertEqual(lines[2:8], [b'#include "A.h"', b"#define TWO \\", b"    2", b"", b'#include "B.h"', b""])
        self.assertNotIn(b"int f()", hosted)


if __name__ == "__main__":
    unittest.main()
