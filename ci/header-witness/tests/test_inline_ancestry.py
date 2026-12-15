"""Tests for ci/header-witness/inline_ancestry.py. The end-to-end test runs the real consumer chain: the compiled
table binder (compiled_table_owners), the attestation over the exact packet bytes and the
owner-scope selector (inline_owner_scope.select_owner_scope), all looked up in ci/managed-check and tools/gates."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
for extra in (ROOT / "ci" / "managed-check", ROOT / "tools" / "gates"):
    sys.path.append(str(extra))
import inline_ancestry as A  # noqa: E402

BASE = b"""#ifndef SHAPES_H
#define SHAPES_H
namespace Game {
class Shape
{
public:
    virtual ~Shape();
    virtual float area() const = 0;   // a comment that mentions class Fake { }
};
class Circle : public Shape
{
public:
    float area() const;
    float m_radius;
    struct Cache { int hits; };
};
}
template <class T> class Holder { T value; };
class Plain { int x; };
class UsesTemplate : public Holder<int> { };
enum class Color { Red, Green };
#endif
"""


def owners(data, path="include/Shapes.h"):
    return {item["owner"]: item for item in A.scan(path, data)["classes"]}


def digest(data, owner, path="include/Shapes.h"):
    return A.records({path: data})[0][owner]["digest"]


class Scan(unittest.TestCase):
    def test_qualified_owners_bases_and_virtuals(self):
        found = owners(BASE)
        self.assertEqual(sorted(found), ["Game::Circle", "Game::Circle::Cache", "Game::Shape", "Holder", "Plain",
                                         "UsesTemplate"])
        self.assertEqual(found["Game::Circle"]["bases_raw"], ["Shape"])
        self.assertTrue(found["Game::Shape"]["virtual"])
        self.assertFalse(found["Game::Circle"]["virtual"])        # its own body declares none
        self.assertTrue(found["Holder"]["template"])
        self.assertNotIn("T", found)                              # template <class T> is not a class

    def test_comments_and_spacing_do_not_change_a_digest_but_text_does(self):
        same = BASE.replace(b"// a comment that mentions", b"// another remark about").replace(b"float m_radius;",
                                                                                            b"float  m_radius;")
        self.assertEqual(digest(same, "Game::Circle"), digest(BASE, "Game::Circle"))
        moved = BASE.replace(b"float m_radius;", b"double m_radius;")
        self.assertNotEqual(digest(moved, "Game::Circle"), digest(BASE, "Game::Circle"))

    def test_bases_resolve_through_the_namespace_and_polymorphism_is_inherited(self):
        table, _, bad, _ = A.records({"include/Shapes.h": BASE})
        self.assertEqual(table["Game::Circle"]["bases"], ["Game::Shape"])
        self.assertTrue(table["Game::Circle"]["polymorphic"])
        self.assertFalse(table["Plain"]["polymorphic"])
        self.assertEqual(table["UsesTemplate"]["unresolved"], ["Holder<int>"])
        self.assertEqual(bad, {})


def judge(before, after, changed):
    _, candidate, report = A.sides(before, dict(before, **after), changed, "1" * 40, "2" * 40)
    return candidate["complete"], report


class Bypasses(unittest.TestCase):
    """Changes that must either select the class they touch or hold; never pass silently."""

    def test_a_duplicate_class_name_holds_when_any_copy_changes(self):
        files = {"include/A.h": b"class Dup { int a; };\n", "include/B.h": b"class Dup { int a; };\n"}
        complete, report = judge(files, {"include/B.h": b"class Dup { int a; virtual void evil(); };\n"},
                                 ["include/B.h"])
        self.assertFalse(complete)
        self.assertIn("Dup", report["changed"])

    def test_an_out_of_line_inline_member_body_selects_its_class(self):
        poly = b"class Poly { public: virtual int f(); };\ninline int Poly::f() { return 1; }\n"
        complete, report = judge({"include/Poly.h": poly}, {"include/Poly.h": poly.replace(b"return 1", b"return 2")},
                                 ["include/Poly.h"])
        self.assertTrue(complete)
        self.assertEqual(report["changed"], ["Poly"])

    def test_a_macro_or_typedef_change_outside_class_bodies_holds(self):
        files = {"include/Macros.h": b"#define EXTRA_METHODS\n",
                 "include/Poly.h": b'#include "Macros.h"\nclass Poly { public: EXTRA_METHODS virtual int f(); };\n'}
        complete, report = judge(files, {"include/Macros.h": b"#define EXTRA_METHODS virtual void injected();\n"},
                                 ["include/Macros.h"])
        self.assertFalse(complete)
        self.assertTrue(any("outside the class bodies" in issue for issue in report["issues"]))
        typedef = files["include/Poly.h"].replace(b"class Poly", b"typedef int I;\nclass Poly")
        complete, _ = judge(files, {"include/Poly.h": typedef}, ["include/Poly.h"])
        self.assertFalse(complete)

    def test_an_out_of_line_nested_class_is_its_own_owner(self):
        nested = (b"class Base { virtual ~Base(); };\nclass Outer { class Inner; };\n"
                  b"class Outer::Inner : public Base { int x; };\n")
        complete, report = judge({"include/N.h": nested},
                                 {"include/N.h": nested.replace(b"int x;", b"int x; int y;")}, ["include/N.h"])
        self.assertTrue(complete)
        self.assertEqual(report["changed"], ["Outer::Inner"])
        self.assertEqual(A.records({"include/N.h": nested})[0]["Outer::Inner"]["bases"], ["Base"])

    def test_a_declspec_class_head_is_read(self):
        aligned = b"class __declspec(novtable) Aligned { virtual void f(); };\n"
        complete, report = judge({"include/D.h": aligned},
                                 {"include/D.h": aligned.replace(b"void f();", b"void f(); int z;")}, ["include/D.h"])
        self.assertTrue(complete)
        self.assertEqual(report["changed"], ["Aligned"])

    def test_a_single_underscore_declspec_class_head_is_read(self):
        """VC7.1 accepts _declspec as a synonym; a head spelled that way must not hide the class or its bases."""
        exported = b"class Base { virtual ~Base(); };\nclass _declspec(dllexport) Exported : public Base { int x; };\n"
        found = owners(exported, "include/E.h")
        self.assertIn("Exported", found)
        self.assertEqual(found["Exported"]["bases_raw"], ["Base"])
        complete, report = judge({"include/E.h": exported},
                                 {"include/E.h": exported.replace(b"int x;", b"int x; virtual void g();")},
                                 ["include/E.h"])
        self.assertTrue(complete)
        self.assertEqual(report["changed"], ["Exported"])


def git(repo, *args, data=None):
    env = {"PATH": os.environ["PATH"], "HOME": str(repo), "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t"}
    return subprocess.run(["git", "-C", str(repo), *args], input=data, capture_output=True, check=True,
                          env=env).stdout.decode().strip()


def commit(repo, files, message):
    for path, data in files.items():
        Path(repo, path).parent.mkdir(parents=True, exist_ok=True)
        Path(repo, path).write_bytes(data)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", message)
    return git(repo, "rev-parse", "HEAD")


SOURCE = {"include/Shapes.h": BASE, "src/Circle.cpp": b'#include "Shapes.h"\nfloat Game::Circle::area() const { return 0; }\n',
          "src/Square.cpp": b'#include "Shapes.h"\nclass Square : public Game::Shape { float area() const; };\n'}


class Sides(unittest.TestCase):
    def build(self, change):
        tmp = tempfile.mkdtemp()
        git(tmp, "init", "-q")
        base = commit(tmp, SOURCE, "base")
        head = commit(tmp, change, "head")
        tree = git(tmp, "rev-parse", "HEAD^{tree}")
        git_dir = Path(tmp, ".git")
        parent = A.tree_files(git_dir, base)
        candidate = A.tree_files(git_dir, tree)
        before, after = A.changed_blobs(git_dir, base, tree)
        return tmp, base, head, tree, parent, candidate, before, after

    def test_a_changed_base_selects_its_descendants_in_any_file_and_lists_their_ancestors(self):
        change = {"include/Shapes.h": BASE.replace(b"virtual float area() const = 0;",
                                                   b"virtual float area() const = 0;\n    virtual int sides() const;")}
        _, _, _, tree, parent, candidate, before, _ = self.build(change)
        p, c, report = A.sides(parent, candidate, sorted(before), "1" * 40, tree)
        self.assertEqual(report["changed"], ["Game::Shape"])
        self.assertEqual(report["selected"], ["Game::Circle", "Game::Shape", "Square"])
        self.assertTrue(c["complete"])
        self.assertEqual({row["owner"] for row in c["classes"]}, {"Game::Circle", "Game::Shape", "Square"})
        self.assertEqual(c["paths"], ["include/Shapes.h"])

    def test_a_change_reaching_a_template_base_is_incomplete(self):
        change = {"include/Shapes.h": BASE.replace(b"class UsesTemplate : public Holder<int> { };",
                                                   b"class UsesTemplate : public Holder<int> { int more; };")}
        _, _, _, tree, parent, candidate, before, _ = self.build(change)
        p, c, report = A.sides(parent, candidate, sorted(before), "1" * 40, tree)
        self.assertFalse(c["complete"])
        self.assertTrue(any("Holder<int>" in issue for issue in report["issues"]))

    def test_end_to_end_through_the_binder_the_attestation_and_the_selector(self):
        import hashlib
        import compiled_table_owners as builder
        from inline_owner_scope import select_owner_scope
        change = {"include/Shapes.h": BASE.replace(b"virtual float area() const = 0;",
                                                   b"virtual float area() const = 0;\n    virtual int sides() const;")}
        tmp, base, head, tree, parent, candidate, before, after = self.build(change)
        binding = {"repository": 7, "base": base, "head": head, "tree": tree, "matrix": "a" * 64,
                   "compiler_profile": "b" * 64, "intake": "c" * 64, "policy": "d" * 64}
        issuer = {"repository": 7, "workflow": 3, "run": 11, "attempt": 1}
        p, c, _ = A.sides(parent, candidate, sorted(before), git(tmp, "rev-parse", f"{base}^{{tree}}"), tree)
        catalogue = ["??_7Shape@Game@@6B@", "??_7Circle@Game@@6B@", "??_7Square@@6B@"]
        def tables(extra_slot):
            owners = {"Game::Shape": "??_7Shape@Game@@6B@", "Game::Circle": "??_7Circle@Game@@6B@",
                      "Square": "??_7Square@@6B@"}
            return {"complete": True, "holes": [], "conflicts": [], "template_tables": {},
                    "owners": {o: {"tables": [t], "protected_tables": [t], "unprotected_tables": []}
                               for o, t in owners.items()},
                    "tables": {t: {"slots": ["a", "b"] + (["c"] if extra_slot else [])} for t in owners.values()}}
        data, attestation, _ = A.packet_and_attestation(
            binding=binding, issuer=issuer, parent_side=p, candidate_side=c, parent_tables=tables(False),
            candidate_tables=tables(True), protected_tables=catalogue, parent_blobs=before, candidate_blobs=after,
            builder=builder)
        # The attestation binds the exact packet bytes, both trees, the changed blobs and both inventories.
        packet = json.loads(data)
        self.assertEqual(attestation["scope_sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual((attestation["binding"], attestation["issuer"]), (binding, issuer))
        self.assertEqual((attestation["parent"]["blobs"], attestation["candidate"]["blobs"]), (before, after))
        self.assertEqual(attestation["candidate"]["inventory_sha256"],
                         hashlib.sha256(A.canonical(packet["candidate"])).hexdigest())
        base_tree = git(tmp, "rev-parse", f"{base}^{{tree}}")
        scope = select_owner_scope(packet, expected=binding, base_tree=base_tree, changed_paths=sorted(before),
                                   protected_tables=catalogue)
        self.assertEqual(scope["owners"], ["Game::Circle", "Game::Shape", "Square"])
        self.assertEqual(scope["tables"], sorted(catalogue))
        tampered = json.loads(data)
        tampered["candidate"]["classes"] = tampered["candidate"]["classes"][:1]
        self.assertNotEqual(hashlib.sha256(A.canonical(tampered)).hexdigest(), attestation["scope_sha256"])
        tampered["candidate"]["complete"] = False
        with self.assertRaises(ValueError):
            select_owner_scope(tampered, expected=binding, base_tree=base_tree, changed_paths=sorted(before),
                               protected_tables=catalogue)


class InJob(unittest.TestCase):
    """The producer as the inline job runs it: tables from same-run shard atoms, declarations from Git objects."""

    def test_atoms_and_git_objects_give_a_packet_the_selector_accepts(self):
        try:
            import compiled_table_owners as builder
            from inline_owner_scope import select_owner_scope
        except ImportError as exc:
            self.skipTest(f"consumer chain not installed here: {exc}")
        sides_test = Sides()
        change = {"include/Shapes.h": BASE.replace(b"virtual float area() const = 0;",
                                                   b"virtual float area() const = 0;\n    virtual int sides() const;")}
        tmp, base, head, tree, *_ = sides_test.build(change)
        tables = {"??_7Shape@Game@@6B@": ["a", "b"], "??_7Circle@Game@@6B@": ["a", "b"], "??_7Square@@6B@": ["a", "b"]}
        def records(side, extra):
            return [{"side": side, "tu": "src/Circle.cpp", "bodies": [],
                     "tables": [[name, slots + extra] for name, slots in tables.items()]}]
        atoms = [{"shard": 0, "compiler_plan": "p", "records": records("parent", []) + records("candidate", ["c"])}]
        class FakeGit:
            path = Path(tmp, ".git")
            def value(self, *args):
                return git(tmp, *args)
        plan = {"base": base, "tree": tree, "changed_paths": ["include/Shapes.h"]}
        expected = {"repository": 7, "base": base, "head": head, "tree": tree, "matrix": "a" * 64,
                    "compiler_profile": "b" * 64, "intake": "c" * 64, "policy": "d" * 64}
        produce = A.in_job_owner_scope(atoms, builder, list(tables))
        packet = produce(FakeGit(), plan, head, expected)
        scope = select_owner_scope(packet, expected=expected, base_tree=git(tmp, "rev-parse", f"{base}^{{tree}}"),
                                   changed_paths=plan["changed_paths"], protected_tables=list(tables))
        self.assertEqual(scope["owners"], ["Game::Circle", "Game::Shape", "Square"])
        self.assertEqual(scope["tables"], sorted(tables))

    def test_a_missing_shard_record_makes_the_selector_hold(self):
        try:
            import compiled_table_owners as builder
            from inline_owner_scope import select_owner_scope
        except ImportError as exc:
            self.skipTest(f"consumer chain not installed here: {exc}")
        change = {"include/Shapes.h": BASE.replace(b"virtual float area() const = 0;",
                                                   b"virtual float area() const = 0;\n    virtual int sides() const;")}
        tmp, base, head, tree, *_ = Sides().build(change)
        atoms = [{"records": [{"side": "parent", "tu": "src/Circle.cpp", "unavailable": "no object"},
                              {"side": "candidate", "tu": "src/Circle.cpp", "unavailable": "no object"}]}]
        class FakeGit:
            path = Path(tmp, ".git")
            def value(self, *args):
                return git(tmp, *args)
        plan = {"base": base, "tree": tree, "changed_paths": ["include/Shapes.h"]}
        expected = {"repository": 7, "base": base, "head": head, "tree": tree, "matrix": "a" * 64,
                    "compiler_profile": "b" * 64, "intake": "c" * 64, "policy": "d" * 64}
        packet = A.in_job_owner_scope(atoms, builder, ["??_7Shape@Game@@6B@"])(FakeGit(), plan, head, expected)
        self.assertFalse(packet["candidate"]["complete"])
        with self.assertRaises(ValueError):
            select_owner_scope(packet, expected=expected, base_tree=git(tmp, "rev-parse", f"{base}^{{tree}}"),
                               changed_paths=plan["changed_paths"], protected_tables=["??_7Shape@Game@@6B@"])


if __name__ == "__main__":
    unittest.main()
