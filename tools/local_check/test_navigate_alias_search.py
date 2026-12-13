"""Focused offline tests for precomputed alias_search indexing and batched summaries."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import navigate
import navigator_index as index
from tools.gates.git_objects import Git


def _reference_summaries(db, keys, *, context_rva=None, alias_filter=None, limit=navigate.DEFAULT_LIMIT):
    """Exact pre-optimization Search._summaries semantics for byte-for-byte JSON parity."""
    if not keys:
        return []
    marks = ",".join("?" for _ in keys)
    fields = "rva,name,role,tu,line,size,status,proven,verified"
    if context_rva is not None:
        fields += ",owner,tier,confidence,evidence,percent"
    summaries = {row["rva"]: dict(row) for row in db.execute(
        f"SELECT {fields} FROM functions WHERE rva IN ({marks})", keys)}
    items = []
    for rva in keys:
        row = summaries[rva]
        row["rva"] = navigate.address(rva)
        if context_rva is not None:
            row["offset"] = context_rva - rva
        for key in ("proven", "verified"):
            if row[key] is not None:
                row[key] = bool(row[key])
        row["label"] = (db.execute("SELECT label FROM names WHERE name=? AND rva=?",
                                   (row["name"], rva)).fetchone() or ("",))[0] if row["name"] else ""
        if alias_filter is not None:
            matched = []
            for sym, lbl in db.execute(
                    "SELECT name, label FROM names WHERE rva=? AND name<>? ORDER BY name LIMIT ?",
                    (rva, row["name"], index.MAX_RESULTS + 1)):
                folded = "\n".join(q.casefold() for q in index.symbol_search_names(sym, lbl))
                if alias_filter(sym, folded):
                    matched.append({"name": sym, "label": lbl} if lbl else {"name": sym})
                    if len(matched) >= limit:
                        break
            if matched:
                row["matched_aliases"] = matched
        items.append(row)
    return items


class AliasSearchIndexTests(unittest.TestCase):
    revision = "b" * 40
    tu_a = "src/a/Window.cpp"
    tu_b = "src/b/Window.cpp"

    def _build_db(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript(index.SCHEMA)
        files = {
            self.tu_a: b"".join(f"// FUNCTION: BFME2 0x{0x1000 + i * 0x10:X}\n".encode() for i in range(60)),
            self.tu_b: b"".join(f"// FUNCTION: BFME2 0x{0x2000 + i * 0x10:X}\n".encode() for i in range(60)),
        }
        entries = {p: SimpleNamespace(oid=p, regular=True) for p in files}
        git = SimpleNamespace(read_blob=lambda oid, limit: (len(files[oid]), files[oid]))
        anchors, coverage = index.index_sources(db, git, entries)

        rows = {}
        labels = {}
        # 110 rows for broad limit=100 coverage + rich alias/operator/colon/fallback cases.
        for i in range(110):
            rva = (0x1000 + i * 0x10) if i < 60 else (0x2000 + (i - 60) * 0x10)
            owner = "a" if i < 60 else "b"
            primary = f"?winDraw{i:03d}@GameWindow@@QAEXXZ"
            aliases = []
            if i == 0:
                # Heavy ICF-folded row testing MAX_RESULTS + 1 (=101) scan cap and primary exclusion:
                # 98 non-matching aliases sorting before '?win...',
                # 1 unsearchable alias sorting before '?win...' (index 98 -> still counts toward cap!),
                # 1 matching alias at index 99 (slot 100),
                # primary '?winDraw000@GameWindow@@QAEXXZ' sorts between index 99 and 100,
                # 1 matching alias at index 100 (slot 101 -> MUST be included),
                # 3 matching aliases at indices 101..103 (slots 102..104 -> MUST be excluded).
                for k in range(index.MAX_RESULTS - 2):
                    aliases.append(f"?A{k:03d}_Noise@Fold@@QAEXXZ")
                aliases.append("$L00001")
                al_100 = "?winAlpha@GameWindow@@QAEXXZ"
                al_101 = "?winExactBoundary@GameWindow@@QAEXXZ"
                past = [f"?winPast{k:02d}@GameWindow@@QAEXXZ" for k in range(3)]
                aliases.extend((al_100, al_101, *past))
                labels[al_100] = "public: void __thiscall GameWindow::winAlpha(void)"
                labels[al_101] = "public: void __thiscall GameWindow::winExactBoundary(void)"
                labels[past[0]] = "public: void __thiscall GameWindow::winPast00(void)"
            elif i == 1:
                # Unlabelled GameWindow alias + nested UI::GameWindow alias + non-matching GameWindowEx
                aliases.extend((
                    "?winSetPosition@GameWindow@@QAEXHH@Z",
                    "?winShow@GameWindow@UI@@QAEX_N@Z",
                    "?winIgnore@GameWindowEx@@QAEXXZ",
                ))
            elif i == 2:
                # Operators: literal operator*, operator->*, operator=, operator+=, operator new[],
                # template operator==, plus deleting dtor (2 search names) and stdcall (2 search names)
                aliases.extend((
                    "??DBox@@QAEHH@Z",
                    "??JBox@@QAEHH@Z",
                    "??4Box@@QAEAAV0@ABV0@@Z",
                    "??YBox@@QAEAAV0@H@Z",
                    "??_U@YAPAXI@Z",
                    "??$?8H@_STL@@YA_NHH@Z",
                    "??_GGameWindow@@UAEPAXI@Z",
                    "_WinMain@16",
                ))
                labels["??DBox@@QAEHH@Z"] = "public: int __thiscall Box::operator*(int)"
                labels["??4Box@@QAEAAV0@ABV0@@Z"] = "public: class Box & __thiscall Box::operator=(class Box const &)"
            elif i == 3:
                # Label-fallback aliases: symbols that fail parse_symbol AND WORD/QUAL_IDENT,
                # so symbol_search_names falls back to _label_name(label).
                fb_gw = "?bad_gw@!invalid@@@"
                fb_op = "?bad_op@!invalid@@@"
                fb_fnptr = "?bad_fnptr@!invalid@@@"
                fb_empty = "?bad_nolabel@!invalid@@@"
                aliases.extend((fb_gw, fb_op, fb_fnptr, fb_empty))
                labels[fb_gw] = "public: void __thiscall GameWindow::fallbackDraw(int)"
                labels[fb_op] = "public: void __thiscall Box::operator<<=(int)"
                labels[fb_fnptr] = "void (__cdecl * __thiscall GameWindow::getHandler(int))(float)"
            elif i == 4:
                # Duplicate operator*, operator->*, operator+=, operator<<= on a second RVA so queries are ambiguous summaries
                aliases.extend((
                    "??DBox@@QAEHM@Z",
                    "??JBox@@QAEHM@Z",
                    "??4Box@@QAEAAV0@H@Z",
                    "??YBox@@QAEAAV0@M@Z",
                    "??_GGameWindow@@UAEPAXH@Z",
                    "_WinMain@16",
                ))
            elif i == 5:
                # Second RVA with label-fallback aliases to ensure ambiguous summary path is exercised
                fb_gw2 = "?bad_gw2@!invalid@@@"
                fb_op2 = "?bad_op2@!invalid@@@"
                aliases.extend((fb_gw2, fb_op2))
                labels[fb_gw2] = "public: void __thiscall GameWindow::fallbackResize(int)"
                labels[fb_op2] = "public: void __thiscall Box::operator<<=(float)"
            elif i % 7 == 0:
                aliases.append(f"?winAlias{i:03d}@GameWindow@@QAEXXZ")
            rows[rva] = dict(
                role="icf_fold" if i == 0 else "owned",
                object=owner,
                size=16,
                name=primary,
                accepted_names=aliases,
            )

        index.insert_rows(db, rows, {"a": self.tu_a, "b": self.tu_b}, anchors, labels, {})
        meta = dict(schema=index.VERSION, revision=self.revision, checker=None,
                    measured=0, hosted_verified=False, header_inventory=coverage)
        return db, navigate.Search(db, meta, prepared=False)

    def _trace_indexed(self, db, fn):
        statements = []
        db.set_trace_callback(statements.append)
        try:
            result = fn()
        finally:
            db.set_trace_callback(None)
        self.assertTrue(statements)
        for sql in statements:
            plan = [r[3] for r in db.execute("EXPLAIN QUERY PLAN " + sql)]
            self.assertFalse(any(step.startswith("SCAN ") for step in plan), (sql, plan))
            self.assertNotIn(" LIKE ", sql.upper())
        return result, statements

    def test_alias_search_stores_only_non_primary_names_with_compact_folded_scalars(self):
        db, view = self._build_db()
        # Never stores primary names
        prim_overlap = db.execute(
            "SELECT count(*) FROM alias_search a JOIN functions f ON f.rva=a.rva AND f.name=a.name"
        ).fetchone()[0]
        self.assertEqual(prim_overlap, 0)
        # Exact 1-to-1 row count with non-primary rows in names
        expected_count = db.execute(
            "SELECT count(*) FROM names n JOIN functions f ON f.rva=n.rva WHERE n.name<>f.name"
        ).fetchone()[0]
        actual_count = db.execute("SELECT count(*) FROM alias_search").fetchone()[0]
        self.assertEqual(actual_count, expected_count)
        # Multi-identity aliases use newline-separated compact scalar (not suffix expansion)
        dtor = db.execute(
            "SELECT search FROM alias_search WHERE rva=? AND name=?",
            (0x1020, "??_GGameWindow@@UAEPAXI@Z"),
        ).fetchone()[0]
        self.assertEqual(
            dtor,
            "gamewindow::`scalar deleting dtor'\ngamewindow::`scalar deleting destructor'",
        )
        # Unsearchable aliases still get a row with empty search string to preserve scan caps
        unsearchable = db.execute(
            "SELECT search FROM alias_search WHERE rva=? AND name=?",
            (0x1000, "$L00001"),
        ).fetchone()[0]
        self.assertEqual(unsearchable, "")

    def test_gamewindow_colon_prefix_ops_aliases_and_label_fallback(self):
        db, view = self._build_db()

        queries = [
            # Colon-prefix query that broke hand-coded mangled component pre-filters
            ("name:GameWindow:*", 100),
            ("name:GameWindow::*", 100),
            ("name:UI::GameWindow:*", 12),
            ("name:GameWindow::win*", 100),
            # Literal operator* and operator->* (must NOT act as prefix)
            ("name:operator*", 12),
            ("name:operator->*", 12),
            ("name:Box::operator*", 12),
            ("name:Box::operator->*", 12),
            # Other operators & operator prefix
            ("name:Box::operator=", 12),
            ("name:Box::operator+=", 12),
            ("name:Box::operator<<=", 12),
            ("name:Box::oper*", 12),
            ("name:operator new[]", 12),
            ("name:_STL::operator==", 12),
            # Multi-identity aliases: deleting destructors + stdcall
            ("name:GameWindow::`scalar deleting dtor'", 12),
            ("name:GameWindow::`scalar deleting destructor'", 12),
            ("name:WinMain", 12),
            ("name:_WinMain@16", 12),
            # Label fallback aliases (exact & prefix & colon-prefix)
            ("name:GameWindow::fallback*", 12),
            ("name:GameWindow::getHandler", 12),
            ("name:fallbackDraw", 12),
            # Symbol exact & prefix + combined where clauses
            ("symbol:?winSetPosition@GameWindow@@QAEXHH@Z", 12),
            ("symbol:?win*", 100),
            ("where:name:GameWindow:* role:owned", 100),
            ("where:name:Box::operator* name:Box::operator+=", 12),
            ("where:name:GameWindow:* symbol:??DBox@@*", 100),
        ]

        for q, lim in queries:
            with self.subTest(query=q, limit=lim):
                # Indexed path must NEVER invoke symbol_search_names during summary filtering
                with patch.object(navigate, "symbol_search_names",
                                  side_effect=AssertionError("must use precomputed alias_search")):
                    res, stmts = self._trace_indexed(db, lambda q=q, lim=lim: view.find(q, lim))
                self.assertLessEqual(len(stmts), 6, (q, len(stmts)))
                # Recompute every candidate from its original spelling and label.
                with patch.object(view, "_summaries", side_effect=lambda keys, **kw: _reference_summaries(db, keys, **kw)):
                    reference = view.find(q, lim)
                self.assertEqual(navigate.pack(res), navigate.pack(reference), q)

        # Verify specific expected alias matches on key cases
        gw = view.find("name:GameWindow:*", 100)
        by_rva = {m["rva"]: m for m in gw["matches"]}
        # Unlabelled GameWindow + nested UI::GameWindow matched; GameWindowEx excluded
        self.assertEqual(
            [a["name"] for a in by_rva["0x00001010"]["matched_aliases"]],
            ["?winSetPosition@GameWindow@@QAEXHH@Z", "?winShow@GameWindow@UI@@QAEX_N@Z"],
        )
        # Label-fallback aliases matched via GameWindow:*
        self.assertEqual(
            [a["name"] for a in by_rva["0x00001030"]["matched_aliases"]],
            ["?bad_fnptr@!invalid@@@", "?bad_gw@!invalid@@@"],
        )
        # Cap parity on 0x1000: slot 100 & slot 101 included, slots 102+ excluded
        self.assertEqual(
            [a["name"] for a in by_rva["0x00001000"]["matched_aliases"]],
            ["?winAlpha@GameWindow@@QAEXXZ", "?winExactBoundary@GameWindow@@QAEXXZ"],
        )
        # Literal operator* does NOT match operator*= or operator->*
        op_star = view.find("name:Box::operator*", 12)
        self.assertTrue(op_star["ambiguous"])
        self.assertEqual(
            [m["matched_aliases"] for m in op_star["matches"]],
            [
                [{"name": "??DBox@@QAEHH@Z", "label": "public: int __thiscall Box::operator*(int)"}],
                [{"name": "??DBox@@QAEHM@Z"}],
            ],
        )
        # Label-fallback operator<<= matched on both RVAs
        op_lsh = view.find("name:Box::operator<<=", 12)
        self.assertTrue(op_lsh["ambiguous"])
        self.assertEqual(
            [m["matched_aliases"][0]["name"] for m in op_lsh["matches"]],
            ["?bad_op@!invalid@@@", "?bad_op2@!invalid@@@"],
        )
        # Mangled operator+= matched on both RVAs
        op_pe = view.find("name:Box::operator+=", 12)
        self.assertTrue(op_pe["ambiguous"])
        self.assertEqual(
            [m["matched_aliases"][0]["name"] for m in op_pe["matches"]],
            ["??YBox@@QAEAAV0@H@Z", "??YBox@@QAEAAV0@M@Z"],
        )

    def test_exact_json_key_order_cap_and_bounded_sql_counts(self):
        db, view = self._build_db()
        keys = [0x1000 + i * 0x10 for i in range(60)] + [0x2000 + i * 0x10 for i in range(40)]
        # 1. The primary label is fetched in the same query.
        got_plain, stmts_plain = self._trace_indexed(db, lambda: view._summaries(keys, limit=100))
        ref_plain = _reference_summaries(db, keys, limit=100)
        self.assertEqual(navigate.pack(got_plain), navigate.pack(ref_plain))
        self.assertEqual(len(stmts_plain), 1)

        # 2. context_rva != None preserves exact extended key ordering
        got_ctx, _ = self._trace_indexed(db, lambda: view._summaries(keys[:5], context_rva=0x1004, limit=12))
        ref_ctx = _reference_summaries(db, keys[:5], context_rva=0x1004, limit=12)
        self.assertEqual(navigate.pack(got_ctx), navigate.pack(ref_ctx))
        self.assertEqual(list(got_ctx[0].keys()), list(ref_ctx[0].keys()))

        # 3. The alias filter adds one indexed query.
        af = navigate._match_name("GameWindow:*")
        got_name, stmts_name = self._trace_indexed(db, lambda: view._summaries(keys, alias_filter=af, limit=100))
        ref_name = _reference_summaries(db, keys, alias_filter=af, limit=100)
        self.assertEqual(navigate.pack(got_name), navigate.pack(ref_name))
        self.assertEqual(len(stmts_name), 2)

        # 4. limit=1 caps matched_aliases per RVA to 1
        got_lim1 = view._summaries(keys[:4], alias_filter=af, limit=1)
        ref_lim1 = _reference_summaries(db, keys[:4], alias_filter=af, limit=1)
        self.assertEqual(navigate.pack(got_lim1), navigate.pack(ref_lim1))
        self.assertEqual(len(got_lim1[0]["matched_aliases"]), 1)

    def test_refresh_from_overlay_preserves_indexed_alias_search(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            with Git(repo) as git:
                git.run("init")
                git.run("config", "user.email", "test@example.com")
                git.run("config", "user.name", "Test")

                (repo / "src").mkdir()
                tu_path = repo / "src" / "Win.cpp"
                tu_path.write_text("// FUNCTION: BFME2 0x1000\n// FUNCTION: BFME2 0x1010\n", encoding="utf-8")
                git.run("add", ".")
                git.run("commit", "-m", "base")
                base = index.resolve(repo, "HEAD")
                base_tree = git.tree_oid(base)

                db_path = Path(tmp) / "nav.db"
                conn = sqlite3.connect(db_path)
                try:
                    conn.executescript("PRAGMA application_id=0x42464D45;" + index.SCHEMA)
                    with conn:
                        files = dict(git.tree(base, "src"))
                        anchors, inventory = index.index_sources(conn, git, files)
                        rows = {
                            0x1000: dict(role="owned", object="win", size=16,
                                         name="?winDraw@GameWindow@@QAEXXZ",
                                         accepted_names=["?winAlt@GameWindow@@QAEXXZ", "??DBox@@QAEHH@Z"]),
                            0x1010: dict(role="owned", object="win", size=16,
                                         name="?winHide@GameWindow@@QAEXXZ",
                                         accepted_names=["?winAlt2@GameWindow@@QAEXXZ", "??DBox@@QAEHM@Z"]),
                        }
                        labels = {"??DBox@@QAEHH@Z": "public: int __thiscall Box::operator*(int)"}
                        index.insert_rows(conn, rows, {"win": "src/Win.cpp"}, anchors, labels, {})
                        meta = dict(
                            schema=index.VERSION, revision=base, tree=base_tree,
                            map_sha256=hashlib.sha256(b"{}").hexdigest(),
                            rows=2, assigned=2, measured=0, checker=None,
                            hosted_verified=False, donor_hints=0, header_inventory=inventory,
                        )
                        conn.execute("INSERT INTO metadata VALUES (?)", (json.dumps(meta),))
                finally:
                    conn.close()

                # Edit TU line numbers (shifts both anchors by +2 lines) and commit
                tu_path.write_text("\n\n// FUNCTION: BFME2 0x1000\n// FUNCTION: BFME2 0x1010\n", encoding="utf-8")
                git.run("add", "src/Win.cpp")
                git.run("commit", "-m", "shift lines")
                head = index.resolve(repo, "HEAD")

            with closing(navigate.Navigator(db_path, head, refresh_from=base, repo=repo)) as nav:
                res, stmts = self._trace_indexed(nav.db, lambda: nav.find("name:GameWindow:*", 12))
                self.assertTrue(res["ambiguous"])
                self.assertEqual([m["line"] for m in res["matches"]], [3, 4])
                self.assertEqual(
                    [m["matched_aliases"] for m in res["matches"]],
                    [[{"name": "?winAlt@GameWindow@@QAEXXZ"}], [{"name": "?winAlt2@GameWindow@@QAEXXZ"}]],
                )
                op_res, _ = self._trace_indexed(nav.db, lambda: nav.find("name:Box::operator*", 12))
                self.assertEqual(len(op_res["matches"]), 2)
                self.assertEqual(op_res["matches"][0]["matched_aliases"][0]["label"],
                                 "public: int __thiscall Box::operator*(int)")


if __name__ == "__main__":
    unittest.main()
