"""Offline regression tests for navigator query UX, routing, explicit va:, and CLI hints."""
from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import navigate
import navigator_index as index


def _create_ref_and_link_tables(db: sqlite3.Connection) -> None:
    db.executescript("""
        CREATE TABLE ref_meta(metrics TEXT);
        CREATE TABLE ref_code(rva INTEGER PRIMARY KEY, name TEXT, role TEXT, tu TEXT,
                              name_evidence TEXT, confidence TEXT, accepted_name_count INTEGER,
                              decode TEXT, decoded_bytes INTEGER, size INTEGER,
                              indirect_calls INTEGER, unsupported_calls INTEGER, unmapped_calls INTEGER);
        CREATE TABLE ref_call(site_rva INTEGER PRIMARY KEY, caller_rva INTEGER, callee_rva INTEGER);
        CREATE TABLE ref_vtable(vtable_rva INTEGER PRIMARY KEY, ambiguous INTEGER, bindings TEXT);
        CREATE TABLE ref_slot(target_rva INTEGER, vtable_rva INTEGER, slot INTEGER, listed TEXT,
                              PRIMARY KEY(target_rva, vtable_rva, slot)) WITHOUT ROWID;
        CREATE TABLE ref_vtable_key(word TEXT, vtable_rva INTEGER,
                                    PRIMARY KEY(word, vtable_rva)) WITHOUT ROWID;
        CREATE INDEX ref_incoming ON ref_call(callee_rva, site_rva, caller_rva);
        CREATE INDEX ref_outgoing ON ref_call(caller_rva, site_rva, callee_rva);
        CREATE INDEX ref_call_edge ON ref_call(caller_rva, callee_rva);
        CREATE INDEX ref_slot_by_vtable ON ref_slot(vtable_rva, slot, target_rva);

        CREATE TABLE link_sources(id INTEGER PRIMARY KEY, tu TEXT UNIQUE);
        CREATE TABLE link_symbols(
            symbol TEXT PRIMARY KEY, emitted INTEGER, missing INTEGER, duplicate INTEGER,
            library INTEGER, linker_known INTEGER, needed INTEGER,
            caller_count INTEGER, provider_count INTEGER, reference_count INTEGER,
            mapped_reference_count INTEGER, alias_count INTEGER
        ) WITHOUT ROWID;
        CREATE TABLE link_callers(symbol TEXT, source INTEGER, undefined INTEGER,
                                  weak_target TEXT, forced INTEGER, unresolved INTEGER);
        CREATE TABLE link_providers(symbol TEXT, source INTEGER, kind TEXT, comdat INTEGER, section TEXT);
        CREATE TABLE link_references(symbol TEXT, source INTEGER, section TEXT, section_offset INTEGER,
                                     kind TEXT, caller_symbol TEXT, caller_rva INTEGER, has_rva INTEGER, ordinal INTEGER);
        CREATE TABLE link_aliases(symbol TEXT, source INTEGER, target TEXT);
        CREATE INDEX link_callers_by_sym ON link_callers(symbol, source);
        CREATE INDEX link_providers_by_sym ON link_providers(symbol, source);
        CREATE INDEX link_refs_by_sym ON link_references(symbol, has_rva DESC, source, section, ordinal);
        CREATE INDEX link_aliases_by_sym ON link_aliases(symbol, source, target);
    """)


def _populate_ux_db(db: sqlite3.Connection, revision: str) -> dict:
    tu_a = "src/core/Measure.cpp"
    tu_b = "src/other/Extra.cpp"
    hdr = "include/core/Measure.h"

    db.executescript("PRAGMA application_id=0x42464D45;" + index.SCHEMA)
    _create_ref_and_link_tables(db)

    contents = {
        hdr: (
            b"namespace Demo {\n"
            b"class Box {\n"
            b"public:\n"
            b"    void Step(ParameterOnly* p);\n"
            b"    Box& operator = (const Box& rhs);\n"
            b"    bool operator == (const Box& rhs) const;\n"
            b"    int operator*(int x) const;\n"
            b"    int operator->*(int x) const;\n"
            b"    Box& operator+=(int x);\n"
            b"    int operator->() const;\n"
            b"    int operator()(int x) const;\n"
            b"    int operator[](int idx) const;\n"
            b"    static void* operator new[](unsigned int n);\n"
            b"    static void operator delete[](void* p);\n"
            b"};\n"
            b"}\n"
        ),
        tu_a: (
            b'#include "core/Measure.h"\n'
            b"// FUNCTION: BFME2 0x1000\n"
            b"// FUNCTION: BFME2 0x1040\n"
            b"// FUNCTION: BFME2 0x1080\n"
            b"// FUNCTION: BFME2 0x10C0\n"
            b"// FUNCTION: BFME2 0x1100\n"
            b"// FUNCTION: BFME2 0x1140\n"
            b"// FUNCTION: BFME2 0x1180\n"
            b"// FUNCTION: BFME2 0x11C0\n"
            b"// FUNCTION: BFME2 0x1200\n"
            b"// FUNCTION: BFME2 0x1240\n"
            b"// FUNCTION: BFME2 0x1280\n"
            b"void MentionNeedle() {}\n"
        ),
        tu_b: (
            b"// FUNCTION: BFME2 0x2000\n"
            b"// FUNCTION: BFME2 0x2040\n"
            b"// FUNCTION: BFME2 0x2080\n"
            b"// FUNCTION: BFME2 0x401000\n"
        ),
    }
    files = {p: SimpleNamespace(oid=p, regular=True) for p in contents}
    git = SimpleNamespace(read_blob=lambda oid, limit: (len(contents[oid]), contents[oid]))
    anchors, coverage = index.index_sources(db, git, files)

    def owned(name, owner, size=0x30, aliases=()):
        return dict(name=name, role="owned", size=size, object=owner, accepted_names=aliases)

    rows = {
        0x1000: owned("?Step@Box@Demo@@QAEXPAVParameterOnly@@@Z", "a"),
        0x1040: owned("??DBox@Demo@@QBEHH@Z", "a"),           # Demo::Box::operator*
        0x1080: owned("??JBox@Demo@@QBEHH@Z", "a"),           # Demo::Box::operator->*
        0x10C0: owned("??YBox@Demo@@QAEAAV01@H@Z", "a"),      # Demo::Box::operator+=
        0x1100: owned("??CBox@Demo@@QBEHXZ", "a"),            # Demo::Box::operator->
        0x1140: owned("??4Box@Demo@@QAEAAV01@ABV01@@Z", "a"), # Demo::Box::operator=
        0x1180: owned("??8Box@Demo@@QBE_NABV01@@Z", "a"),     # Demo::Box::operator==
        0x11C0: owned("??_UBox@Demo@@SAPAXI@Z", "a"),         # Demo::Box::operator new[]
        0x1200: owned("??RBox@Demo@@QBEHH@Z", "a"),           # Demo::Box::operator()
        0x1240: owned("??ABox@Demo@@QBEHH@Z", "a"),           # Demo::Box::operator[]
        0x1280: owned("??_VBox@Demo@@SAXPAX@Z", "a"),         # Demo::Box::operator delete[]
        0x2000: owned("_WinMain@16", "b"),
        0x2040: owned("@FastDecode@4", "b"),
        0x2080: owned("_deflate", "b"),
        # Deliberately sits at RVA 0x00401000 == VA(0x00001000) to prove RVA never auto-subtracts 0x400000.
        0x401000: owned("?HighRvaFn@Box@Demo@@QAEXXZ", "b"),
    }
    labels = {
        "?Step@Box@Demo@@QAEXPAVParameterOnly@@@Z":
            "public: void __thiscall Demo::Box::Step(class ParameterOnly *)",
        "??4Box@Demo@@QAEAAV01@ABV01@@Z":
            "public: class Demo::Box & __thiscall Demo::Box::operator=(class Demo::Box const &)",
        "??8Box@Demo@@QBE_NABV01@@Z":
            "public: bool __thiscall Demo::Box::operator==(class Demo::Box const &)const ",
        "?HighRvaFn@Box@Demo@@QAEXXZ":
            "public: void __thiscall Demo::Box::HighRvaFn(void)",
    }
    measured = {
        0x1000: ("MATCH", 100, True, True),
        0x1040: ("DIFF", 50, False, False),
    }
    index.insert_rows(db, rows, {"a": tu_a, "b": tu_b}, anchors, labels, measured)
    db.execute("INSERT INTO donors(rva, path, line, name, kind) VALUES (?,?,?,?,?)",
               (0x1140, "reference/Box.cpp", 12, "Demo::Box::operator=", "function"))
    donor_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    for word in ("demo::box::operator=", "box::operator=", "operator="):
        db.execute("INSERT INTO search_keys VALUES ('zh', ?, ?)", (word, donor_id))

    ref_meta = dict(
        call_coverage="partial",
        slot_coverage="partial",
        decoder="test",
        decoded_rows=len(rows),
        image_base=0x00400000,
    )
    db.execute("INSERT INTO ref_meta VALUES (?)", (json.dumps(ref_meta),))
    for rva, r in rows.items():
        db.execute(
            "INSERT INTO ref_code VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (rva, r["name"], r["role"], tu_a if r["object"] == "a" else tu_b,
             "N:test", "high", 0, "decoded", r["size"], r["size"], 0, 0, 0),
        )
    # 0x1000 calls 0x1180 (operator==), 0x1040 (operator*), and 0x2000 (_WinMain@16)
    db.executemany(
        "INSERT INTO ref_call VALUES (?,?,?)",
        [(0x1010, 0x1000, 0x1180), (0x1018, 0x1000, 0x1040), (0x1020, 0x1000, 0x2000)],
    )
    vt_bindings = [{"symbol": "??_7Box@Demo@@6B@", "rva": "0x00009000", "slots": 1, "candidates": 1}]
    db.execute("INSERT INTO ref_vtable VALUES (?,?,?)", (0x9000, 0, json.dumps(vt_bindings)))
    db.execute("INSERT INTO ref_vtable_key VALUES ('box', ?)", (0x9000,))
    db.execute("INSERT INTO ref_slot VALUES (?,?,?,?)", (0x1000, 0x9000, 0, json.dumps([0x1000])))

    db.execute("INSERT INTO link_sources VALUES (1, ?)", (tu_a,))
    db.execute("INSERT INTO link_sources VALUES (2, ?)", (tu_b,))
    for sym, src_id in (("?Step@Box@Demo@@QAEXPAVParameterOnly@@@Z", 1), ("_deflate", 2)):
        db.execute("INSERT INTO link_symbols VALUES (?,1,0,0,0,0,1,0,1,0,0,0)", (sym,))
        db.execute("INSERT INTO link_providers VALUES (?,?,'code',0,'.text')", (sym, src_id))

    meta = dict(
        schema=index.VERSION,
        revision=revision,
        checker="c" * 64,
        measured=len(measured),
        hosted_verified=False,
        header_inventory=coverage,
        references=ref_meta,
        link={"sources": 2, "symbols": 2},
    )
    meta["prepared"] = navigate.render_owned(db, meta)
    db.execute("INSERT INTO metadata VALUES (?)", (json.dumps(meta),))
    return meta


class NavigatorUxTests(unittest.TestCase):
    revision = "7" * 40
    tu_a = "src/core/Measure.cpp"
    tu_b = "src/other/Extra.cpp"
    hdr = "include/core/Measure.h"

    def setUp(self) -> None:
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.meta = _populate_ux_db(self.db, self.revision)
        self.view = navigate.Search(self.db, self.meta, prepared=False)

    def _assert_indexed(self, query: str, limit: int = 12) -> dict:
        sqls: list[str] = []
        self.db.set_trace_callback(sqls.append)
        try:
            res = self.view.find(query, limit)
        finally:
            self.db.set_trace_callback(None)
        for sql in sqls:
            if sql.strip().upper().startswith("SELECT"):
                plan = [r[3] for r in self.db.execute("EXPLAIN QUERY PLAN " + sql)]
                self.assertFalse(any(step.startswith("SCAN ") for step in plan), (query, sql, plan))
                self.assertNotIn(" LIKE ", sql.upper())
        return res

    def test_literal_operator_star_and_arrow_star_across_bare_token_and_where(self) -> None:
        cases = (
            ("Demo::Box::operator*", "0x00001040"),
            ("operator*", "0x00001040"),
            ("token:Demo::Box::operator*", "0x00001040"),
            ("token:operator*", "0x00001040"),
            ("where:token:Demo::Box::operator* role:owned", "0x00001040"),
            ("where:callees:0x1000 token:operator*", "0x00001040"),
            ("Demo::Box::operator->*", "0x00001080"),
            ("operator->*", "0x00001080"),
            ("token:Demo::Box::operator->*", "0x00001080"),
            ("where:token:Demo::Box::operator->* role:owned", "0x00001080"),
            ("where:tu:Measure.cpp token:Demo::Box::operator->*", "0x00001080"),
            ("context:Demo::Box::operator*", "0x00001040"),
            ("callers:Demo::Box::operator*", "0x00001000"),
        )
        for q, expected_rva in cases:
            with self.subTest(query=q):
                res = self._assert_indexed(q)
                self.assertIn("function", res, (q, res))
                self.assertEqual(res["function"]["rva"], expected_rva)
        # Prefix wildcards on non-operator* stems still expand normally.
        pref = self._assert_indexed("token:Demo::Box::oper*")
        self.assertTrue(pref["ambiguous"])
        self.assertGreaterEqual(len(pref["matches"]), 5)

    def test_bare_stdcall_and_fastcall_symbols_resolve_and_non_aligned_do_not(self) -> None:
        self.assertEqual(self._assert_indexed("_WinMain@16")["function"]["rva"], "0x00002000")
        self.assertEqual(self._assert_indexed("@FastDecode@4")["function"]["rva"], "0x00002040")
        self.assertEqual(self._assert_indexed("context:_WinMain@16")["function"]["rva"], "0x00002000")
        self.assertEqual(self._assert_indexed("callers:_WinMain@16")["function"]["rva"], "0x00001000")
        self.assertEqual(self._assert_indexed("name:WinMain")["function"]["rva"], "0x00002000")
        self.assertEqual(self._assert_indexed("name:_WinMain@16")["function"]["rva"], "0x00002000")
        self.assertFalse(navigate._decorated("_NotAligned@5"))
        self.assertFalse(navigate._decorated("_deflate"))

    def test_whitespace_after_mode_colon_trimmed_consistently(self) -> None:
        self.assertEqual(self._assert_indexed("name: Demo::Box::Step")["function"]["rva"], "0x00001000")
        self.assertEqual(self._assert_indexed("name: ::Demo::Box::Step")["function"]["rva"], "0x00001000")
        self.assertEqual(self._assert_indexed("symbol: ?Step@Box@Demo@@QAEXPAVParameterOnly@@@Z")["function"]["rva"], "0x00001000")
        self.assertEqual(self._assert_indexed("token: ParameterOnly")["function"]["rva"], "0x00001000")
        self.assertEqual(self._assert_indexed("context: 0x00001008")["function"]["rva"], "0x00001000")
        self.assertEqual(self._assert_indexed("va: 0x00401008")["function"]["rva"], "0x00001000")
        self.assertEqual(self._assert_indexed("tu: Measure.cpp")["path"], self.tu_a)
        self.assertEqual(self._assert_indexed("file: core/Measure.h")["path"], self.hdr)
        self.assertEqual(self._assert_indexed("includers: core/Measure.h")["path"], self.hdr)
        self.assertEqual(self._assert_indexed("work: Measure.cpp")["path"], self.tu_a)
        self.assertEqual(self._assert_indexed("decl: Demo::Box::Step")["declarations"][0]["path"], self.hdr)
        self.assertEqual(self._assert_indexed("zh: Demo::Box::operator=")["donor_hints"][0]["worklist_rva"], "0x00001140")
        self.assertEqual(self._assert_indexed("callers: 0x1180")["function"]["rva"], "0x00001000")
        self.assertEqual(self._assert_indexed("callees: 0x1000")["matches"][0]["rva"], "0x00001180")
        self.assertEqual(self._assert_indexed("vtable: Box@0")["function"]["rva"], "0x00001000")
        self.assertTrue(self._assert_indexed("link: _deflate")["link"]["found"])
        self.assertEqual(self._assert_indexed("mentions: MentionNeedle")["text_candidates"][0]["path"], self.tu_a)
        self.assertEqual(self._assert_indexed("status: MATCH")["function"]["rva"], "0x00001000")
        self.assertEqual(self._assert_indexed("pending: Measure.cpp")["function"]["rva"], "0x00001040")
        self.assertEqual(self._assert_indexed("where: name:Demo::Box::Step role:owned")["function"]["rva"], "0x00001000")

    def test_spaced_operator_queries_normalized_and_unsupported_syntax_still_fails_closed(self) -> None:
        cases = (
            ("name:Demo::Box::operator =", "0x00001140"),
            ("name:Demo::Box::operator ==", "0x00001180"),
            ("name:Demo::Box::operator ()", "0x00001200"),
            ("name:Demo::Box::operator []", "0x00001240"),
            ("name:Demo::Box::operator *", "0x00001040"),
            ("name:Demo::Box::operator ->*", "0x00001080"),
            ("name:Demo::Box::operator new []", "0x000011C0"),
            ("name:Demo::Box::operator delete [ ]", "0x00001280"),
            ("Demo::Box::operator =", "0x00001140"),
            ("Demo::Box::operator *", "0x00001040"),
            ("token:Demo::Box::operator new []", "0x000011C0"),
            ("context:Demo::Box::operator =", "0x00001140"),
            ("context:Demo::Box::operator *", "0x00001040"),
            ("callers:Demo::Box::operator ==", "0x00001000"),
            ("callers:Demo::Box::operator *", "0x00001000"),
            ("where:name:Demo::Box::operator = role:owned", "0x00001140"),
            ("where: name: Demo::Box::operator = role: owned", "0x00001140"),
            ("token: Demo::Box::operator * tu: Measure.cpp", "0x00001040"),
            ("where:name:Demo::Box::operator new [] role:owned", "0x000011C0"),
            ("name:Demo::Box::operator = tu:Measure.cpp", "0x00001140"),
            ("name:Demo::Box::operator new [] tu:Measure.cpp", "0x000011C0"),
        )
        for q, expected_rva in cases:
            with self.subTest(query=q):
                res = self._assert_indexed(q)
                self.assertIn("function", res, (q, res))
                self.assertEqual(res["function"]["rva"], expected_rva)
        self.assertEqual(self._assert_indexed("decl:Demo::Box::operator =")["declarations"][0]["name"], "Demo::Box::operator=")
        self.assertEqual(self._assert_indexed("decl:Demo::Box::operator new []")["declarations"][0]["name"], "Demo::Box::operator new[]")
        self.assertEqual(self._assert_indexed("zh:Demo::Box::operator =")["donor_hints"][0]["worklist_rva"], "0x00001140")
        # Unsupported syntax still fails closed with empty matches.
        for bad in ("name:Demo::Box::operator = const", "name:Demo::Box::operator ()(int)", "name:Demo::Box::operator int"):
            with self.subTest(bad=bad):
                res = self._assert_indexed(bad)
                self.assertEqual(res["matches"], [])
                self.assertFalse(res["ambiguous"])

    def test_standalone_token_mode_matches_bare_and_where_token(self) -> None:
        bare = self._assert_indexed("ParameterOnly")
        explicit = self._assert_indexed("token:ParameterOnly")
        self.assertEqual(explicit, bare)
        self.assertEqual(explicit["function"]["rva"], "0x00001000")
        self.assertEqual(self._assert_indexed("token:Param*")["function"]["rva"], "0x00001000")
        with self.assertRaisesRegex(ValueError, "empty search term"):
            self.view.find("token:")

    def test_explicit_va_mode_and_rva_collision_safety(self) -> None:
        # Bare RVA and context: NEVER auto-subtract 0x400000: RVA 0x00401000 stays HighRvaFn.
        self.assertEqual(self._assert_indexed("0x00401000")["function"]["rva"], "0x00401000")
        self.assertEqual(self._assert_indexed("context:0x00401000")["function"]["rva"], "0x00401000")
        self.assertEqual(self._assert_indexed("context:0x00401008")["function"]["rva"], "0x00401000")
        self.assertEqual(self._assert_indexed("callers:0x00401000")["anchor"]["rva"], "0x00401000")

        # Explicit va: subtracts 0x400000 and delegates to context: with explicit provenance.
        va_res = self._assert_indexed("va:0x00401008")
        self.assertEqual(va_res["function"]["rva"], "0x00001000")
        self.assertEqual(va_res["offset"], 8)
        self.assertEqual(va_res["requested_rva"], "0x00001008")
        self.assertEqual(va_res["requested_va"], "0x00401008")
        self.assertEqual(va_res["image_base"], "0x00400000")
        self.assertEqual(va_res["declaration_name"], "Demo::Box::Step")
        self.assertEqual(self._assert_indexed("va:00401000")["function"]["rva"], "0x00001000")

        # Below image base, unexpected image base, or non-numeric fails closed with actionable errors.
        with self.assertRaisesRegex(ValueError, "below retail image base 0x00400000.*context:0x00001008"):
            self.view.find("va:0x00001008")
        for bad in ("va:", "va:Demo::Box::Step", "va:0x1000*"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "retail virtual address"):
                self.view.find(bad)
        bad_base_meta = {**self.meta, "references": {**self.meta["references"], "image_base": 0x10000000}}
        with self.assertRaisesRegex(ValueError, "retail image base 0x00400000"):
            navigate.Search(self.db, bad_base_meta, prepared=False).find("va:0x00401000")

        # Bare interior RVA keeps 'not a row start' while pointing to context: and va:/0x400000.
        with self.assertRaises(ValueError) as ctx:
            self.view.find("0x1008")
        self.assertIn("not a row start", str(ctx.exception))
        self.assertIn("context:0x00001008", str(ctx.exception))
        self.assertIn("va:0x...", str(ctx.exception))
        self.assertIn("0x400000", str(ctx.exception))

    def test_cli_hints_cover_offsyntax_link_and_virtual_callers_without_false_positives(self) -> None:
        hint_cases = (
            ("caller:0x1000", "callers:"),
            ("NAME:Demo::Box::Step", "lowercase"),
            ("VA:0x00401000", "lowercase"),
            ("rva:0x1000", "context:"),
            ("sym:?Step@Box@Demo@@QAEXPAVParameterOnly@@@Z", "symbol:"),
            ("callers 0x1000", "callers:0x1000"),
            ("va 0x00401000", "va:0x00401000"),
            ("Measure.cpp:10", "tu:Measure.cpp"),
            ("Measure.h:10", "file:Measure.h"),
            ("Measure.cpp", "tu:Measure.cpp"),
            ("core/Measure.h", "file:core/Measure.h"),
            ("context:Measure.cpp", "tu:Measure.cpp"),
            ("tu:Measure.h", "file:Measure.h"),
            ("work:Measure.h", "file:Measure.h"),
            ("name:Demo::Box::Step(int)", "omit"),
            ("name:Box<int>::Step", "template"),
            ("name:Demo::Box::Step const", "cv-qualifiers"),
            ("name:Demo::Box::operator int", "conversion operators"),
            ("public: void __thiscall Demo::Box::Step(class ParameterOnly *)", "demangled signature"),
            ("name:Demo::Box::Step file:Measure.cpp", "tu:"),
            ("callers:0x1000 file:Measure.cpp", "tu:"),
            ("link:deflate", "link:_deflate"),
            ("link:Demo::Box::Step", "name:Demo::Box::Step"),
            ("link:?Step@*", "wildcards"),
            ("link:0x1000", "primary_symbol"),
            ("link:symbol:_deflate", "link:_deflate"),
            ("link:_ExitProcess@4", "link:__imp__ExitProcess@4"),
            ("Box::`scalar deleting dtor'", "name:Box::`scalar deleting dtor'"),
        )
        for q, expected_substr in hint_cases:
            with self.subTest(query=q):
                res = self._assert_indexed(q)
                if q.startswith("link:"):
                    self.assertFalse(res["link"]["found"])
                else:
                    self.assertFalse(res.get("ambiguous"))
                    self.assertEqual(res.get("matches", res.get("paths", [])), [])
                hint = navigate.cli_hint(q, res, db=self.db)
                self.assertIsNotNone(hint, f"Expected CLI hint for {q!r}")
                self.assertIn(expected_substr, hint)

        # Virtual-only 0-direct-callers hint keeps callers: JSON unchanged and stays indexed.
        res_vt = self._assert_indexed("callers:0x1000")
        self.assertEqual(res_vt["matches"], [])
        sqls: list[str] = []
        self.db.set_trace_callback(sqls.append)
        try:
            hint_vt = navigate.cli_hint("callers:0x1000", res_vt, db=self.db)
        finally:
            self.db.set_trace_callback(None)
        self.assertIsNotNone(hint_vt)
        self.assertIn("vtable slot", hint_vt)
        for sql in sqls:
            plan = [r[3] for r in self.db.execute("EXPLAIN QUERY PLAN " + sql)]
            self.assertFalse(any(step.startswith("SCAN ") for step in plan), (sql, plan))

        # No spurious hints on valid hits or genuinely missing valid queries.
        silent_cases = (
            "Demo::Box::Step",
            "name:DoesNotExist",
            "symbol:?DoesNotExist@@YAXXZ",
            "token:NoSuchToken",
            "tu:NoSuchUnit.cpp",
            "zh:NoSuchDonor",
            "vtable:NoSuchClass",
            "link:_deflate",
            "link:?MissingCpp@@YAXXZ",
            "callers:0x1140",  # 0 direct callers, 0 vtable slots
            "callers:0x1180",  # has direct caller
        )
        for q in silent_cases:
            with self.subTest(silent=q):
                res = self._assert_indexed(q)
                self.assertIsNone(navigate.cli_hint(q, res, db=self.db))

    def test_cli_find_stderr_hints_serve_silence_and_help_modes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "ux.db"
            conn = sqlite3.connect(db_path)
            try:
                with conn:
                    _populate_ux_db(conn, self.revision)
            finally:
                conn.close()

            nav_script = str(HERE / "navigate.py")
            # find: stdout JSON stays pure; stderr receives hint only for hinted empty queries.
            proc = subprocess.run(
                [sys.executable, "-B", nav_script, "--db", str(db_path), "--rev", self.revision,
                 "find", "name:Demo::Box::Step", "link:deflate", "callers:0x1000"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            lines = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
            self.assertEqual(len(lines), 3)
            self.assertEqual(lines[0]["function"]["rva"], "0x00001000")
            self.assertFalse(lines[1]["link"]["found"])
            self.assertEqual(lines[2]["matches"], [])
            stderr_lines = [ln for ln in proc.stderr.splitlines() if ln.strip()]
            self.assertEqual(len(stderr_lines), 2, stderr_lines)
            self.assertIn("link:_deflate", stderr_lines[0])
            self.assertIn("vtable slot", stderr_lines[1])

            # serve: JSONL output unchanged and stderr stays completely silent.
            reqs = "\n".join(
                json.dumps({"revision": self.revision, "query": q})
                for q in ("link:deflate", "callers:0x1000", "va:0x00401008")
            ) + "\n"
            serve = subprocess.run(
                [sys.executable, "-B", nav_script, "--db", str(db_path), "--rev", self.revision, "serve"],
                input=reqs, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False,
            )
            self.assertEqual(serve.returncode, 0, serve.stderr)
            self.assertEqual(serve.stderr, "")
            serve_lines = [json.loads(line) for line in serve.stdout.splitlines() if line.strip()]
            self.assertEqual(len(serve_lines), 3)
            self.assertFalse(serve_lines[0]["link"]["found"])
            self.assertEqual(serve_lines[1]["matches"], [])
            self.assertEqual(serve_lines[2]["function"]["rva"], "0x00001000")
            self.assertEqual(serve_lines[2]["requested_va"], "0x00401008")

            # --help and find --help list all modes and omit dead docstring examples.
            for help_args in (["--help"], ["find", "--help"]):
                hp = subprocess.run(
                    [sys.executable, "-B", nav_script, *help_args],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False,
                )
                self.assertEqual(hp.returncode, 0, hp.stderr)
                for mode in ("context:", "va:", "symbol:", "name:", "token:", "file:", "tu:",
                             "includers:", "work:", "decl:", "zh:", "mentions:", "callers:",
                             "callees:", "vtable:", "where:", "link:", "status:", "pending:"):
                    self.assertIn(mode, hp.stdout, (help_args, mode))
                self.assertNotIn("GameTextTable@0", hp.stdout)
                self.assertNotIn("0x003A0700", hp.stdout)


if __name__ == "__main__":
    unittest.main()
