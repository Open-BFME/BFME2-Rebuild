"""Focused tests for render_owned preparation, bulk preloading, and exact live parity."""
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import sys
import unittest
from unittest.mock import patch
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import link_index
import navigate
import navigator_index as index
import reference_index


def _minimal_pe():
    data = bytearray(0x200)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 0x40)
    struct.pack_into("<4sHH12xH", data, 0x40, b"PE\0\0", 0x14C, 0, 224)
    struct.pack_into("<H26xI", data, 0x40 + 24, 0x10B, 0x400000)
    return bytes(data)


def _create_ref_tables(db):
    """Create reference tables and indexes via reference_index.build() real DDL."""
    pe = _minimal_pe()
    pin = hashlib.sha256(pe).hexdigest()
    snap = "0" * 64
    with (patch.object(reference_index, "RETAIL_SHA256", pin),
          patch.object(reference_index, "_retail_blob", return_value=("t", "o", pe)),
          patch.object(reference_index, "_decoders", return_value=iter(()))):
        reference_index.build(
            db, Path("."), "a" * 40,
            ledger={"snapshot": snap, "rows": [], "objects": []},
            symbols={"retail_sha256": pin, "map_snapshot": snap, "vtables": {}},
        )
    db.execute("DELETE FROM ref_meta")


def _create_link_tables(db):
    """Create link tables via link_index._TABLES real DDL."""
    for table, schema in link_index._TABLES.items():
        db.execute(f"CREATE TABLE link_{table} {schema}")


def _assert_prepared_matches_live(test, db, meta, expected_rvas):
    with db:
        db.execute("DELETE FROM prepared")
        db.row_factory = sqlite3.Row
        summary = navigate.render_owned(db, meta)
        test.assertIs(db.row_factory, sqlite3.Row)

    stored = db.execute("SELECT rva, payload FROM prepared ORDER BY rowid").fetchall()
    test.assertEqual([row[0] for row in stored], sorted(expected_rvas))
    test.assertEqual(summary["rows"], len(expected_rvas))
    test.assertEqual(summary["limit"], navigate.DEFAULT_LIMIT)
    test.assertEqual(summary["renderer"], navigate.renderer_identity())

    search_prep = navigate.Search(db, meta, prepared=True)
    search_live = navigate.Search(db, meta, prepared=False)
    for rva, payload in stored:
        raw = zlib.decompress(payload)
        live_item = search_live._read_detail(rva, navigate.DEFAULT_LIMIT)
        live_raw = json.dumps(live_item, separators=(",", ":"), allow_nan=False).encode()
        test.assertEqual(raw, live_raw, f"byte mismatch for 0x{rva:08X}")
        test.assertEqual(json.loads(raw), live_item)

        req = {"revision": meta["revision"], "query": f"0x{rva:08X}"}
        test.assertEqual(json.loads(search_prep.response(req)),
                         json.loads(search_live.response(req)))


class PrepareEquivalenceTests(unittest.TestCase):
    revision = "a" * 40

    def _base_db(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript(index.SCHEMA)
        return db

    def test_empty_owned_returns_zero_and_preserves_row_factory(self):
        db = self._base_db()
        db.execute("INSERT INTO functions(rva,role,name,size) VALUES (16,'comdat','?Comdat',8)")
        db.row_factory = sqlite3.Row
        meta = {"revision": self.revision, "checker": None}
        res = navigate.render_owned(db, meta)
        self.assertIs(db.row_factory, sqlite3.Row)
        self.assertEqual(res, {"rows": 0, "limit": navigate.DEFAULT_LIMIT,
                               "renderer": navigate.renderer_identity()})
        self.assertEqual(db.execute("SELECT count(*) FROM prepared").fetchone()[0], 0)

    def test_full_equivalence_with_references_links_aliases_donors_and_edge_cases(self):
        db = self._base_db()
        _create_ref_tables(db)
        _create_link_tables(db)

        limit = navigate.DEFAULT_LIMIT
        db.executemany(
            "INSERT INTO functions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                (0x1000, "owned", "?Alpha@Demo@@QAEXXZ", 64, "ObjA", "src/A.cpp", 10,
                 "A", "high", "N:ledger", "MATCH", 100.0, 1, 1),
                (0x1100, "owned", "?Beta@Demo@@QAEXXZ", 32, "ObjB", None, None,
                 "B", "low", "?:placeholder", "PARTIAL", 50.0, 0, 0),
                (0x1200, "owned", "", 16, "ObjA", "src/A.cpp", 25,
                 "C", "low", None, None, None, None, None),
                (0x1300, "owned", "?MissingLink@Demo@@QAEXXZ", 20, "ObjC", "src/C.cpp", 5,
                 "B", "medium", "N:ledger", "FAIL", 0.0, 0, 0),
                (0x1400, "owned", "?Alpha@Demo@@QAEXXZ", 24, "ObjD", "src/D.cpp", 8,
                 "B", "medium", "N:ledger", None, None, None, None),
                (0x1500, "comdat", "?Peer@Demo@@QAEXXZ", 12, "ObjP", "src/P.cpp", 3,
                 None, None, None, None, None, None, None),
            ],
        )

        name_rows = [
            ("?Alpha@Demo@@QAEXXZ", 0x1000, "void __thiscall Demo::Alpha(void)"),
            ("?Beta@Demo@@QAEXXZ", 0x1100, ""),
            ("?Peer@Demo@@QAEXXZ", 0x1500, "void __thiscall Demo::Peer(void)"),
        ]
        for i in range(limit + 2):
            name_rows.append((f"?Alias_{i:02d}@Demo@@QAEXXZ", 0x1000, f"label_{i}" if i % 2 == 0 else ""))
        for i in range(limit):
            name_rows.append((f"?Exact_{i:02d}@Demo@@QAEXXZ", 0x1100, ""))
        db.executemany("INSERT INTO names VALUES (?,?,?)", name_rows)

        donor_rows = (
            [(0x1000, f"reference/F{i:02d}.cpp", i + 1, f"Old::Fn{i}", "def") for i in range(limit + 1)]
            + [(0x1100, f"reference/B{i:02d}.h", i + 1, f"Old::B{i}", "decl") for i in range(limit)]
            + [(0x1500, "reference/P.cpp", 1, "Old::Peer", "def")]
        )
        db.executemany("INSERT INTO donors VALUES (?,?,?,?,?)", donor_rows)

        ref_cov = {"revision": self.revision, "decoder": "test", "code_rows": 5}
        db.execute("INSERT INTO ref_meta VALUES (?)", (json.dumps(ref_cov),))
        db.executemany(
            "INSERT INTO ref_code VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                (0x1000, "?Alpha@Demo@@QAEXXZ", "owned", "src/A.cpp", "N:ledger", "high",
                 limit + 2, "decoded", 64, 64, 2, 0, 1),
                (0x1100, "?Beta@Demo@@QAEXXZ", "owned", None, "?:placeholder", "low",
                 limit, "partial", 12, 32, 0, 1, 0),
                (0x1300, "?MissingLink@Demo@@QAEXXZ", "owned", "src/C.cpp", None, None,
                 0, "unavailable", None, None, None, None, None),
                (0x1400, "?Alpha@Demo@@QAEXXZ", "owned", "src/D.cpp", "N:ledger", "medium",
                 0, "decoded", 24, 24, 0, 0, 0),
                (0x1500, "?Peer@Demo@@QAEXXZ", "comdat", "src/P.cpp", None, None,
                 0, "decoded", 12, 12, 0, 0, 0),
            ],
        )
        call_rows = [
            (0x2000, 0x1000, 0x1000),  # recursive
            (0x2004, 0x9999, 0x1000),  # dangling caller
            (0x2008, 0x1000, 0x9999),  # dangling callee
        ]
        for i in range(limit + 2):
            call_rows.append((0x2100 + i * 4, 0x1500, 0x1000))
            call_rows.append((0x2200 + i * 4, 0x1000, 0x1100))
        for i in range(limit):
            call_rows.append((0x2300 + i * 4, 0x1500, 0x1400))
        db.executemany("INSERT INTO ref_call VALUES (?,?,?)", call_rows)

        vt0 = [
            {"symbol": "??_7Base@Demo@@6B@", "rva": "0x00008000", "slots": 1, "candidates": 1},
            {"symbol": "??_7Derived@Demo@@6B@", "rva": "0x00008000", "slots": 4, "candidates": 1,
             "uncertain_from": 2},
        ]
        db.execute("INSERT INTO ref_vtable VALUES (?,?,?)", (0x8000, 0, json.dumps(vt0)))
        for k in range(limit + 1):
            vrva = 0x9000 + k * 0x20
            db.execute("INSERT INTO ref_vtable VALUES (?,?,?)",
                       (vrva, int(k == 0), json.dumps([
                           {"symbol": f"??_7T{k}@@6B@", "rva": f"0x{vrva:08X}", "slots": 2, "candidates": 1}
                       ])))
        slot_rows = [
            (0x1100, 0x8000, 0, json.dumps([0x1100, None])),
            (0x1100, 0x8000, 1, json.dumps([0x1400])),
            (0x1400, 0x8000, 2, json.dumps([0x1400])),
            (0x1100, 0xDEAD0, 0, json.dumps([0x1100])),  # dangling vtable
        ] + [(0x1000, 0x9000 + k * 0x20, 0, json.dumps([0x1000])) for k in range(limit + 1)]
        db.executemany("INSERT INTO ref_slot VALUES (?,?,?,?)", slot_rows)

        source_rows = [(i + 1, f"src/U{i:02d}.cpp", "0" * 64, "1" * 64, "2" * 64, "3" * 64)
                       for i in range(limit + 2)]
        db.executemany("INSERT INTO link_sources VALUES (?,?,?,?,?,?)", source_rows)
        db.executemany(
            "INSERT INTO link_symbols VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                ("?Alpha@Demo@@QAEXXZ", "code", 1, 0, 0, 0, 0, 1, limit + 1, 2, limit + 2, 3, 2),
                ("?Beta@Demo@@QAEXXZ", "code", 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0),
                ("?Unused@Demo@@QAEXXZ", "code", 1, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0),
            ],
        )
        db.executemany(
            "INSERT INTO link_callers VALUES (?,?,?,?,?,?)",
            [("?Alpha@Demo@@QAEXXZ", i + 1, 1, None, 0, 0) for i in range(limit + 1)]
            + [("?Alpha@Demo@@QAEXXZ", 9999, 1, None, 0, 0)],
        )
        db.executemany(
            "INSERT INTO link_providers VALUES (?,?,?,?,?)",
            [("?Alpha@Demo@@QAEXXZ", 1, "code", 0, 1), ("?Alpha@Demo@@QAEXXZ", 2, "code", 1, 2)],
        )
        db.executemany(
            "INSERT INTO link_references VALUES (?,?,?,?,?,?,?,?,?)",
            [("?Alpha@Demo@@QAEXXZ", (i % (limit + 2)) + 1, 1, i, i * 4, 20,
              f"?Caller{i}", f"0x{0x3000 + i:08X}" if i < 3 else None, int(i < 3))
             for i in range(limit + 2)],
        )
        db.executemany(
            "INSERT INTO link_aliases VALUES (?,?,?)",
            [("?Alpha@Demo@@QAEXXZ", 1, "?AltB"), ("?Alpha@Demo@@QAEXXZ", 1, "?AltA")],
        )

        expected_rvas = [0x1000, 0x1100, 0x1200, 0x1300, 0x1400]
        base_meta = {"revision": self.revision, "checker": None}
        link_meta = {"objects": len(source_rows)}
        for label, meta in (
            ("plain", dict(base_meta)),
            ("refs_only", dict(base_meta, references=ref_cov)),
            ("refs_none_fallback", dict(base_meta, references=None)),
            ("link_only", dict(base_meta, link=link_meta)),
            ("refs_and_link", dict(base_meta, references=ref_cov, link=link_meta)),
        ):
            with self.subTest(mode=label):
                _assert_prepared_matches_live(self, db, meta, expected_rvas)

    def test_null_link_source_tu_preserved_and_dangling_source_excluded(self):
        db = self._base_db()
        _create_link_tables(db)
        db.execute("INSERT INTO functions(rva,role,name,size,tu) VALUES (?,?,?,?,?)",
                   (0x1000, "owned", "?Sym@Demo@@QAEXXZ", 16, "src/A.cpp"))
        db.executemany(
            "INSERT INTO link_sources VALUES (?,?,?,?,?,?)",
            [
                (1, None, "0" * 64, "1" * 64, "2" * 64, "3" * 64),
                (2, "src/B.cpp", "0" * 64, "1" * 64, "2" * 64, "3" * 64),
            ],
        )
        db.execute("INSERT INTO link_symbols VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   ("?Sym@Demo@@QAEXXZ", "code", 1, 0, 0, 0, 0, 1, 2, 1, 1, 0, 1))
        db.executemany("INSERT INTO link_callers VALUES (?,?,?,?,?,?)", [
            ("?Sym@Demo@@QAEXXZ", 1, 1, None, 0, 0),
            ("?Sym@Demo@@QAEXXZ", 2, 1, None, 0, 0),
            ("?Sym@Demo@@QAEXXZ", 999, 1, None, 0, 0),
        ])
        db.execute("INSERT INTO link_providers VALUES (?,?,?,?,?)", ("?Sym@Demo@@QAEXXZ", 1, "code", 0, 1))
        db.execute("INSERT INTO link_references VALUES (?,?,?,?,?,?,?,?,?)",
                   ("?Sym@Demo@@QAEXXZ", 1, 1, 0, 4, 20, None, None, 0))
        db.execute("INSERT INTO link_aliases VALUES (?,?,?)", ("?Sym@Demo@@QAEXXZ", 1, "?Alt"))

        meta = {"revision": self.revision, "checker": None, "link": {"objects": 2}}
        _assert_prepared_matches_live(self, db, meta, [0x1000])
        live = link_index.lookup(db, "?Sym@Demo@@QAEXXZ", limit=navigate.DEFAULT_LIMIT)
        self.assertEqual([c["tu"] for c in live["callers"]], [None, "src/B.cpp"])
        self.assertEqual(live["providers"][0]["tu"], None)
        self.assertEqual(live["references"][0]["tu"], None)
        self.assertEqual(live["aliases"][0]["tu"], None)

    def test_schema_expansion_keeps_prepared_in_sync_with_live_lookups(self):
        db = self._base_db()
        _create_ref_tables(db)
        _create_link_tables(db)
        db.executescript("""
            ALTER TABLE ref_code ADD COLUMN extra_code TEXT;
            ALTER TABLE ref_call ADD COLUMN extra_call INTEGER;
            ALTER TABLE ref_slot ADD COLUMN extra_slot TEXT;
            ALTER TABLE link_symbols ADD COLUMN extra_sym INTEGER;
        """)
        db.executemany(
            "INSERT INTO functions(rva,role,name,size,tu) VALUES (?,?,?,?,?)",
            [(0x1000, "owned", "?One@Demo@@QAEXXZ", 16, "src/One.cpp"),
             (0x1020, "owned", "?Two@Demo@@QAEXXZ", 16, "src/Two.cpp")],
        )
        ref_cov = {"revision": self.revision, "decoder": "test"}
        db.execute("INSERT INTO ref_meta VALUES (?)", (json.dumps(ref_cov),))
        db.executemany(
            "INSERT INTO ref_code VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(0x1000, "?One@Demo@@QAEXXZ", "owned", "src/One.cpp", None, None, 0, "decoded", 16, 16, 0, 0, 0, "c1"),
             (0x1020, "?Two@Demo@@QAEXXZ", "owned", "src/Two.cpp", None, None, 0, "decoded", 16, 16, 0, 0, 0, "c2")],
        )
        db.execute("INSERT INTO ref_call VALUES (?,?,?,?)", (0x1004, 0x1000, 0x1020, 77))
        db.execute("INSERT INTO ref_vtable VALUES (?,?,?)",
                   (0x5000, 0, json.dumps([{"symbol": "??_7V@@6B@", "rva": "0x00005000", "slots": 1, "candidates": 1}])))
        db.execute("INSERT INTO ref_slot VALUES (?,?,?,?,?)", (0x1020, 0x5000, 0, json.dumps([0x1020]), "s1"))
        db.execute("INSERT INTO link_symbols VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   ("?One@Demo@@QAEXXZ", "code", 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 99))

        meta = {"revision": self.revision, "checker": None, "references": ref_cov, "link": {"objects": 0}}
        _assert_prepared_matches_live(self, db, meta, [0x1000, 0x1020])
        item = navigate.Search(db, meta, prepared=True).find("0x1020")["function"]
        self.assertEqual(item["references"]["row"]["extra_code"], "c2")
        self.assertEqual(item["references"]["callers"][0]["extra_call"], 77)
        self.assertEqual(item["references"]["vtable_slots"][0]["extra_slot"], "s1")
        item1 = navigate.Search(db, meta, prepared=True).find("0x1000")["function"]
        self.assertEqual(item1["primary_symbol"]["extra_sym"], 99)

    def test_preload_zero_limit_and_error_contracts(self):
        db = self._base_db()
        _create_ref_tables(db)
        _create_link_tables(db)
        ref_cov = {"revision": self.revision, "decoder": "test"}
        db.execute("INSERT INTO ref_meta VALUES (?)", (json.dumps(ref_cov),))
        db.executemany(
            "INSERT INTO ref_code VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(0x100, "?A", "owned", "src/A.cpp", None, None, 0, "decoded", 8, 8, 0, 0, 0),
             (0x110, "?B", "owned", "src/B.cpp", None, None, 0, "decoded", 8, 8, 0, 0, 0)],
        )
        db.execute("INSERT INTO ref_call VALUES (?,?,?)", (0x104, 0x100, 0x110))
        db.execute("INSERT INTO ref_vtable VALUES (?,?,?)",
                   (0x500, 0, json.dumps([{"symbol": "??_7V@@6B@", "rva": "0x00000500", "slots": 1, "candidates": 1}])))
        db.execute("INSERT INTO ref_slot VALUES (?,?,?,?)", (0x110, 0x500, 0, json.dumps([0x110])))
        db.execute("INSERT INTO link_sources VALUES (1, 'src/A.cpp', '0', '1', '2', '3')")
        db.execute("INSERT INTO link_symbols VALUES ('?A', 'code', 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0)")
        db.execute("INSERT INTO link_callers VALUES ('?A', 1, 1, NULL, 0, 0)")

        ref_get = reference_index.preload(db, {0x100, 0x110}, limit=0, coverage=ref_cov)
        for rva in (0x100, 0x110):
            self.assertEqual(ref_get(rva), reference_index.lookup(db, rva, limit=0, coverage=ref_cov))
        with self.assertRaises(KeyError):
            ref_get(0x999)
        with self.assertRaises(ValueError):
            reference_index.preload(db, {0x100}, limit=-1)

        link_get = link_index.preload(db, {"?A", "?Missing"}, limit=0)
        for sym in ("?A", "?Missing"):
            self.assertEqual(link_get(sym), link_index.lookup(db, sym, limit=0))
        with self.assertRaises(KeyError):
            link_get("?Other")
        with self.assertRaises(ValueError):
            link_index.preload(db, {"?A"}, limit=-1)

    def test_multi_wave_pipelined_compression_and_byte_budget_are_deterministic(self):
        db = self._base_db()
        _create_ref_tables(db)
        ref_cov = {"revision": self.revision, "decoder": "test", "code_rows": 600}
        db.execute("INSERT INTO ref_meta VALUES (?)", (json.dumps(ref_cov),))

        n_rows = 600
        db.executemany(
            "INSERT INTO functions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(0x1000 + i * 16, "owned", f"?Fn{i}@Demo@@QAEXXZ", 16, "Obj",
              f"src/U{i % 5}.cpp", i + 1, "B", "medium", "N:ledger", None, None, None, None)
             for i in range(n_rows)],
        )
        db.executemany(
            "INSERT INTO names VALUES (?,?,?)",
            [(f"?Fn{i}@Demo@@QAEXXZ", 0x1000 + i * 16, f"void Demo::Fn{i}()") for i in range(n_rows)],
        )
        db.executemany(
            "INSERT INTO ref_code VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(0x1000 + i * 16, f"?Fn{i}@Demo@@QAEXXZ", "owned", f"src/U{i % 5}.cpp",
              "N:ledger", "medium", 0, "decoded", 16, 16, 0, 0, 0)
             for i in range(n_rows)],
        )
        db.executemany(
            "INSERT INTO ref_call VALUES (?,?,?)",
            [(0x10000 + i * 4, 0x1000 + i * 16, 0x1000 + ((i + 1) % n_rows) * 16)
             for i in range(n_rows)],
        )

        meta = {"revision": self.revision, "checker": None, "references": ref_cov}
        with patch.object(navigate, "_compress_workers", return_value=1):
            with db:
                res_single = navigate.render_owned(db, meta)
            single_rows = db.execute("SELECT rva, payload FROM prepared ORDER BY rowid").fetchall()

        for label, patches in (
            ("row_waves", dict(_COMPRESS_WAVE_ROWS=128)),
            ("byte_waves", dict(_COMPRESS_WAVE_BYTES=32 * 1024)),
        ):
            with self.subTest(mode=label), \
                    patch.object(navigate, "_compress_workers", return_value=3), \
                    patch.multiple(navigate, **patches):
                with db:
                    db.execute("DELETE FROM prepared")
                    res_multi = navigate.render_owned(db, meta)
                multi_rows = db.execute("SELECT rva, payload FROM prepared ORDER BY rowid").fetchall()
                self.assertEqual(res_multi, res_single)
                self.assertEqual([r[0] for r in multi_rows], [0x1000 + i * 16 for i in range(n_rows)])
                self.assertEqual(multi_rows, single_rows)

        db.row_factory = sqlite3.Row
        search_live = navigate.Search(db, meta, prepared=False)
        for idx in (0, 1, n_rows // 2, n_rows - 1):
            rva, payload = single_rows[idx]
            self.assertEqual(json.loads(zlib.decompress(payload)),
                             search_live._read_detail(rva, navigate.DEFAULT_LIMIT))

    def test_minimal_subset_schemas_match_live_lookups(self):
        db = self._base_db()
        db.executescript("""
            CREATE TABLE link_symbols(symbol TEXT PRIMARY KEY, emitted INTEGER);
            INSERT INTO link_symbols VALUES ('?One@Demo@@QAEXXZ', 1);
            CREATE TABLE ref_meta(metrics TEXT);
            CREATE TABLE ref_code(rva INTEGER PRIMARY KEY, name, role, tu, name_evidence,
                                  confidence, accepted_name_count, decode);
            CREATE TABLE ref_call(site_rva INTEGER PRIMARY KEY, caller_rva, callee_rva);
            CREATE TABLE ref_slot(target_rva, vtable_rva, slot, listed);
            CREATE TABLE ref_vtable(vtable_rva, ambiguous, bindings);
        """)
        db.executemany(
            "INSERT INTO functions(rva,role,name,size,tu) VALUES (?,?,?,?,?)",
            [(0x100, "owned", "?One@Demo@@QAEXXZ", 10, "src/One.cpp"),
             (0x110, "owned", "?Two@Demo@@QAEXXZ", 10, "src/Two.cpp")],
        )
        db.executemany(
            "INSERT INTO ref_code VALUES (?,?,?,?,?,?,?,?)",
            [(0x100, "?One@Demo@@QAEXXZ", "owned", "src/One.cpp", None, None, 0, "decoded"),
             (0x110, "?Two@Demo@@QAEXXZ", "owned", "src/Two.cpp", None, None, 0, "decoded")],
        )
        db.execute("INSERT INTO ref_call VALUES (?,?,?)", (0x104, 0x100, 0x110))
        ref_cov = {"revision": self.revision, "decoder": "test"}
        db.execute("INSERT INTO ref_meta VALUES (?)", (json.dumps(ref_cov),))
        meta = {"revision": self.revision, "checker": None, "references": ref_cov,
                "link": {"revision": self.revision}}
        _assert_prepared_matches_live(self, db, meta, [0x100, 0x110])

    def test_oversize_record_skipped_from_prepared(self):
        db = self._base_db()
        db.executemany(
            "INSERT INTO functions(rva,role,name,size,tu) VALUES (?,?,?,?,?)",
            [(0x100, "owned", "?Small", 8, "src/A.cpp"),
             (0x200, "owned", "?Huge", 8, "src/A.cpp")],
        )
        db.execute("INSERT INTO names VALUES ('?Huge', ?, ?)", (0x200, "x" * 400))
        meta = {"revision": self.revision, "checker": None}
        with patch.object(navigate, "MAX_DETAIL", 500):
            with db:
                summary = navigate.render_owned(db, meta)
        self.assertEqual(summary["rows"], 1)
        stored = [r[0] for r in db.execute("SELECT rva FROM prepared ORDER BY rva")]
        self.assertEqual(stored, [0x100])


if __name__ == "__main__":
    unittest.main()
