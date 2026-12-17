"""Retype atoms end to end with recorded VC7.1 compiles (fixtures/retype-vc71.json, see vc71.py): the typedef
round trip (Step 1), the complete-diagnostic reverted compile (Step 2, Branch A error lines or Branch B clean float
code), the statement-scoped and whole-function W1-swapped-slot-2 proofs (3a-i, 3a-ii) and the value-bound sinks
(3b), with every bypass held."""
import hashlib
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "managed-nt2"))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import h5_evidence as evidence  # noqa: E402
import h5_layout as layout  # noqa: E402
import h5_witness as witness  # noqa: E402
import pool_protocol  # noqa: E402
import vc71  # noqa: E402

STORE = vc71.store("retype-vc71.json")
FLAGS = ["-O2", "-Gy", "-EHsc"]
H = "include/R.h"
BASE = b"""#ifndef R_H
#define R_H
struct Bar { int v; int get() const; };
struct Base2 { int q; };
struct Sub : Base2 { int s; };
void take(Bar *p);
void takeBase(Base2 *p);
enum Mode { MODE_A, MODE_B };
void setMode(Mode m);
class Foo
{
public:
    Foo();
    int m_pad;
    void *m_ptr;
    int m_count;
    int m_x;
    int m_mode;
    float m_f;
    void *m_sub;
    void send();
    Bar *getPtr();
    int value();
    void dead1();
    void dead2();
    void dead3();
    int dead4();
    void sendBase();
    void twice();
    void nine();
    void apply();
    Mode mode();
    bool isB();
    void bump();
    float getX() const;
    void cpy(const Foo &o);
    bool big() const;
    void lea(int **out);
};
struct Pre { int z[3]; };
struct Over : Pre, Foo { void viaSub(); };
#endif
"""
HEAD = (BASE.replace(b"    void *m_ptr;", b"    Bar *m_ptr;")
        .replace(b"    int m_count;", b"    unsigned int m_count;")
        .replace(b"    int m_x;", b"    float m_x;")
        .replace(b"    int m_mode;", b"    Mode m_mode;")
        .replace(b"    float m_f;", b"    int m_f;")
        .replace(b"    void *m_sub;", b"    Sub *m_sub;"))
UNITS = {
    "send": b"void Foo::send() { take(m_ptr); }\n",
    "getPtr": b"Bar *Foo::getPtr() { return m_ptr; }\n",
    "value": b"int Foo::value() { return m_ptr->get(); }\n",
    "dead1": b"void Foo::dead1() { if (0) take(m_ptr); }\n",
    "dead2": b"void Foo::dead2() { false ? take(m_ptr) : (void)0; }\n",
    "dead3": b"void Foo::dead3() { 0 && (take(m_ptr), 1); }\n",
    "dead4": b"int Foo::dead4() { return sizeof(take(m_ptr), 1); }\n",
    "viaSub": b"void Over::viaSub() { take(m_ptr); }\n",
    "sendBase": b"void Foo::sendBase() { takeBase(m_sub); }\n",
    "twice": b"void Foo::twice() { take(m_ptr); take(m_ptr); }\n",
    "nine": (b"void Foo::nine() { take(m_ptr); }\n"
             + b"".join(b"void extra%d(Foo *f) { take(f->m_ptr); }\n" % i for i in range(8))),
    "apply": b"void Foo::apply() { setMode(m_mode); }\n",
    "mode": b"Mode Foo::mode() { return m_mode; }\n",
    "isB": b"bool Foo::isB() { return m_mode == MODE_B; }\n",
    "bump": b"void Foo::bump() { m_x += 1.5f; }\n",
    "getX": b"float Foo::getX() const { return m_x; }\n",
    "cpy": b"void Foo::cpy(const Foo &o) { m_x = o.m_x; }\n",
    "big": b"bool Foo::big() const { return m_count > 5; }\n",
}
MEMBERS = {"send": "m_ptr", "getPtr": "m_ptr", "value": "m_ptr", "dead1": "m_ptr", "dead2": "m_ptr",
           "dead3": "m_ptr", "dead4": "m_ptr", "viaSub": "m_ptr", "sendBase": "m_sub", "twice": "m_ptr",
           "nine": "m_ptr", "apply": "m_mode", "mode": "m_mode", "isB": "m_mode", "bump": "m_x", "getX": "m_x",
           "cpy": "m_x", "big": "m_count"}


def path_of(name):
    return f"src/{name}.cpp"


def unit_of(name):
    return b'#include "R.h"\n' + UNITS[name]


def compile_unit(header, path, unit):
    return STORE.compile({H: header, path: unit}, path, FLAGS)


def probe_compile(side, header, probe):
    return STORE.object({H: header, "src/host.cpp": layout.host_unit(b'#include "R.h"\n', probe)}, "src/host.cpp",
                        FLAGS)


def tu_compile(header, paths):
    out = {}
    for path in paths:
        found = compile_unit(header, path, unit_of(Path(path).stem))
        if found["object"] is not None:
            out[path] = found["object"]
    return out


def tu_run(header, path, unit):
    found = compile_unit(header, path, unit)
    summary = pool_protocol.diagnostic_summary(path, found["output"], [H], {"request": "r", "profile": "p", "tu": path,
                                                                            "contract": "c", "source": "s"})
    return {"status": "compiled" if found["object"] is not None else "error", "object": found["object"],
            "summary": summary}


def row_for(name, *, credit="new"):
    path = path_of(name)
    head_obj = compile_unit(HEAD, path, unit_of(name))["object"]
    _, symbols, _ = witness._coff(head_obj)
    symbol = next(item[1] for item in symbols if item[1].startswith(f"?{name}@") and item[3] > 0)
    row = {"rva": 0x1000 + sorted(UNITS).index(name), "path": path, "symbol": symbol,
           "head_object": hashlib.sha256(head_obj).hexdigest(),
           "before": {"credited": credit != "new"}, "after": {"credited": True, "proof": True, "status": "MATCH"}}
    return row, head_obj


def judge(name, *, credit="new"):
    """H5 evidence for the head with one witness row; returns (reads of its member, holds of its member)."""
    row, head_obj = row_for(name, credit=credit)
    credited, proven = ([row], []) if credit == "new" else ([], [row])
    result = evidence.evidence(H, BASE, HEAD, credited, {row["path"]: head_obj}, probe_compile, tu_compile,
                               tu_run=tu_run, proven=proven, sources={row["path"]: unit_of(name)})
    member = MEMBERS[name]
    reads = [read for read in result["access"]["reads"] if read["identity"] == member]
    held = [item for item in result["held"] if item.startswith(f"Foo::{member}:")]
    return reads, held, result


class Atoms(unittest.TestCase):
    def test_each_changed_member_is_a_retype_atom_with_its_kinds(self):
        _, _, result = judge("send")
        kinds = {a["identity"]: (a["kind"], a["before"]["kind"], a["after"]["kind"]) for a in result["layout"]["atoms"]}
        self.assertEqual(kinds, {"m_ptr": ("retype", 9, 3), "m_count": ("retype", 1, 2), "m_x": ("retype", 1, 4),
                                 "m_mode": ("retype", 1, 7), "m_f": ("retype", 4, 1), "m_sub": ("retype", 9, 3)})
        self.assertTrue(result["layout"]["safe_off"])

    def test_a_degradation_always_holds(self):
        _, _, result = judge("send")
        self.assertTrue(any(item.startswith("Foo::m_f:") and "degradation" in item for item in result["held"]))


class BranchA(unittest.TestCase):
    def test_a_value_bound_c2664_argument_passes(self):
        reads, held, _ = judge("send")
        self.assertEqual(len(reads), 1, held)
        record = reads[0]
        self.assertEqual((record["kind"], record["transition"], record["disposition"], record["credit"]),
                         ("retype", [9, 3], "refine", "new"))
        self.assertEqual((record["witness"]["branch"], record["witness"]["codes"]), ("A", ["C2664"]))
        self.assertEqual(record["witness"]["sinks"][0]["kind"], "param")
        self.assertEqual(record["witness"]["steps"], ["1", "2", "3"])

    def test_a_value_bound_return_passes(self):
        reads, held, _ = judge("getPtr")
        self.assertEqual([r["witness"]["codes"] for r in reads], [["C2440"]], held)
        self.assertEqual(reads[0]["witness"]["sinks"][0]["kind"], "return")

    def test_a_value_bound_c2227_receiver_passes(self):
        reads, held, _ = judge("value")
        self.assertEqual([r["witness"]["codes"] for r in reads], [["C2227"]], held)
        self.assertEqual(reads[0]["witness"]["sinks"][0]["kind"], "this")

    def test_an_already_proven_witness_serves_a_monotonic_refinement(self):
        reads, held, _ = judge("send", credit="proven")
        self.assertEqual([r["credit"] for r in reads], ["proven"], held)

    def test_dead_code_and_subclass_bypasses_hold(self):
        for name in ("dead1", "dead2", "dead3", "dead4", "viaSub"):
            with self.subTest(name=name):
                reads, held, _ = judge(name)
                self.assertEqual(reads, [])
                self.assertTrue(held, name)

    def test_a_base_class_parameter_holds(self):
        reads, held, _ = judge("sendBase")
        self.assertEqual(reads, [])
        self.assertTrue(any("exact head type" in item for item in held), held)

    def test_an_ambiguous_same_line_multi_use_holds(self):
        reads, held, _ = judge("twice")
        self.assertEqual(reads, [])
        self.assertTrue(any("ambiguous" in item for item in held), held)

    def test_a_ninth_truncated_error_outside_the_span_holds(self):
        reverted = evidence.reverted_header(HEAD, "Foo", "m_ptr", "PAX", H, tags=True)
        run = tu_run(reverted, path_of("nine"), unit_of("nine"))
        self.assertEqual((run["summary"]["total_error_count"], len(run["summary"]["error_lines"])), (9, 8))
        self.assertFalse(run["summary"]["all_error_lines_captured"])
        output = compile_unit(reverted, path_of("nine"), unit_of("nine"))["output"]
        self.assertEqual(len(pool_protocol.safe_diagnostics(path_of("nine"), output, [H]).splitlines()), 8)
        reads, held, _ = judge("nine")
        self.assertEqual(reads, [])
        self.assertTrue(any("not completely captured" in item for item in held), held)

    def test_int_to_enum_needs_a_bound_call_or_return(self):
        for name in ("apply", "mode"):
            with self.subTest(name=name):
                reads, held, _ = judge(name)
                self.assertEqual([r["transition"] for r in reads], [[1, 7]], held)
        reads, held, _ = judge("isB")             # an unanchored literal comparison compiles either way
        self.assertEqual(reads, [])
        self.assertTrue(held)


class BranchB(unittest.TestCase):
    def test_int_to_float_single_and_compound_uses_pass(self):
        for name in ("getX", "bump"):
            with self.subTest(name=name):
                reads, held, _ = judge(name)
                self.assertEqual([(r["witness"]["branch"], r["transition"]) for r in reads], [("B", [1, 4])], held)
                self.assertGreaterEqual(reads[0]["witness"]["sites"], 1)

    def test_a_plain_copy_holds(self):
        reads, held, _ = judge("cpy")
        self.assertEqual(reads, [])
        self.assertTrue(held)


class Flips(unittest.TestCase):
    def test_a_signedness_flip_needs_a_newly_credited_witness_whose_bytes_change(self):
        reads, held, _ = judge("big")
        self.assertEqual([(r["disposition"], r["credit"], r["witness"]["counterfactual_changed"]) for r in reads],
                         [("flip", "new", True)], held)
        reads, held, _ = judge("big", credit="proven")
        self.assertEqual(reads, [])
        self.assertTrue(any("newly credited" in item for item in held), held)


class Diagnostics(unittest.TestCase):
    def summary(self, **changes):
        base = {"version": 1, "total_error_count": 1, "all_error_lines_captured": True, "unclassified_count": 0,
                "error_lines": [["src/send.cpp", 2, "C2664", "x"]]}
        base.update(changes)
        return base

    def test_complete_errors_need_every_line_classified_and_inside_the_span(self):
        self.assertEqual(evidence.complete_errors(self.summary(), "src/send.cpp", (2, 2)),
                         [("src/send.cpp", 2, "C2664", "x")])
        for bad in (self.summary(all_error_lines_captured=False), self.summary(unclassified_count=1),
                    self.summary(total_error_count=2), self.summary(total_error_count=0, error_lines=[]),
                    self.summary(error_lines=[["src/send.cpp", 9, "C2664", "x"]]),
                    self.summary(error_lines=[["include/R.h", 2, "C2664", "x"]]),
                    self.summary(error_lines=[["src/send.cpp", None, "C2664", "x"]]), None, {"version": 2}):
            with self.subTest(bad=bad), self.assertRaises(witness.Held):
                evidence.complete_errors(bad, "src/send.cpp", (2, 2))

    def test_an_error_without_a_location_is_unclassified(self):
        output = ("src\\send.cpp(2) : error C2664: 'take' : cannot convert parameter 1 from 'void *' to 'Bar *'\n"
                  "cl : Command line error D8003 : missing source filename\n"
                  "src\\send.cpp : error C2999: no line\n")
        summary = pool_protocol.diagnostic_summary("src/send.cpp", output, [H], {})
        self.assertEqual((summary["total_error_count"], summary["unclassified_count"], len(summary["error_lines"])),
                         (3, 2, 1))


class RoundTrip(unittest.TestCase):
    def test_the_base_type_is_resynthesized_and_checked_byte_for_byte(self):
        atom = {"qualified_class": "Foo", "identity": "m_ptr", "before": {"tid": "PAX"},
                "after": {"offset": 4, "width": 4, "tid": "PAUBar@@"}}
        reverted = evidence.round_trip(atom, H, HEAD, probe_compile, set())
        self.assertIn(b"typedef void * __bfme_rt_", reverted)
        self.assertEqual(reverted.count(b"\n"), HEAD.count(b"\n"))

    def test_function_and_member_function_pointers_round_trip_without_thiscall(self):
        header = (b"struct Plain { int f(int) const; };\nstruct P {\n    void (__stdcall *m_cb)(int, double);\n"
                  b"    int (Plain::*m_pmf)(int) const;\n    int m_arr[4];\n};\n")
        friended, source, inv = layout.probe(header, "include/P.h", "P")
        obj = STORE.object({"include/P.h": friended, "t.cpp": source}, "t.cpp", FLAGS)
        members = layout.measure(obj, "include/P.h", "P", inv)["members"]
        self.assertEqual({name: members[name]["tid"] for name in members},
                         {"m_cb": "P6GXHN@Z", "m_pmf": "P8Plain@@BEHH@Z", "m_arr": "$$BY03H"})

        def compile_p(side, data, probe):
            return STORE.object({"include/P.h": data, "t.cpp": probe}, "t.cpp", FLAGS)
        for name in members:
            with self.subTest(name=name):
                atom = {"qualified_class": "P", "identity": name, "before": {"tid": members[name]["tid"]},
                        "after": dict(members[name])}
                reverted = evidence.round_trip(atom, "include/P.h", header, compile_p, set())
                self.assertNotIn(b"__thiscall", reverted)
                self.assertEqual(reverted.count(b"\n"), header.count(b"\n"))

    def test_namespace_shadowing_is_caught_by_the_type_identity(self):
        shadow_base = (b"struct Inner { int a; };\nnamespace NS { struct Outer { struct Inner { int b; }; "
                       b"Inner *p; }; }\n")
        shadow_head = shadow_base.replace(b"Inner *p;", b"::Inner *p;")
        layout_base = layout.probe(shadow_base, "include/S.h", "NS::Outer")
        obj = STORE.object({"include/S.h": layout_base[0], "t.cpp": layout_base[1]}, "t.cpp", FLAGS)
        base_tid = layout.measure(obj, "include/S.h", "NS::Outer", layout_base[2])["members"]["p"]["tid"]
        self.assertEqual(base_tid, "PAUInner@Outer@NS@@")
        atom = {"qualified_class": "NS::Outer", "identity": "p", "before": {"tid": base_tid},
                "after": {"offset": 0, "width": 4, "tid": "PAUInner@@"}}

        def compile_shadow(side, header, probe):
            return STORE.object({"include/S.h": header, "t.cpp": probe}, "t.cpp", FLAGS)
        reverted = evidence.round_trip(atom, "include/S.h", shadow_head, compile_shadow, set())
        self.assertIn(b"NS::Outer::Inner", reverted)
        unnamed = dict(atom, before={"tid": "PAUAnon@?A0x@@"})
        with self.assertRaisesRegex(witness.Held, "round-trip"):
            evidence.round_trip(unnamed, "include/S.h", shadow_head, compile_shadow, set())

    def test_encode_preserves_pointee_const_and_pointer_array_sinks_unwrap_element(self):
        self.assertEqual(witness.encode(witness.decode_type("PBUPlain@@")), "PBUPlain@@")
        self.assertEqual(witness.encode(witness.decode_type("PAPBUPlain@@")), "PAPBUPlain@@")
        relocs = [(0, 20, "?take@@YAXPAUBar@@@Z"), (8, 20, "?poke@Bar@@QAEXXZ")]
        c2664 = ("src/t.cpp", 10, "C2664", "'take' : cannot convert parameter 1 from 'void *' to 'Bar *'")
        c2227 = ("src/t.cpp", 11, "C2227", "left of '->poke' must point to class/struct/union")
        self.assertEqual(witness.bind_sink(c2664, "?w@Foo@@QAEXXZ", relocs, "$$BY03PAUBar@@", 5),
                         {"kind": "param", "callee": "?take@@YAXPAUBar@@@Z", "index": 0})
        self.assertEqual(witness.bind_sink(c2227, "?w@Foo@@QAEXXZ", relocs, "$$BY03PAUBar@@", 5),
                         {"kind": "this", "callee": "?poke@Bar@@QAEXXZ"})


if __name__ == "__main__":
    unittest.main()
