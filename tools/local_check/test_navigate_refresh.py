"""Exercise the read-only overlay using tiny committed sources and synthetic references."""
from contextlib import closing, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import navigate
import navigator_index as index
import reference_index
from tools.gates.git_objects import Git, ObjectError


class ImpactRefreshTests(unittest.TestCase):
    def test_cycle_and_computed_include_changes_match_fresh_reachability(self):
        from navigate_refresh import _update_includes_and_impact

        units = [f"src/U{i:03}.cpp" for i in range(index.MAX_RESULTS + 2)]
        headers = ["include/" + name + ".h" for name in ("A", "B", "Dynamic", "Other")]
        a, b, dynamic, other = headers
        paths = units + headers
        # Each ordinary edit changes one edge. Reaching the computed include
        # in the next commit also changes the scope of the disconnected header.
        for before, after in ((a, dynamic), (dynamic, a), (a, other)):
            with self.subTest(before=before, after=after), closing(sqlite3.connect(":memory:")) as db:
                db.executescript("""
                    CREATE TABLE sources(path TEXT PRIMARY KEY);
                    CREATE TABLE includes(target TEXT, path TEXT);
                    CREATE TABLE ambiguous_includes(target TEXT, path TEXT);
                    CREATE TABLE impact(target TEXT PRIMARY KEY, count INTEGER, units TEXT);
                """)
                db.executemany("INSERT INTO sources VALUES (?)", ((p,) for p in paths))
                edges = [(b, a), (a, b), ("*", dynamic)] + [(a, u) for u in units[1:]]
                db.executemany("INSERT INTO includes VALUES (?,?)", edges + [(before, units[0])])
                reverse = {a: set(units[1:]) | {b}, b: {a}, "*": {dynamic}}
                reverse.setdefault(before, set()).add(units[0])
                index.index_impact(db, reverse, paths, index.is_tu)
                _update_includes_and_impact(db, [(units[0], {before}, {after}, set())])
                actual = {t: (n, json.loads(sample)) for t, n, sample in db.execute("SELECT * FROM impact")}
                self.assertEqual(set(actual), set(paths))
                for target in paths:
                    expected = set(units[1:]) if target in (a, b) else set()
                    if index.is_tu(target):
                        expected.add(target)
                    if after == dynamic or target == after or (after == a and target == b):
                        expected.add(units[0])
                    self.assertEqual(actual[target], (len(expected), sorted(expected)[:index.MAX_RESULTS]))


class RefreshTests(unittest.TestCase):
    first = "src/One.cpp"
    second = "src/Two.cpp"
    checker = "f" * 64
    old = (b'#include "Base.h"\n// FUNCTION: BFME2 0x123\nvoid One::Step() { Gone(); Shared(); }\n'
           b'// FUNCTION: BFME2 0x124\nvoid One::Next() {}\n')
    new = (b'#include "Base.h"\n\n// FUNCTION: BFME2 0x123\nvoid One::Step() {\n    Added();\n}\n'
           b'// FUNCTION: BFME2 0x124\nvoid One::Next() {}\n')
    other = b'#include "Base.h"\n// FUNCTION: BFME2 0x125\nvoid Two::Step() { Shared(); }\n'

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "index.db"
        self.repo = Path(folder.name) / "repo"
        self.repo.mkdir()
        self.git = Git(self.repo)
        self.addCleanup(self.git.__exit__, None, None, None)
        self.git.run("init", "-q")
        self.extra = {f"src/More{i}.cpp": b"\n" for i in range(7)}
        self.base = self.commit({**self.extra, self.first: self.old, self.second: self.other,
                                 "include/Base.h": b"struct Base { void Step(); };\n",
                                 "config/map.json": b"{}", "baseline/game.dat": b"fixture"})
        self.tree = self.git.tree_oid(self.base)
        retail = patch.object(reference_index, "RETAIL_SHA256", hashlib.sha256(b"fixture").hexdigest())
        retail.start()
        self.addCleanup(retail.stop)
        with closing(sqlite3.connect(self.db)) as db, db:
            self.build_fixture(db)

    def commit(self, files):
        for name, content in files.items():
            path = self.repo / name
            path.parent.mkdir(exist_ok=True, parents=True)
            if content is None:
                path.unlink()
            else:
                path.write_bytes(content)
        self.git.run("add", "--all")
        self.git.run("-c", "user.name=Navigator", "-c", "user.email=test@example.invalid",
                     "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
        return index.resolve(self.repo, "HEAD")

    def build_fixture(self, db):
        db.executescript("PRAGMA application_id=0x42464D45;" + index.SCHEMA + """
            CREATE TABLE link_symbols(symbol TEXT PRIMARY KEY, emitted INTEGER);
            INSERT INTO link_symbols VALUES ('One::Step', 1);
            CREATE TABLE ref_meta(metrics TEXT);
            CREATE TABLE ref_code(rva INTEGER PRIMARY KEY,name,role,tu,name_evidence,confidence,
                                  accepted_name_count,decode);
            CREATE TABLE ref_call(site_rva,caller_rva,callee_rva);
            INSERT INTO ref_call VALUES (292,291,293);
            CREATE TABLE ref_slot(target_rva,vtable_rva,slot,listed);
            CREATE TABLE ref_vtable(vtable_rva,ambiguous,bindings);
            INSERT INTO ref_slot VALUES (291,8192,0,'[291]');
            INSERT INTO ref_vtable VALUES (8192,0,'[{"slots":1}]');
        """)
        files = dict(self.git.tree(self.base, "src", "include"))
        anchors, inventory = index.index_sources(db, self.git, files)
        rows = {rva: dict(role="owned", object=name.split("::")[0], size=10, name=name, accepted_names=[])
                for rva, name in enumerate(("One::Step", "One::Next", "Two::Step"), 291)}
        index.insert_rows(db, rows, {"One": self.first, "Two": self.second}, anchors, {},
                          {rva: ("MATCH", 100, True, True) for rva in rows})
        db.execute("INSERT INTO ref_code SELECT rva,name,role,tu,evidence,confidence,1,'decoded' FROM functions")
        refs = dict(revision=self.base, tree=self.tree, retail_sha256=reference_index.RETAIL_SHA256,
                    retail_blob=self.git.ledger_oid(self.tree, "baseline/game.dat"))
        db.execute("INSERT INTO ref_meta VALUES (?)", (json.dumps(refs),))
        meta = dict(revision=self.base, tree=self.tree, schema=index.VERSION, map_sha256=hashlib.sha256(b"{}").hexdigest(),
                    rows=3, assigned=3, measured=3, checker=self.checker, hosted_verified=False, donor_hints=0,
                    header_inventory=inventory, references=refs, link={"revision": self.base})
        meta["prepared"] = navigate.render_owned(db, meta)
        db.execute("INSERT INTO metadata VALUES (?)", (json.dumps(meta),))

    def view(self, head, **kwargs):
        args = dict(repo=self.repo, refresh_from=self.base) | kwargs
        view = navigate.Navigator(self.db, head, **args)
        self.addCleanup(view.close)
        return view

    def commit_tree_entries(self, parent, entries):
        """Commit arbitrary tree entries via Git plumbing (supports case collisions & modes on Windows)."""
        env = dict(self.git.env)
        idx = self.db.parent / "plumbing.index"
        if idx.exists():
            idx.unlink()
        env["GIT_INDEX_FILE"] = str(idx)
        try:
            def git_plumb(*args, input_bytes=None):
                proc = subprocess.run(self.git.command + list(args), env=env, input=input_bytes,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
                return proc.stdout

            git_plumb("read-tree", self.git.tree_oid(parent))
            for mode, path, content in entries:
                oid = git_plumb("hash-object", "-w", "--stdin", input_bytes=content).decode("ascii").strip()
                git_plumb("update-index", "--add", "--cacheinfo", f"{mode},{oid},{path}")
            tree = git_plumb("write-tree").decode("ascii").strip()
            env.update(GIT_AUTHOR_NAME="Navigator", GIT_AUTHOR_EMAIL="test@example.invalid",
                       GIT_COMMITTER_NAME="Navigator", GIT_COMMITTER_EMAIL="test@example.invalid")
            return git_plumb("commit-tree", tree, "-p", parent, "-m", "fixture").decode("ascii").strip()
        finally:
            if idx.exists():
                idx.unlink()

    def assert_full_rebuild_parity(self, head, view):
        """Assert exact table-for-table parity against a fresh index_sources rebuild at head."""
        with closing(sqlite3.connect(":memory:")) as full_db:
            full_db.row_factory = sqlite3.Row
            full_db.executescript(index.SCHEMA)
            files = {p: e for p, e in self.git.tree(head, "src", "include")
                     if p.lower().endswith((".cpp", ".c", ".h", ".hpp", ".hh", ".inl", ".inc", ".tbl"))}
            _, inventory = index.index_sources(full_db, self.git, files)
            self.assertEqual(view.meta["header_inventory"], inventory)
            for table, cols in (
                ("sources", "path,filename,sha"),
                ("source_paths", "suffix,path,is_tu"),
                ("includes", "target,path"),
                ("ambiguous_includes", "target,path"),
                ("impact", "target,count,units"),
                ("mentions", "word,path,line"),
            ):
                with self.subTest(table=table):
                    actual = {tuple(r) for r in view.query(f"SELECT {cols} FROM {table}")}
                    expected = {tuple(r) for r in full_db.execute(f"SELECT {cols} FROM {table}")}
                    self.assertEqual(actual, expected)
            actual_decls = sorted(tuple(r) for r in view.query("SELECT path,line,name,kind FROM declarations"))
            expected_decls = sorted(tuple(r) for r in full_db.execute("SELECT path,line,name,kind FROM declarations"))
            self.assertEqual(actual_decls, expected_decls)

    def test_static_references_and_source_follow_pins_without_any_evidence(self):
        original = self.db.read_bytes()
        head = self.commit({self.first: self.new})
        # Even the checkout and HEAD can move between resolving and opening.
        self.commit({self.first: self.old, "include/Base.h": b"changed"})
        with patch.object(reference_index, "build", side_effect=AssertionError), \
                patch.object(index, "index_sources", side_effect=AssertionError):
            view = self.view(head)
        self.assertTrue(view.db.in_transaction)
        self.assertFalse(view.prepared)
        self.assertEqual(view.meta["changed_tus"], [self.first])
        self.assertEqual(view.meta["tree"], self.git.tree_oid(head))
        self.assertEqual(view.meta["measured"], 0)
        self.assertTrue({"prepared", "link"}.isdisjoint(view.meta))
        self.assertEqual(json.loads(view.query("SELECT record FROM metadata").fetchone()[0]), view.meta)
        self.assertEqual(view.query("SELECT sha FROM sources WHERE path=?", (self.first,)).fetchone()[0],
                         self.git.ledger_oid(self.git.tree_oid(head), self.first))
        answer = json.loads(view.response(dict(revision=head, query="0x123")))
        self.assertTrue(answer["navigation_only"])
        self.assertFalse(answer["hosted_verified"])
        self.assertEqual(answer["refreshed_from"], self.base)
        self.assertIsNone(answer["checker"])
        item = answer["function"]
        self.assertEqual(item["line"], 3)
        self.assertEqual(item["focus_args"][3], head)
        self.assertEqual(view.find("context:One::Next")["function"]["line"], 7)
        self.assertNotIn("primary_symbol", item)
        refs = item["references"]
        self.assertEqual(refs["coverage"], view.meta["references"])
        self.assertEqual(refs["coverage"]["revision"], head)
        self.assertEqual(refs["coverage"]["reused_from"], self.base)
        self.assertEqual(refs["callees"][0]["rva"], 293)
        self.assertTrue(refs["vtable_slots"][0]["bindings"][0]["slot_agrees"])
        for detail in (item, view.find("0x125")["function"]):
            for key in ("status", "percent", "verified", "proven"):
                self.assertIsNone(detail[key])
        for summary in view.find("name:Step")["matches"]:
            for key in ("status", "verified", "proven"):
                self.assertIsNone(summary[key])
        self.assertEqual(view.find("mentions:Gone")["text_candidates"], [])
        self.assertEqual(view.find("mentions:Added")["text_candidates"], [dict(path=self.first, line=5)])
        self.assertEqual(view.find("mentions:Shared")["text_candidates"], [dict(path=self.second, line=3)])
        for query in ("link:One::Step", "status:MATCH", "pending:One.cpp", "pending:More*"):
            with self.assertRaises(ValueError):
                view.find(query)
        for request in (dict(revision=self.base), dict(revision=head, checker=self.checker)):
            with self.assertRaises(ValueError):
                view.response(dict(query="0x123", **request))
        for sql in ("SELECT * FROM prepared", "SELECT * FROM link_symbols", "SELECT status FROM main.functions",
                    "DELETE FROM moved", "DELETE FROM main.sources"):
            with self.assertRaises(sqlite3.DatabaseError):
                view.query(sql)
        normal = self.view(self.base, refresh_from=None, checker=self.checker)
        self.assertTrue(normal.prepared)
        self.assertTrue(normal.find("0x123")["function"]["verified"])
        self.assertTrue(normal.find("link:One::Step")["link"]["found"])
        self.assertEqual(normal.find("includers:Base.h"), view.find("includers:Base.h"))
        self.assertEqual(original, self.db.read_bytes())

    def test_two_units_and_multiple_overlays_do_not_interfere(self):
        one = self.view(self.commit({self.first: self.new}))
        two = self.view(self.commit({self.second: b"\n" + self.other.replace(b"Shared", b"Added")}))
        self.assertEqual(one.find("0x125")["function"]["line"], 2)
        self.assertEqual(two.find("0x125")["function"]["line"], 3)
        self.assertEqual(two.find("mentions:Shared")["text_candidates"], [])
        self.assertTrue(two.find("mentions:Added", 1)["truncated"])
        self.assertFalse(one.find("mentions:Added", 1)["truncated"])

    def test_limit_and_indexed_queries(self):
        changes = {path: b"void Added() {}\n" for path in self.extra}
        view = self.view(self.commit({**changes, self.first: self.new}))
        self.assertEqual(len(view.find("mentions:Added")["text_candidates"]), 8)
        for sql in ("SELECT * FROM functions WHERE rva=291",
                    "SELECT rva FROM functions WHERE tu='src/One.cpp' AND role='owned' ORDER BY rva LIMIT 2",
                    "SELECT path,line FROM mentions WHERE word='added' ORDER BY path,line LIMIT 2"):
            plan = [row[3] for row in view.query("EXPLAIN QUERY PLAN " + sql)]
            self.assertTrue(any(step.startswith("SEARCH ") for step in plan), plan)
            self.assertFalse(any(step.startswith("SCAN ") for step in plan), plan)
        with self.assertRaisesRegex(ValueError, "at most 8"):
            self.view(self.commit({self.second: b"\n" + self.other}))

    def test_refusal_after_first_unit_keeps_original_and_open_reader(self):
        original = self.db.read_bytes()
        one = self.view(self.commit({self.first: self.new}))
        head = self.commit({self.second: b"#include EXTRA\n" + self.other})
        with self.assertRaisesRegex(ValueError, "includes"):
            self.view(head)
        self.assertEqual(one.find("0x123")["function"]["line"], 3)
        self.assertEqual(original, self.db.read_bytes())

    def test_requires_matching_schema_tree_commit_and_source(self):
        head = self.commit({self.first: self.new})
        for rev, args in ((head, dict(refresh_from=None)), (head, dict(refresh_from=head)),
                          (head, dict(checker=self.checker)), (head, dict(refresh_from=self.base[:9])),
                          (self.base, {}), (self.tree, {})):
            with self.subTest(revision=rev, args=args), self.assertRaises((ValueError, ObjectError)):
                self.view(rev, **args)
        for statement in ("UPDATE sources SET sha='wrong'", "UPDATE functions SET line=77", "DELETE FROM includes",
                          f"UPDATE metadata SET record=replace(record,'{self.tree}','{self.base}')",
                          f"UPDATE metadata SET record=replace(record,'\"schema\": {index.VERSION}','\"schema\": {index.VERSION - 1}')",
                          "UPDATE ref_meta SET metrics='{}'", "UPDATE metadata SET record='{}'",
                          "INSERT INTO metadata SELECT record FROM metadata"):
            with self.subTest(statement=statement), closing(sqlite3.connect(self.db)) as db:
                original = self.db.read_bytes()
                with db:
                    db.execute(statement)
                with self.assertRaises(ValueError):
                    self.view(head)
            self.db.write_bytes(original)

    def test_refuses_anchor_drift_computed_includes_and_other_inputs(self):
        for body in (self.old.replace(b"0x123", b"0x124"), self.old.replace(b"0x124", b"0x126"),
                     self.old + b"\0", self.old + b"\xff", b"#include EXTRA\n" + self.old):
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.view(self.commit({self.first: body}))
        for path in ("config/map.json", "baseline/game.dat", "src/New.cpp",
                     "include/New.txt", "expected/One.cpp.json", "worklist/a.tsv"):
            before = (self.repo / path).read_bytes() if (self.repo / path).exists() else None
            head = self.commit({self.first: self.new, path: b"changed"})
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.view(head)
            self.commit({path: before})
        for path in (self.second, "include/Base.h"):
            before = (self.repo / path).read_bytes()
            with self.subTest(deleted=path), self.assertRaises(ValueError):
                self.view(self.commit({path: None}))
            self.commit({path: before})

    def test_literal_include_changes_update_edges_and_exact_impact(self):
        removed = self.commit({self.first: self.old.replace(b"Base.h", b"Missing.h")})
        view = self.view(removed)
        self.assertEqual(view.find("tu:One.cpp")["direct_includes"], [])
        includers = view.find("includers:Base.h")
        self.assertEqual(includers["direct_includers"], [self.second])
        self.assertEqual(includers["impact_count"], 1)
        self.assertEqual(includers["impact_sample"], [self.second])
        for sql in ("SELECT target FROM includes WHERE path='src/One.cpp' AND target<>'*' ORDER BY target LIMIT 2",
                    "SELECT path FROM includes WHERE target='include/Base.h' ORDER BY path LIMIT 2",
                    "SELECT count,units FROM impact WHERE target='include/Base.h'"):
            plan = [row[3] for row in view.query("EXPLAIN QUERY PLAN " + sql)]
            self.assertTrue(any(step.startswith("SEARCH ") for step in plan), plan)
            self.assertFalse(any(step.startswith("SCAN ") for step in plan), plan)

    def test_existing_header_edit_updates_declarations_inventory_and_stays_indexed(self):
        updated_header = b"struct Base {\n    void Fresh();\n    void Extra();\n};\n"
        head = self.commit({"include/Base.h": updated_header, self.first: self.new})
        view = self.view(head)
        self.assertEqual(view.meta["changed_headers"], ["include/Base.h"])
        self.assertEqual(view.meta["changed_tus"], [self.first])
        self.assertEqual(view.meta["header_inventory"]["declarations"], 3)
        self.assertEqual(view.find("decl:Base::Step")["declarations"], [])
        fresh = view.find("decl:Base::Fresh")["declarations"]
        self.assertEqual(fresh, [dict(path="include/Base.h", line=2, name="Base::Fresh", kind="function")])
        self.assertEqual(len(view.find("decl:Base::*")["declarations"]), 2)
        file_view = view.find("file:Base.h")
        self.assertEqual([d["name"] for d in file_view["declarations"]], ["Base", "Base::Fresh", "Base::Extra"])
        self.assertEqual(view.find("mentions:Fresh")["text_candidates"], [dict(path="include/Base.h", line=2)])
        # Verify decl overlay queries stay indexed with no table scans.
        statements = []
        view.db.set_trace_callback(statements.append)
        try:
            view.find("decl:Base::Fresh")
            view.find("decl:Base::*")
            view.find("file:Base.h")
            view.find("mentions:Fresh")
        finally:
            view.db.set_trace_callback(None)
        self.assertTrue(statements)
        for sql in statements:
            with self.subTest(sql=sql):
                plan = [r[3] for r in view.query("EXPLAIN QUERY PLAN " + sql)]
                self.assertFalse(any(step.startswith("SCAN ") for step in plan), plan)
        view.close()
        # Tampering with main.declarations fails closed on header refresh.
        original = self.db.read_bytes()
        try:
            with closing(sqlite3.connect(self.db)) as db, db:
                db.execute("DELETE FROM declarations WHERE path='include/Base.h'")
            with self.assertRaisesRegex(ValueError, "declarations"):
                self.view(head)
        finally:
            self.db.write_bytes(original)

    def test_non_indexed_files_and_c_units_refresh_cleanly(self):
        # Non-indexed-only commit (e.g. tools/ or docs/) refreshes with zero TU edits.
        tools_head = self.commit({"tools/helper.py": b"x = 1\n", "docs/note.md": b"hi\n"})
        view = self.view(tools_head)
        self.assertEqual(view.meta["changed_tus"], [])
        self.assertTrue(view.meta["navigation_only"])
        self.assertEqual(view.meta["measured"], 0)
        self.assertEqual(view.find("0x123")["function"]["line"], 2)
        self.assertIsNone(view.find("0x123")["function"]["status"])
        with self.assertRaises(sqlite3.DatabaseError):
            view.query("SELECT * FROM prepared")
        # Non-indexed file alongside a TU edit also refreshes cleanly.
        mixed = self.commit({self.first: self.new, "NOTICE": b"attribution\n"})
        mview = self.view(mixed)
        self.assertEqual(mview.meta["changed_tus"], [self.first])
        self.assertEqual(mview.find("0x123")["function"]["line"], 3)

    def test_cli_without_references_and_build_refusal(self):
        with closing(sqlite3.connect(self.db)) as db, db:
            meta = json.loads(db.execute("SELECT record FROM metadata").fetchone()[0])
            for key in ("references", "prepared", "link"):
                del meta[key]
            db.execute("UPDATE metadata SET record=?", (json.dumps(meta),))
        head = self.commit({self.first: self.new})
        args = ["navigate", "--db", str(self.db), "--repo", str(self.repo), "--rev", head,
                "--refresh-from", self.base]
        with patch.object(sys, "argv", args + ["find", "0x123"]), redirect_stdout(io.StringIO()) as out:
            navigate.main()
        self.assertNotIn("references", json.loads(out.getvalue())["function"])
        with patch.object(sys, "argv", args + ["build"]), self.assertRaises(ValueError):
            navigate.main()

    def test_added_headers_alone_and_multiple_match_full_rebuild_and_stay_indexed(self):
        original = self.db.read_bytes()
        # Single added header with no edited existing headers activates decl overlay cleanly.
        solo = self.commit({"include/New/Solo.h": b'#include "Base.h"\nstruct Solo {\n    void Ping();\n};\n'})
        view = self.view(solo)
        self.assertEqual(view.meta["changed_tus"], [])
        self.assertEqual(view.meta["changed_headers"], ["include/New/Solo.h"])
        self.assertEqual(view.meta["added_headers"], ["include/New/Solo.h"])
        self.assert_full_rebuild_parity(solo, view)
        self.assertEqual(view.find("decl:Solo::Ping")["declarations"],
                         [dict(path="include/New/Solo.h", line=3, name="Solo::Ping", kind="function")])
        self.assertEqual(view.find("file:Solo.h")["direct_includes"], ["include/Base.h"])
        self.assertEqual(view.find("file:New/Solo.h")["path"], "include/New/Solo.h")
        self.assertEqual(view.find("includers:Solo.h")["impact_count"], 0)
        self.assertEqual(view.find("includers:Base.h")["direct_includers"],
                         ["include/New/Solo.h", self.first, self.second])
        self.assertEqual(view.find("mentions:Ping")["text_candidates"], [dict(path="include/New/Solo.h", line=3)])
        # Verify queries stay indexed: no full table scans on main tables.
        for sql in ("SELECT path FROM sources WHERE filename='solo.h' ORDER BY path LIMIT 2",
                    "SELECT path FROM sources WHERE path='include/New/Solo.h'",
                    "SELECT count,units FROM impact WHERE target='include/New/Solo.h'",
                    "SELECT target FROM includes WHERE path='include/New/Solo.h' AND target<>'*' ORDER BY target LIMIT 2",
                    "SELECT line,name,kind FROM declarations WHERE path='include/New/Solo.h' ORDER BY line,name,kind LIMIT 2"):
            plan = [r[3] for r in view.query("EXPLAIN QUERY PLAN " + sql)]
            self.assertTrue(any(step.startswith("SEARCH ") for step in plan), plan)
            self.assertFalse(any(step.startswith("SCAN ") for step in plan), plan)
        sp_plan = [r[3] for r in view.query(
            "EXPLAIN QUERY PLAN SELECT DISTINCT path FROM source_paths WHERE suffix='solo.h' ORDER BY suffix,path LIMIT 2")]
        self.assertTrue(any("SEARCH main.source_paths" in step for step in sp_plan), sp_plan)
        self.assertTrue(any("SEARCH added_source_paths" in step for step in sp_plan), sp_plan)
        self.assertFalse(any("SCAN main." in step for step in sp_plan), sp_plan)
        self.assertEqual(original, self.db.read_bytes())

        # Multiple added headers (including a cycle and a header under src/) + edited header + edited TU.
        multi = self.commit({
            self.first: b'#include "Alpha.h"\n' + self.new,
            "include/Base.h": b"struct Base { void Step(); void Updated(); };\n",
            "include/Alpha.h": b'#include "Beta.inl"\nstruct Alpha { void A(); };\n',
            "src/sub/Beta.inl": b'#include "Alpha.h"\n#include "Base.h"\nstruct Beta { void B(); };\n',
        })
        mview = self.view(multi)
        self.assertEqual(mview.meta["added_headers"], ["include/Alpha.h", "include/New/Solo.h", "src/sub/Beta.inl"])
        self.assertEqual(mview.meta["changed_headers"],
                         ["include/Alpha.h", "include/Base.h", "include/New/Solo.h", "src/sub/Beta.inl"])
        self.assert_full_rebuild_parity(multi, mview)
        self.assertEqual(mview.find("tu:Beta.inl")["paths"], [])
        self.assertEqual([d["name"] for d in mview.find("file:Beta.inl")["declarations"]], ["Beta", "Beta::B"])
        self.assertEqual(mview.find("includers:Alpha.h")["impact_sample"], [self.first])
        self.assertEqual(mview.find("includers:Beta.inl")["impact_sample"], [self.first])
        self.assertEqual(mview.find("includers:Base.h")["impact_sample"], [self.first, self.second])

    def test_added_header_resolves_unchanged_and_edited_includes_and_transitive_impact(self):
        # Rebuild fixture where unchanged Two.cpp already has an unresolved #include "Future.h"
        # and One.cpp does not include Base.h yet.
        self.base = self.commit({
            self.first: b'#include "Future.h"\n// FUNCTION: BFME2 0x123\nvoid One::Step() {}\n'
                        b'// FUNCTION: BFME2 0x124\nvoid One::Next() {}\n',
            self.second: b'#include "Future.h"\n// FUNCTION: BFME2 0x125\nvoid Two::Step() {}\n',
            "include/Base.h": b"struct Base { void Step(); };\n",
        })
        self.tree = self.git.tree_oid(self.base)
        self.db.unlink()
        with closing(sqlite3.connect(self.db)) as db, db:
            self.build_fixture(db)

        # Commit adds Future.h (which includes Base.h) and edits One.cpp without touching its #include line.
        head = self.commit({
            "include/Future.h": b'#include "Base.h"\nstruct Future { void Run(); };\n',
            self.first: b'#include "Future.h"\n\n// FUNCTION: BFME2 0x123\nvoid One::Step() { Run(); }\n'
                        b'// FUNCTION: BFME2 0x124\nvoid One::Next() {}\n',
        })
        view = self.view(head)
        self.assert_full_rebuild_parity(head, view)
        self.assertEqual(view.find("tu:One.cpp")["direct_includes"], ["include/Future.h"])
        self.assertEqual(view.find("tu:Two.cpp")["direct_includes"], ["include/Future.h"])
        self.assertEqual(view.find("includers:Future.h")["direct_includers"], [self.first, self.second])
        self.assertEqual(view.find("includers:Base.h")["direct_includers"], ["include/Future.h"])
        self.assertEqual(view.find("includers:Base.h")["impact_count"], 2)
        self.assertEqual(view.find("includers:Base.h")["impact_sample"], [self.first, self.second])

    def test_added_header_suffix_and_parent_traversal_collisions_update_ambiguous_includes(self):
        self.base = self.commit({
            "include/Base.h": None,
            "include/a/Base.h": b"struct BaseA { void A(); };\n",
            "include/Other.h": b"struct Other {};\n",
            self.first: b'#include "a/Base.h"\n// FUNCTION: BFME2 0x123\nvoid One::Step() {}\n'
                        b'// FUNCTION: BFME2 0x124\nvoid One::Next() {}\n',
            self.second: b'#include "../a/Base.h"\n#include "Other.h"\n// FUNCTION: BFME2 0x125\nvoid Two::Step() {}\n',
            "src/More0.cpp": b'#include "Base.h"\n#include "Other.h"\n',
        })
        self.tree = self.git.tree_oid(self.base)
        self.db.unlink()
        with closing(sqlite3.connect(self.db)) as db, db:
            self.build_fixture(db)

        head = self.commit({"include/b/Base.h": b"struct BaseB { void B(); };\n"})
        view = self.view(head)
        self.assert_full_rebuild_parity(head, view)
        # a/Base.h stays unambiguous for One.cpp, while ../a/Base.h and Base.h become ambiguous.
        one = view.find("tu:One.cpp")
        self.assertEqual(one["direct_includes"], ["include/a/Base.h"])
        self.assertFalse(one["direct_includes_ambiguous"])
        for unit in ("tu:Two.cpp", "tu:More0.cpp"):
            res = view.find(unit)
            self.assertEqual(res["direct_includes"], ["include/Other.h", "include/a/Base.h", "include/b/Base.h"])
            self.assertTrue(res["direct_includes_ambiguous"])
        self.assertTrue(view.find("includers:a/Base.h")["include_target_ambiguous"])
        self.assertTrue(view.find("includers:b/Base.h")["include_target_ambiguous"])
        self.assertFalse(view.find("includers:Other.h")["include_target_ambiguous"])
        amb_file = view.find("file:Base.h")
        self.assertTrue(amb_file["path_ambiguous"])
        self.assertEqual(amb_file["paths"], ["include/a/Base.h", "include/b/Base.h"])

    def test_added_header_case_collision_matches_full_rebuild(self):
        # Commit include/base.h alongside existing include/Base.h via Git plumbing (case-sensitive tree).
        head = self.commit_tree_entries(self.base, [("100644", "include/base.h", b"struct LowerBase { void Low(); };\n")])
        view = self.view(head)
        self.assert_full_rebuild_parity(head, view)
        self.assertEqual(view.find("file:include/Base.h")["path"], "include/Base.h")
        self.assertEqual(view.find("file:include/base.h")["path"], "include/base.h")
        self.assertEqual(view.find("file:include/BASE.h")["paths"], ["include/Base.h", "include/base.h"])
        self.assertEqual(view.find("file:Base.h")["paths"], ["include/Base.h", "include/base.h"])
        self.assertTrue(view.find("tu:One.cpp")["direct_includes_ambiguous"])
        self.assertEqual(view.find("tu:One.cpp")["direct_includes"], ["include/Base.h", "include/base.h"])
        self.assertEqual(view.find("decl:LowerBase::Low")["declarations"],
                         [dict(path="include/base.h", line=1, name="LowerBase::Low", kind="function")])

    def test_added_header_with_unchanged_computed_include_matches_full_rebuild(self):
        self.base = self.commit({
            "src/More0.cpp": b'#include DYNAMIC_HEADER\n#include "Future.h"\n',
            "include/Dyn.h": b"#include COMPUTED_HDR\n",
            "src/More1.cpp": b'#include "Bridge.h"\n',
        })
        self.tree = self.git.tree_oid(self.base)
        self.db.unlink()
        with closing(sqlite3.connect(self.db)) as db, db:
            self.build_fixture(db)

        # Subcase 1: isolated added header still inherits existing computed-include star impact.
        isolated = self.commit({"include/Isolated.h": b"struct Isolated {};\n"})
        iview = self.view(isolated)
        self.assert_full_rebuild_parity(isolated, iview)
        self.assertEqual(iview.find("includers:Isolated.h")["impact_sample"], ["src/More0.cpp"])

        # Subcase 2: unchanged file with both computed include and newly-resolved literal include,
        # plus an added bridge header connecting More1.cpp to Dyn.h's computed include.
        bridged = self.commit({
            "include/Future.h": b"struct Future {};\n",
            "include/Bridge.h": b'#include "Dyn.h"\nstruct Bridge {};\n',
        })
        bview = self.view(bridged)
        self.assert_full_rebuild_parity(bridged, bview)
        more0 = bview.find("tu:More0.cpp")
        self.assertTrue(more0["computed_includes"])
        self.assertEqual(more0["direct_includes"], ["include/Future.h"])
        # More1.cpp now reaches Dyn.h -> *, so even Isolated.h's impact includes both More0 and More1.
        self.assertEqual(bview.find("includers:Isolated.h")["impact_sample"], ["src/More0.cpp", "src/More1.cpp"])

    def test_added_header_refusals_limits_and_provenance_safeguards(self):
        from navigate_refresh import _check_header
        original = self.db.read_bytes()
        # Computed include, binary NUL, invalid UTF-8 in added header all fail closed.
        for body in (b"#include DYNAMIC\n", b"struct X {};\0\n", b"struct X {};\xff\n"):
            head = self.commit_tree_entries(self.base, [("100644", "include/Bad.h", body)])
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.view(head)
        # Non-regular modes (executable, symlink) and unsafe paths fail closed.
        for mode, path in (("100755", "include/Exec.h"), ("120000", "include/Link.h"),
                           ("100644", "include/bad name.h"), ("100644", "include/bad$name.h")):
            head = self.commit_tree_entries(self.base, [(mode, path, b"struct X {};\n")])
            with self.subTest(mode=mode, path=path), self.assertRaises(ValueError):
                self.view(head)
        for bad_path in ("include/con.h", "include/.git/Bad.h", "include/dir./Bad.h", "include/../Bad.h"):
            with self.subTest(bad_path=bad_path), self.assertRaises(ValueError):
                _check_header(bad_path)
        # Exceeding MAX_HEADERS across edited + added headers fails closed (16 ok, 17 refused).
        sixteen = self.commit_tree_entries(
            self.base, [("100644", f"include/H{i:02}.h", f"struct H{i:02} {{}};\n".encode()) for i in range(16)])
        ok_view = self.view(sixteen)
        self.assertEqual(len(ok_view.meta["added_headers"]), 16)
        # Mid-refresh refusal on another header keeps original DB and existing open overlay intact.
        seventeen = self.commit_tree_entries(
            self.base, [("100644", f"include/H{i:02}.h", f"struct H{i:02} {{}};\n".encode()) for i in range(17)])
        with self.assertRaisesRegex(ValueError, "at most 16"):
            self.view(seventeen)
        self.assertEqual(ok_view.find("file:H00.h")["path"], "include/H00.h")
        ok_view.close()
        # Tampering with base DB sources, source_paths, declarations, includes, or inventory fails closed.
        good_add = self.commit_tree_entries(self.base, [("100644", "include/BrandNew.h", b"struct BrandNew {};\n")])
        collide_add = self.commit_tree_entries(self.base, [("100644", "include/sub/Base.h", b"struct SubBase {};\n")])
        for head, stmt in (
            (good_add, "DELETE FROM sources WHERE path='include/Base.h'"),
            (good_add, "INSERT INTO source_paths VALUES ('brandnew.h','include/Base.h',0)"),
            (good_add, "INSERT INTO declarations VALUES ('include/BrandNew.h',1,'BrandNew','struct')"),
            (good_add, "UPDATE metadata SET record=replace(record,'\"headers\": 1','\"headers\": 9')"),
            (collide_add, "DELETE FROM includes WHERE path='src/Two.cpp'"),
        ):
            with self.subTest(stmt=stmt):
                try:
                    with closing(sqlite3.connect(self.db)) as db, db:
                        db.execute(stmt)
                    with self.assertRaises(ValueError):
                        self.view(head)
                finally:
                    self.db.write_bytes(original)
        self.assertEqual(original, self.db.read_bytes())

    def test_opaque_header_declarations_refresh_parity_tamper_refusal_and_indexed_plans(self):
        original = self.db.read_bytes()
        # Edit existing header to add default-arg method, operators, and negative constructs,
        # plus add a brand new header with nested-class opaque declarations.
        edited_base = (
            b"struct Base {\n"
            b"    void Step(int count = 0);\n"
            b"    Base& operator=(const Base& rhs);\n"
            b"    static void* operator new(unsigned int n) { return 0; }\n"
            b"    operator bool() const { return true; }\n"
            b"    int m_bad = 0;\n"
            b"    void Broken(int x = 0)\n"
            b"};\n"
        )
        added_ops = (
            b"struct Outer {\n"
            b"    struct Inner {\n"
            b"        bool operator()(int a, int b = 0) const { return a < b; }\n"
            b"        static void operator delete[](void* p);\n"
            b"        void Helper(int x = 1, int y = 2);\n"
            b"        friend Outer operator+(const Outer&, const Outer&);\n"
            b"    };\n"
            b"};\n"
        )
        head = self.commit({
            "include/Base.h": edited_base,
            "include/Ops.h": added_ops,
        })
        view = self.view(head)
        self.assert_full_rebuild_parity(head, view)
        # Honest coverage counts: gate declarations != opaque_candidates, opaque_regions intact.
        hi = view.meta["header_inventory"]
        self.assertEqual(hi["headers"], 2)
        self.assertEqual(hi["declarations"], 3)  # Base, Outer, Outer::Inner
        self.assertEqual(hi["opaque_candidates"], 6)
        self.assertGreaterEqual(hi["opaque_regions"], hi["opaque_candidates"])
        # Positive opaque lookups carry explicitly opaque kinds and lexical_header_subset coverage.
        step = view.find("decl:Base::Step")
        self.assertEqual(step["coverage"], "lexical_header_subset")
        self.assertEqual(step["declarations"], [
            dict(path="include/Base.h", line=2, name="Base::Step", kind="opaque-function")])
        self.assertEqual(view.find("decl:Base::operator=")["declarations"], [
            dict(path="include/Base.h", line=3, name="Base::operator=", kind="opaque-operator")])
        self.assertEqual(view.find("decl:Base::operator new")["declarations"], [
            dict(path="include/Base.h", line=4, name="Base::operator new", kind="opaque-operator")])
        self.assertEqual(view.find("decl:Outer::Inner::operator()")["declarations"], [
            dict(path="include/Ops.h", line=3, name="Outer::Inner::operator()", kind="opaque-operator")])
        self.assertEqual(view.find("decl:Outer::Inner::operator delete[]")["declarations"], [
            dict(path="include/Ops.h", line=4, name="Outer::Inner::operator delete[]", kind="opaque-operator")])
        self.assertEqual(view.find("decl:Outer::Inner::Helper")["declarations"], [
            dict(path="include/Ops.h", line=5, name="Outer::Inner::Helper", kind="opaque-function")])
        # Negative constructs (conversion operator, missing semicolon, field init, friend) stay unindexed.
        for missed in ("decl:Base::Broken", "decl:Base::m_bad", "decl:Outer::Inner::operator+"):
            self.assertEqual(view.find(missed)["declarations"], [])
        # Verify overlay queries stay indexed with no table scans or LIKE.
        statements = []
        view.db.set_trace_callback(statements.append)
        try:
            for q in ("decl:Base::Step", "decl:Base::operator new", "decl:Outer::Inner::operator()",
                      "decl:Base::oper*", "file:Base.h", "file:Ops.h"):
                view.find(q)
        finally:
            view.db.set_trace_callback(None)
        self.assertTrue(statements)
        for sql in statements:
            plan = [r[3] for r in view.query("EXPLAIN QUERY PLAN " + sql)]
            self.assertFalse(any(step.startswith("SCAN ") for step in plan), (sql, plan))
            self.assertNotIn(" LIKE ", sql.upper())
        view.close()
        # Removing opaque_candidates from base metadata or inflating it past opaque_regions fails closed.
        for stmt in (
            "UPDATE metadata SET record=replace(record,'\"opaque_candidates\": 0','\"opaque_candidates\": 5')",
            "UPDATE metadata SET record=replace(record,', \"opaque_candidates\": 0','')",
        ):
            with self.subTest(stmt=stmt):
                try:
                    with closing(sqlite3.connect(self.db)) as db, db:
                        db.execute(stmt)
                    with self.assertRaises(ValueError):
                        self.view(head)
                finally:
                    self.db.write_bytes(original)
        self.assertEqual(original, self.db.read_bytes())


if __name__ == "__main__":
    unittest.main()
