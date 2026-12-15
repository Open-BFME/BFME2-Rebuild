"""Live VC7.1 checks for the H5 probes, run on a host with the verified compiler (cl.exe 13.10.3077). Not a unittest
module: run it explicitly; it fails (exit 1) when the compiler is missing, so a skipped run is never compiler proof.

    python -B ci/header-witness/tests/live_vc71.py            the live checks below
    python -B ci/header-witness/tests/live_vc71.py --record   re-record every fixture store, then run the suite

The live checks:
  - type identities: every member shape below is probed at -O2, -O2 -Ob0 and -Od; each probe object must carry no
    .CRT$XCU initializer (has_CRT$XCU=False), the identity must be the same at every level, and it must survive the
    typedef-declarator round trip byte for byte (anonymous-namespace types normalize and hold);
  - Kind<T>: every member type below under BASE, -Zc:wchar_t, -J and -Zc:wchar_t -J.
"""
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

PRELUDE = b"""namespace NS { struct Ty { int q; int f(int) const; }; enum E { E0, E1 };
namespace Deep { struct Leaf { int l; }; } }
struct Plain { int p; };
template <class T> struct Holder { T t; };
union Uni { int a; float b; };
struct Conv { operator int() const; };
#ifdef _NATIVE_WCHAR_T_DEFINED
typedef wchar_t WCHAR;
#else
typedef unsigned short WCHAR;
#endif
namespace { struct Anon { int z; }; }
"""
TID_SHAPES = [
    ("int m;", "H"), ("unsigned int m;", "I"), ("short m;", "F"), ("unsigned short m;", "G"), ("char m;", "D"),
    ("signed char m;", "C"), ("unsigned char m;", "E"), ("long m;", "J"), ("unsigned long m;", "K"),
    ("__int64 m;", "_J"), ("unsigned __int64 m;", "_K"), ("bool m;", "_N"), ("float m;", "M"), ("double m;", "N"),
    ("int m[4];", "$$BY03H"), ("float m[2][3];", "$$BY112M"), ("char m[16];", "$$BY0BA@D"),
    ("void *m;", "PAX"), ("const void *m;", "PBX"), ("volatile void *m;", "PCX"), ("const volatile void *m;", "PDX"),
    ("void *const m;", "QAX"), ("Plain *m;", "PAUPlain@@"), ("const Plain *m;", "PBUPlain@@"),
    ("NS::Ty *m;", "PAUTy@NS@@"), ("NS::Ty *m[3];", "$$BY02PAUTy@NS@@"), ("NS::Deep::Leaf *m;", "PAULeaf@Deep@NS@@"),
    ("NS::E m;", "W4E@NS@@"), ("NS::Ty m;", "UTy@NS@@"), ("Uni m;", "TUni@@"), ("Holder<int> *m;", None),
    ("void (*m)(int);", "P6AXH@Z"), ("int (__stdcall *m)(int, double);", "P6GHHN@Z"),
    ("void (__fastcall *m)(Plain *);", "P6IXPAUPlain@@@Z"), ("int (NS::Ty::*m)(int) const;", "P8Ty@NS@@BEHH@Z"),
    ("int NS::Ty::*m;", "PQTy@NS@@H"), ("char *m;", "PAD"), ("const char *m;", "PBD"), ("Plain **m;", "PAPAUPlain@@"),
    ("Conv m;", "UConv@@"), ("WCHAR m;", None), ("Anon *m;", "PAUAnon@?A0x@@"),
]
KIND_TYPES = [("int", 1), ("unsigned short", 2), ("char", None), ("signed char", 1), ("unsigned char", 2),
              ("bool", 10), ("float", 4), ("double", 4), ("long double", 4), ("const void*", 9),
              ("volatile void*", 9), ("const volatile void*", 9), ("void*", 9), ("void* const", 9), ("NS::Ty*", 3),
              ("const NS::Ty*", 3), ("NS::Ty*[3]", 5), ("float[2]", 6), ("double[3]", 6), ("NS::E", 7),
              ("NS::Ty", 8), ("Uni", 8), ("int[4]", 8), ("const void*[2]", 11), ("void*[2]", 11),
              ("volatile void*[3]", 11), ("const volatile void* const[2]", 11), ("void(*)(int)", 3),
              ("int (NS::Ty::*)(int) const", 8), ("int NS::Ty::*", 8), ("__int64", 1), ("unsigned __int64", 2),
              ("const int", 1), ("long", 1), ("unsigned long", 2), ("WCHAR", 2), ("const NS::E", 7),
              ("char[16]", 8), ("const float[2]", 6), ("Conv", 8), ("Plain*", 3), ("NS::E[2]", 8), ("char*", 3),
              ("const char*", 3), ("unsigned int", 2), ("short", 1)]
LEVELS = (("-O2",), ("-O2", "-Ob0"), ("-Od",))
KIND_FLAGS = ((), ("-Zc:wchar_t",), ("-J",), ("-Zc:wchar_t", "-J"))


def declare(spelled, index):
    name = f"m{index}"
    if spelled.startswith("void(*)"):
        return f"void (*{name})(int);"
    if "::*)" in spelled:
        return spelled.replace("(NS::Ty::*)", f"(NS::Ty::*{name})") + ";"
    if spelled.endswith("::*"):
        return f"{spelled}{name};"
    if "[" in spelled:
        at = spelled.index("[")
        return f"{spelled[:at]} {name}{spelled[at:]};"
    return f"{spelled} {name};"


def has_crt_initializer(obj, witness):
    table, _, _ = witness._coff(obj)
    return any(section["name"].startswith(".CRT$XC") for section in table)


def tid_checks(layout, witness, evidence, vc71):
    failures, passed = [], 0
    header = "include/T.h"
    for statement, expected in TID_SHAPES:
        member = re.sub(r"\bm(?=[;\[)])", "m_t", statement)
        text = PRELUDE + b"struct T {\n    " + member.encode() + b"\n    T();\n};\n"
        seen = set()
        for flags in LEVELS:
            friended, source, inv = layout.probe(text, header, "T")
            rc, output, obj = vc71.live({header: friended, "t.cpp": source}, "t.cpp", list(flags))
            if rc or obj is None:
                failures.append(f"{statement} {flags}: rc={rc} {output[-160:]}")
                continue
            if has_crt_initializer(obj, witness):
                failures.append(f"{statement} {flags}: has_CRT$XCU=True")
                continue
            seen.add(layout.measure(obj, header, "T", inv)["members"]["m_t"]["tid"])
        if len(seen) != 1:
            failures.append(f"{statement}: identities differ across -O2/-Ob0/-Od: {sorted(seen)}")
            continue
        tid = seen.pop()
        if expected is not None and tid != expected:
            failures.append(f"{statement}: identity {tid}, expected {expected}")
            continue
        def compile_probe(side, data, probe):
            rc, output, obj = vc71.live({header: data, "t.cpp": probe}, "t.cpp", ["-O2"])
            if obj is None:
                raise witness.Held(f"probe rc={rc}: {output[-120:]}")
            return obj
        friended, source, inv = layout.probe(text, header, "T")
        first = layout.measure(compile_probe("head", friended, source), header, "T", inv)["members"]["m_t"]
        atom = {"qualified_class": "T", "identity": "m_t", "before": {"tid": tid},
                "after": {"offset": first["offset"], "width": first["width"], "tid": tid}}
        try:
            evidence.round_trip(atom, header, text, compile_probe, set())
            outcome = "round-trip"
        except witness.Held as reason:
            outcome = f"held: {reason}"
        anonymous = "?A0x" in tid
        if anonymous != outcome.startswith("held"):
            failures.append(f"{statement}: {outcome}")
            continue
        passed += 1
        print(f"  TID {tid:<28} {statement:<40} -O2/-Ob0/-Od has_CRT$XCU=False  {outcome[:60]}")
    return passed, failures


def kind_checks(layout, witness, vc71):
    failures, passed = [], 0
    members = "\n".join("    " + declare(spelled, index) for index, (spelled, _) in enumerate(KIND_TYPES))
    text = PRELUDE + b"struct K {\n" + members.encode() + b"\n    K();\n};\n"
    for flags in KIND_FLAGS:
        friended, source, inv = layout.probe(text, "include/K.h", "K")
        rc, output, obj = vc71.live({"include/K.h": friended, "t.cpp": source}, "t.cpp", ["-O2", *flags])
        if obj is None:
            failures.append(f"Kind probe {flags}: rc={rc} {output[-200:]}")
            continue
        measured = layout.measure(obj, "include/K.h", "K", inv)["members"]
        for index, (spelled, want) in enumerate(KIND_TYPES):
            if want is None:
                want = 2 if "-J" in flags else 1
            got = measured[f"m{index}"]["kind"]
            if got != want:
                failures.append(f"Kind<{spelled}> {flags or 'BASE'}: {got}, expected {want}")
            else:
                passed += 1
        print(f"  Kind<T> {' '.join(flags) or 'BASE':<22} {sum(1 for i, (s, w) in enumerate(KIND_TYPES) if measured[f'm{i}']['kind'] == (w if w is not None else (2 if '-J' in flags else 1)))}/{len(KIND_TYPES)}")
    return passed, failures


def anonymous_normalization(layout, witness, vc71):
    text = PRELUDE + b"struct A { Anon *m_a; A(); };\n"
    raw, normal = set(), set()
    for flags in LEVELS:
        friended, source, inv = layout.probe(text, "include/A.h", "A")
        _, _, obj = vc71.live({"include/A.h": friended, "t.cpp": source}, "t.cpp", list(flags))
        _, symbols, _ = witness._coff(obj)
        raw.update(name for _, name, _, number, _, _ in symbols if name.startswith(layout.TID_PREFIX) and number > 0)
        normal.add(layout.measure(obj, "include/A.h", "A", inv)["members"]["m_a"]["tid"])
    # The raw hash is per compile (it can repeat inside one second); every raw identity carries one and all of them
    # normalize to the same identity.
    ok = bool(raw) and all(witness.ANONYMOUS.search(name) for name in raw) and normal == {"PAUAnon@?A0x@@"}
    print(f"  ?A0x normalization: raw {sorted(raw)} -> {sorted(normal)}")
    return ok


def shadowing(layout, witness, evidence, vc71):
    """A class-scope name that shadows the synthesized qualified declarator compiles (rc=0) but names another
    type: the byte-for-byte identity comparison must hold it."""
    header = "include/Sh.h"
    base = (b"namespace NS { struct Outer { struct Inner { int b; }; }; }\n"
            b"struct C {\n    NS::Outer::Inner *m_p;\n    C();\n};\n")
    shadowed = base.replace(b"struct C {\n", b"struct C {\n    struct NS { struct Outer { struct Inner { int c; }; }; };\n")

    def compile_probe(side, data, probe):
        rc, output, obj = vc71.live({header: data, "t.cpp": probe}, "t.cpp", ["-O2"])
        if obj is None:
            raise witness.Held(f"probe rc={rc}: {output[-120:]}")
        return obj
    friended, source, inv = layout.probe(base, header, "C")
    tid = layout.measure(compile_probe("base", friended, source), header, "C", inv)["members"]["m_p"]["tid"]
    atom = {"qualified_class": "C", "identity": "m_p", "before": {"tid": tid},
            "after": {"offset": 0, "width": 4, "tid": tid}}
    evidence.round_trip(atom, header, base, compile_probe, set())
    reverted = evidence.reverted_header(shadowed, "C", "m_p", tid, header, tags=False)
    friended, source, inv = layout.probe(reverted, header, "C")
    shadow_tid = layout.measure(compile_probe("head", friended, source), header, "C", inv)["members"]["m_p"]["tid"]
    try:
        evidence.round_trip(atom, header, shadowed, compile_probe, set())
        held = False
    except witness.Held:
        held = True
    print(f"  shadowing: base {tid}; the shadowed declarator compiles to {shadow_tid}; round trip "
          f"{'held' if held else 'PASSED (wrong)'}")
    return held and shadow_tid != tid


def main(argv):
    import vc71
    if vc71.toolchain() is None:
        print("The verified VC7.1 toolchain (cl.exe 13.10.3077) is not installed; no live result.", file=sys.stderr)
        return 1
    if argv[1:] == ["--record"]:
        env = dict(os.environ, BFME_VC71_RECORD="1", BFME_VC71_FRESH="1", PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", str(HERE)], env=env).returncode
    if argv[1:]:
        print(__doc__, file=sys.stderr)
        return 2
    import h5_evidence
    import h5_layout
    import h5_witness
    print("Type identities (TID):")
    tid_passed, tid_failures = tid_checks(h5_layout, h5_witness, h5_evidence, vc71)
    print("Kind<T>:")
    kind_passed, kind_failures = kind_checks(h5_layout, h5_witness, vc71)
    anonymous = anonymous_normalization(h5_layout, h5_witness, vc71)
    shadow = shadowing(h5_layout, h5_witness, h5_evidence, vc71)
    failures = tid_failures + kind_failures + ([] if anonymous else ["anonymous-namespace normalization"]) + \
        ([] if shadow else ["namespace shadowing"])
    for item in failures:
        print("FAIL", item)
    print(f"TID shapes {tid_passed}/{len(TID_SHAPES)}; Kind<T> {kind_passed}/{len(KIND_TYPES) * len(KIND_FLAGS)}; "
          f"?A0x normalization {'ok' if anonymous else 'FAIL'}; shadowing {'held' if shadow else 'FAIL'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
