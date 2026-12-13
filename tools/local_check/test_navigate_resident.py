"""Focused tests for resident navigator query optimizations, parity, and bounds."""
from contextlib import closing
import hashlib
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
import link_index
import navigate
import navigator_index as index


def _create_ref_tables(db):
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
    """)


def _create_link_tables(db):
    for table, schema in link_index._TABLES.items():
        db.execute(f"CREATE TABLE link_{table} {schema}")


def _build_fixture_db(db_path, revision, *, over_cap_count=1, extra_rows=0, include_links=True):
    """Build a small self-contained v5 DB with references, links, and configurable >101-alias RVAs."""
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript("PRAGMA application_id=0x42464D45;" + index.SCHEMA)
        _create_ref_tables(conn)
        if include_links:
            _create_link_tables(conn)

        tu = "src/Resident.cpp"
        row_count = max(4, over_cap_count + 2) + extra_rows
        src_bytes = b"".join(f"// FUNCTION: BFME2 0x{0x1000 + i * 0x10:X}\n".encode() for i in range(row_count))
        git = SimpleNamespace(read_blob=lambda oid, limit: (len(src_bytes), src_bytes))
        anchors, coverage = index.index_sources(conn, git, {tu: SimpleNamespace(oid=tu, regular=True)})

        rows = {}
        labels = {}
        for i in range(row_count):
            rva = 0x1000 + i * 0x10
            primary = f"?fn{i:04d}@ResClass@@QAEXXZ"
            aliases = []
            if i < over_cap_count:
                # 99 noise aliases before '?hit...', matching aliases at indices 99 and 100 (1-based 100 & 101),
                # and 2 matching aliases past the cap at indices 101 and 102 (MUST be excluded).
                for k in range(index.MAX_RESULTS - 1):
                    aliases.append(f"?A{k:03d}_Pad@Pad@@QAEXXZ")
                a100 = f"?hitA{i:02d}@ResClass@@QAEXXZ"
                a101 = f"?hitB{i:02d}@ResClass@@QAEXXZ"
                past1 = f"?hitPast1_{i:02d}@ResClass@@QAEXXZ"
                past2 = f"?hitPast2_{i:02d}@ResClass@@QAEXXZ"
                aliases.extend((a100, a101, past1, past2))
                labels[a100] = f"public: void __thiscall ResClass::hitA{i:02d}(void)"
                labels[a101] = f"public: void __thiscall ResClass::hitB{i:02d}(void)"
                labels[past1] = f"public: void __thiscall ResClass::hitPast1_{i:02d}(void)"
            elif i == over_cap_count:
                # Multi-identity deleting dtor + literal operator*
                aliases.extend(("??_GResClass@@UAEPAXI@Z", "??DResClass@@QAEHH@Z"))
                labels["??DResClass@@QAEHH@Z"] = "public: int __thiscall ResClass::operator*(int)"
            rows[rva] = dict(
                role="icf_fold" if i < over_cap_count else "owned",
                object="res",
                size=16,
                name=primary,
                accepted_names=aliases,
            )
            labels[primary] = f"public: void __thiscall ResClass::fn{i:04d}(void)"

        index.insert_rows(conn, rows, {"res": tu}, anchors, labels, {})

        ref_cov = {"revision": revision, "decoder": "test", "code_rows": row_count}
        conn.execute("INSERT INTO ref_meta VALUES (?)", (json.dumps(ref_cov),))
        conn.executemany(
            "INSERT INTO ref_code VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(0x1000 + i * 0x10, rows[0x1000 + i * 0x10]["name"], rows[0x1000 + i * 0x10]["role"],
              tu, "N:ledger", "high", len(rows[0x1000 + i * 0x10]["accepted_names"]),
              "decoded", 16, 16, 1, 0, 0) for i in range(row_count)],
        )
        conn.executemany(
            "INSERT INTO ref_call VALUES (?,?,?)",
            [(0x5000 + i * 4, 0x1000 + ((i + 1) % row_count) * 0x10, 0x1000) for i in range(min(row_count, 5))]
            + [(0x6000, 0x1000, 0x1010)],
        )
        vt_bindings = [
            {"symbol": "??_7Base@@6B@", "rva": "0x00009000", "slots": 1, "candidates": 1},
            {"symbol": "??_7Derived@@6B@", "rva": "0x00009000", "slots": 4, "candidates": 1, "uncertain_from": 2},
        ]
        conn.execute("INSERT INTO ref_vtable VALUES (?,?,?)", (0x9000, 0, json.dumps(vt_bindings)))
        conn.execute("INSERT INTO ref_vtable_key VALUES ('derived', ?)", (0x9000,))
        conn.executemany(
            "INSERT INTO ref_slot VALUES (?,?,?,?)",
            [
                (0x1000, 0x9000, 0, json.dumps([0x1000, None])),
                (0x1000, 0x9000, 1, json.dumps([0x1010])),
                (0x1010, 0x9000, 2, json.dumps([0x1010])),
            ],
        )

        meta = dict(
            schema=index.VERSION,
            revision=revision,
            tree="1" * 40,
            map_sha256=hashlib.sha256(b"{}").hexdigest(),
            rows=row_count,
            assigned=row_count,
            measured=0,
            checker=None,
            hosted_verified=False,
            donor_hints=0,
            header_inventory=coverage,
            references=ref_cov,
        )
        if include_links:
            conn.executemany(
                "INSERT INTO link_sources VALUES (?,?,?,?,?,?)",
                [(1, None, "0" * 64, "1" * 64, "2" * 64, "3" * 64),
                 (2, tu, "0" * 64, "1" * 64, "2" * 64, "3" * 64)],
            )
            sym0 = rows[0x1000]["name"]
            conn.execute(
                "INSERT INTO link_symbols VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (sym0, "code", 1, 0, 0, 0, 0, 1, 2, 1, 1, 1, 1),
            )
            conn.executemany("INSERT INTO link_callers VALUES (?,?,?,?,?,?)",
                             [(sym0, 1, 1, None, 0, 0), (sym0, 2, 1, None, 0, 0)])
            conn.execute("INSERT INTO link_providers VALUES (?,?,?,?,?)", (sym0, 2, "code", 0, 1))
            conn.execute("INSERT INTO link_references VALUES (?,?,?,?,?,?,?,?,?)",
                         (sym0, 2, 1, 0, 4, 20, "?Caller", "0x00001010", 1))
            conn.execute("INSERT INTO link_aliases VALUES (?,?,?)", (sym0, 1, "?AltSym"))
            meta["link"] = {"objects": 2}

        with conn:
            meta["prepared"] = navigate.render_owned(conn, meta)
            conn.execute("INSERT INTO metadata VALUES (?)", (json.dumps(meta),))
        return meta
    finally:
        conn.close()


class ResidentNavigatorTests(unittest.TestCase):
    revision = "c" * 40

    def _trace_indexed(self, db, fn):
        stmts = []
        db.set_trace_callback(stmts.append)
        try:
            res = fn()
        finally:
            db.set_trace_callback(None)
        self.assertTrue(stmts)
        for sql in stmts:
            plan = [r[3] for r in db.execute("EXPLAIN QUERY PLAN " + sql)]
            self.assertFalse(any(step.startswith("SCAN ") for step in plan), (sql, plan))
            self.assertNotIn(" LIKE ", sql.upper())
        return res, stmts

    def test_live_queries_never_import_reference_or_link_builders(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "nav.db"
            _build_fixture_db(db_path, self.revision, over_cap_count=1, include_links=True)
            probe = (
                "import sys; from pathlib import Path; "
                f"sys.path.insert(0, {str(HERE)!r}); "
                "import navigate; "
                f"nav = navigate.Navigator(Path({str(db_path)!r}), {self.revision!r}); "
                "nav.prepared = False; "
                "assert nav.find('0x1000', 1)['function']['references']['row_status'] == 'decoded'; "
                "assert nav.find('0x1000', 12)['function']['primary_symbol']['found'] is True; "
                "assert nav.find('name:ResClass::fn0000', 1)['function']['rva'] == '0x00001000'; "
                "assert nav.find('link:?fn0000@ResClass@@QAEXXZ', 1)['link']['truncated'] is True; "
                "assert nav.find('callers:0x1000', 12)['relation'] == 'callers'; "
                "assert nav.find('vtable:Derived', 12)['relation'] == 'vtable'; "
                "nav.close(); "
                "assert 'reference_index' not in sys.modules, 'reference_index was imported'; "
                "assert 'link_index' not in sys.modules, 'link_index was imported'; "
                "print('OK')"
            )
            proc = subprocess.run(
                [sys.executable, "-B", "-c", probe],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout.strip(), "OK")

    def test_mutating_a_result_never_changes_later_queries(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "nav.db"
            _build_fixture_db(db_path, self.revision, over_cap_count=1, include_links=True)
            with closing(navigate.Navigator(db_path, self.revision)) as nav:
                def slots():
                    return nav.find("0x1000", 12)["function"]["references"]["vtable_slots"]

                first = slots()
                first[0]["bindings"][0]["symbol"] = "MUTATED"
                self.assertEqual(slots()[0]["bindings"][0]["symbol"], "??_7Base@@6B@")

    def test_sql_guards_preserve_exact_101_cap_and_indexed_plans(self):
        for over_cap_count in (0, 2, 10):
            with self.subTest(over_cap_count=over_cap_count), tempfile.TemporaryDirectory() as tmp:
                db_path = Path(tmp) / f"cap_{over_cap_count}.db"
                _build_fixture_db(db_path, self.revision, over_cap_count=over_cap_count, include_links=False)
                with closing(navigate.Navigator(db_path, self.revision)) as nav:
                    for q in (
                        "name:ResClass::hit*",
                        "name:ResClass::*",
                        "symbol:?hit*",
                        "where:name:ResClass::hit* role:icf_fold",
                        "where:name:ResClass::hit* symbol:?hitA*",
                        "name:ResClass::`scalar deleting destructor'",
                        "name:ResClass::operator*",
                    ):
                        res, _ = self._trace_indexed(nav.db, lambda q=q: nav.find(q, 100))
                        # Compare against unguarded Search (no sql_guard) on the exact same DB.
                        plain_search = navigate.Search(nav.db, nav.meta, prepared=False)
                        raw_af = navigate._match_name("ResClass::hit*")
                        if q == "name:ResClass::hit*":
                            if over_cap_count == 0:
                                self.assertEqual(res["matches"], [])
                            else:
                                by_rva = {m["rva"]: m for m in res["matches"]}
                                for i in range(over_cap_count):
                                    rva_hex = f"0x{0x1000 + i * 0x10:08X}"
                                    got_names = [a["name"] for a in by_rva[rva_hex]["matched_aliases"]]
                                    self.assertEqual(got_names, [f"?hitA{i:02d}@ResClass@@QAEXXZ",
                                                                 f"?hitB{i:02d}@ResClass@@QAEXXZ"])
                            # Also check a raw Search matches Navigator byte-for-byte
                            self.assertEqual(navigate.pack(res), navigate.pack(plain_search.find(q, 100)))
                            # And custom unguarded alias_filter matches guarded path
                            keys = [0x1000 + i * 0x10 for i in range(max(1, over_cap_count))]
                            guarded = plain_search._summaries(keys, alias_filter=raw_af, limit=100)
                            unguarded = plain_search._summaries(
                                keys, alias_filter=lambda s, f: raw_af(s, f), limit=100)
                            self.assertEqual(navigate.pack(guarded), navigate.pack(unguarded))

    def test_vtable_slot_binding_mismatch_refused(self):
        for listed in ([], [0x1000, 0x1010]):
            with self.subTest(listed=listed), self.assertRaises(ValueError):
                navigate.vtable_slot_bindings(0, 0x1000, [{"slots": 2}], listed, False)

    def test_serve_roundtrip_and_renderer_identity_discipline(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "serve.db"
            _build_fixture_db(db_path, self.revision, over_cap_count=1, include_links=True)
            proc = subprocess.Popen(
                [sys.executable, "-B", str(HERE / "navigate.py"),
                 "--db", str(db_path), "--rev", self.revision, "serve"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            try:
                queries = [
                    ("0x1000", 12),
                    ("0x1010", 12),
                    ("name:ResClass::fn0001", 1),
                    ("name:ResClass::hit*", 100),
                    ("name:ResClass::operator*", 12),
                    ("link:?fn0000@ResClass@@QAEXXZ", 1),
                    ("callers:0x1000", 12),
                    ("vtable:Derived@0", 12),
                ]
                with closing(navigate.Navigator(db_path, self.revision)) as live:
                    live.prepared = False
                    for q, lim in queries:
                        req = {"revision": self.revision, "query": q, "limit": lim}
                        proc.stdin.write(navigate.pack(req) + b"\n")
                        proc.stdin.flush()
                        line = proc.stdout.readline()
                        self.assertTrue(line, f"EOF on {q}")
                        got = json.loads(line)
                        expected = json.loads(live.response(req))
                        self.assertEqual(got, expected, (q, lim))
            finally:
                proc.stdin.close()
                proc.stdout.close()
                proc.stderr.close()
                proc.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
