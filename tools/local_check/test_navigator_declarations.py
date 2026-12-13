"""Focused offline tests for conservative opaque class declaration indexing."""
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import navigate
import navigator_index as index


def _build_search(contents, rows=None, labels=None):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(index.SCHEMA)
    files = {path: SimpleNamespace(oid=path, regular=True) for path in contents}
    git = SimpleNamespace(read_blob=lambda oid, limit: (len(contents[oid]), contents[oid]))
    anchors, coverage = index.index_sources(db, git, files)
    if rows:
        owners = {}
        for p in contents:
            if index.is_tu(p):
                owners["a"] = p
                break
        index.insert_rows(db, rows, owners, anchors, labels or {}, {})
    meta = dict(schema=index.VERSION, revision="a" * 40, checker=None,
                measured=0, hosted_verified=False, header_inventory=coverage)
    return db, navigate.Search(db, meta, prepared=False), coverage


class OpaqueClassDeclarationTests(unittest.TestCase):
    def _assert_indexed(self, db, view, query, limit=12):
        statements = []
        db.set_trace_callback(statements.append)
        try:
            res = view.find(query, limit)
        finally:
            db.set_trace_callback(None)
        self.assertTrue(statements)
        for sql in statements:
            plan = [r[3] for r in db.execute("EXPLAIN QUERY PLAN " + sql)]
            self.assertFalse(any(step.startswith("SCAN ") for step in plan), (query, sql, plan))
            self.assertNotIn(" LIKE ", sql.upper())
        return res

    def test_operators_default_args_nested_classes_and_honest_coverage(self):
        header = b"""namespace Demo {
template <class T>
class Box {
public:
    Box(int cap = 0, const char* tag = "") : m_cap(cap) { InnerCall(); }
    void Plain();
    void Reset(int count = 0, unsigned mask = (unsigned)-1) const;
    virtual int Seek(int offset, int mode = 0) = 0;
    bool Check(bool = false) const { return InnerCheck(); }
    static void* operator new(unsigned int size) { return Alloc(size); }
    static void* operator new[](unsigned int size);
    static void operator delete(void* ptr, unsigned int size);
    static void operator delete[](void* ptr);
    Box& operator=(const Box& other);
    bool operator()(int a, int b = 0) const;
    int& operator[](int idx);
    int operator*() const;
    int operator->*(int x) const;
    Box& operator<<(const char* s);
    struct Inner {
        static void* operator new(unsigned int n) { return Alloc(n); }
        static Inner Create(int x = 1) { return Inner(); }
    };
private:
    int m_cap;
};
}
"""
        tu = b'#include "Box.h"\n// FUNCTION: BFME2 0x100\n// FUNCTION: BFME2 0x110\n'
        rows = {
            0x100: dict(role="owned", object="a", size=12, name="??4Box@Demo@@QAEAAV01@ABV01@@Z", accepted_names=[]),
            0x110: dict(role="owned", object="a", size=12, name="?Reset@Box@Demo@@QBEXHI@Z", accepted_names=[]),
        }
        db, view, coverage = _build_search({"include/Box.h": header, "src/Box.cpp": tu}, rows=rows)
        self.addCleanup(db.close)

        # Gate lexical declarations (Box, Plain, Inner, m_cap) stay separate from opaque candidates.
        self.assertEqual(coverage["headers"], 1)
        self.assertEqual(coverage["declarations"], 4)
        self.assertEqual(coverage["opaque_candidates"], 16)
        self.assertEqual(coverage["opaque_regions"], 16)

        expected_queries = [
            ("decl:Demo::Box::Plain", "Demo::Box::Plain", "function"),
            ("decl:Demo::Box::Box", "Demo::Box::Box", "opaque-function"),
            ("decl:Demo::Box::Reset", "Demo::Box::Reset", "opaque-function"),
            ("decl:Demo::Box::Seek", "Demo::Box::Seek", "opaque-function"),
            ("decl:Demo::Box::Check", "Demo::Box::Check", "opaque-function"),
            ("decl:Demo::Box::operator new", "Demo::Box::operator new", "opaque-operator"),
            ("decl:Demo::Box::operator new[]", "Demo::Box::operator new[]", "opaque-operator"),
            ("decl:Demo::Box::operator delete", "Demo::Box::operator delete", "opaque-operator"),
            ("decl:Demo::Box::operator delete[]", "Demo::Box::operator delete[]", "opaque-operator"),
            ("decl:Demo::Box::operator=", "Demo::Box::operator=", "opaque-operator"),
            ("decl:Demo::Box::operator()", "Demo::Box::operator()", "opaque-operator"),
            ("decl:Demo::Box::operator[]", "Demo::Box::operator[]", "opaque-operator"),
            ("decl:Demo::Box::operator*", "Demo::Box::operator*", "opaque-operator"),
            ("decl:Demo::Box::operator->*", "Demo::Box::operator->*", "opaque-operator"),
            ("decl:Demo::Box::operator<<", "Demo::Box::operator<<", "opaque-operator"),
            ("decl:Demo::Box::Inner::operator new", "Demo::Box::Inner::operator new", "opaque-operator"),
            ("decl:Demo::Box::Inner::Create", "Demo::Box::Inner::Create", "opaque-function"),
            ("decl:Inner::operator new", "Demo::Box::Inner::operator new", "opaque-operator"),
        ]
        for query, expected_name, expected_kind in expected_queries:
            with self.subTest(query=query):
                res = self._assert_indexed(db, view, query)
                self.assertEqual(res["coverage"], "lexical_header_subset")
                self.assertEqual(len(res["declarations"]), 1)
                self.assertEqual(res["declarations"][0]["name"], expected_name)
                self.assertEqual(res["declarations"][0]["kind"], expected_kind)
                self.assertEqual(res["declarations"][0]["path"], "include/Box.h")

        # Prefix search stays indexed and finds operator candidates.
        pref = self._assert_indexed(db, view, "decl:Demo::Box::oper*")
        self.assertTrue(pref["ambiguous"])
        self.assertTrue(all(d["kind"] == "opaque-operator" for d in pref["declarations"]))

        # Calls inside inline bodies are NEVER promoted to declarations.
        for call in ("decl:InnerCall", "decl:InnerCheck", "decl:Alloc"):
            self.assertEqual(self._assert_indexed(db, view, call)["declarations"], [])

        # context: surfaces opaque candidates cleanly without inventing definitions.
        ctx_op = self._assert_indexed(db, view, "context:0x100")
        self.assertEqual(ctx_op["declaration_name"], "Demo::Box::operator=")
        self.assertEqual(ctx_op["header_candidates"]["coverage"], "lexical_header_subset")
        self.assertEqual(ctx_op["header_candidates"]["declarations"][0]["kind"], "opaque-operator")

        ctx_def = self._assert_indexed(db, view, "context:0x110")
        self.assertEqual(ctx_def["declaration_name"], "Demo::Box::Reset")
        self.assertEqual(ctx_def["header_candidates"]["declarations"][0]["kind"], "opaque-function")

    def test_negative_calls_initializers_macros_malformed_and_ambiguous_scopes_rejected(self):
        cases = [
            # Calls, member initializers, data initializers, bitfields, function-pointer fields
            ("inline_call_and_member_init", b"struct S { void Ok() { Call(x = 1); } S(int a) : m_init(a) {} int m_init; };\n"),
            ("data_member_initializers", b"""struct S {
                int m_a = 0;
                int m_b = Call(1);
                int m_c = operator+(a, b);
                Foo m_d(1);
                Foo m_e{0};
                int m_bits : 4;
                int (*m_fp1)(int = 0);
                MyType (*m_fp2)(int = 0);
            };
"""),
            # Macros and directives
            ("macros", b"""#define DECL_METHOD(x) void Hidden(int a = 0);
struct S {
    MY_MACRO(int x = 0);
    MY_MACRO_NOSEMI(int x = 0)
    DECLARE_OP(operator=);
    MY_ATTR(a) void Attributed(int x = 0);
    __declspec(dllexport) void Exported(int x = 0);
};
"""),
            # Conversion operators, friend, using, typedef, template members
            ("non_member_or_conversion_forms", b"""struct S {
                operator bool() const;
                operator const char*() const { return 0; }
                operator void*() const { return 0; }
                friend S operator+(const S&, const S&);
                using Base::operator new;
                typedef void (*Fn)(int = 0);
                template <class T> void Templated(T x = 0);
            };
"""),
            # Control-flow keywords masquerading as return types
            ("keyword_prefixes", b"""struct S {
                return FakeReturn(int x = 0);
                if (int x = 0) {}
                while (int x = 0) {}
                else FakeElse(int x = 0);
            };
"""),
            # Malformed declarations, missing semicolons, invalid defaults, invalid specifiers
            ("missing_semicolon_method", b"struct S {\n    void MissingSemi(int x = 0)\n};\n"),
            ("missing_semicolon_operator", b"struct S {\n    S& operator=(const S& rhs)\n};\n"),
            ("missing_semicolon_ctor", b"struct S {\n    S(int x = 0)\n};\n"),
            ("unbalanced_default", b"struct S {\n    void UnbalancedDefault(int a = (1 + 2);\n};\n"),
            ("unbalanced_inline_body_brace", b"struct S {\n    void UnbalancedBrace(int a = 0) { if (a) { }\n};\n"),
            ("unbalanced_inline_body_paren", b"struct S {\n    void UnbalancedParen(int a = 0) { if (a }\n};\n"),
            # Ambiguous and non-class scopes
            ("global_and_out_of_line", b"""void GlobalFn(int a = 0);
void* operator new(unsigned int n);
void Foo::OutOfLine(int a = 0) {}
template <class T> void* Pool<T>::operator new(unsigned int n) { return 0; }
namespace NS {
    void NsFn(int a = 0);
    bool operator==(const Foo& a, const Foo& b);
}
"""),
            ("forward_decl_namespace_collision", b"""struct Dup;
namespace Dup {
    void FreeFn(int a = 0);
    bool operator==(int a, int b);
}
"""),
            ("conditional_guard_scope_collision", b"""#ifdef A
struct Dup {};
#else
namespace Dup {
    void FreeFn(int a = 0);
}
#endif
"""),
            ("split_preprocessor_class_head", b"""#ifdef A
struct Foo {
#else
struct Bar {
#endif
    void Ambiguous(int a = 0);
    Foo& operator=(const Foo& rhs);
};
"""),
            ("anonymous_nested_and_specialization", b"""struct Outer {
    struct {
        void HiddenAnon(int a = 0);
        int operator()(int x) const;
    } inner;
};
template <>
struct Hash<int> {
    int operator()(int x) const;
};
"""),
        ]
        # Test every malformed single-member declaration in its own isolated class so no
        # delimiter error in one case can ever mask another.
        isolated_members = [
            "void BadOrder(int a = 0, int b);",
            "void EmptyRhs(int a =);",
            "void EmptyLhs(= 0);",
            "void DoubleEq(int a = 0 = 1);",
            "void OpOnlyRhs(int a = +);",
            "void CompoundRhs(int a = x += 1);",
            "void KeywordRhs(int a = return 0);",
            "void VoidDefault(void = 0);",
            "void VoidMulti(void, int a = 0);",
            "void TrailingComma(int a = 0,);",
            "void LeadingComma(, int a = 0);",
            "const BadRet(int a = 0);",
            "void BadParamConst(const = 0);",
            "Vec<int BadTemplateRet(int a = 0);",
            "int, float CommaRet(int a = 0);",
            "int::Bar BadScopeRet(int a = 0);",
            "Foo::* BadMemPtrRet(int a = 0);",
            "static virtual void BothStaticVirtual(int a = 0);",
            "static void StaticConst(int a = 0) const;",
            "static void StaticPure(int a = 0) = 0;",
            "explicit void ExplicitMethod(int a = 0);",
            "explicit S& operator=(const S& rhs);",
            "S(int a = 0) const;",
            "S(int a = 0) = 0;",
            "S(int a = 0) : m_x(a);",
            "void PureWithBody(int a = 0) = 0 {}",
            "void NonZeroPure(int a = 0) = 1;",
            "~S(int a = 0);",
            "void NonCtorInit(int a = 0) : m_x(a) {}",
            "void Other::QualifiedMember(int a = 0);",
            "S& Other::operator=(const S& rhs);",
        ]
        for idx, stmt in enumerate(isolated_members):
            cases.append((f"isolated_malformed_{idx}", f"struct S {{\n    {stmt}\n}};\n".encode("utf-8")))
        for label, body in cases:
            with self.subTest(case=label):
                decls, _gate_decls, _opaque_regions, opaque_cands = index.header_declarations(
                    f"include/{label}.h", body.decode("utf-8")
                )
                self.assertEqual(opaque_cands, 0, (label, decls))
                self.assertFalse(any(kind.startswith("opaque-") for _, _, kind in decls), (label, decls))

    def test_same_line_duplicate_keeps_only_semicolon_terminated_entry(self):
        body = "struct S {\n    void Dup(int x = 0); void Dup(int x = 0)\n};\n"
        decls, gate_decls, opaque_regions, opaque_cands = index.header_declarations("include/Dup.h", body)
        self.assertEqual(gate_decls, 1)  # S
        self.assertEqual(opaque_regions, 2)
        self.assertEqual(opaque_cands, 1)
        opaque_rows = [row for row in decls if row[2].startswith("opaque-")]
        self.assertEqual(opaque_rows, [(2, "S::Dup", "opaque-function")])


if __name__ == "__main__":
    unittest.main()
