"""Offline synthetic tests for working-TU navigation (work:<tu>), limits, provenance and overlays."""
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
import reference_index
from tools.gates.git_objects import Git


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


class WorkWorkflowTests(unittest.TestCase):
    revision = "c" * 40
    tu_a = "src/a/Measure.cpp"
    tu_b = "src/b/Measure.cpp"
    tu_empty = "src/Empty.cpp"

    def _build_db(self, *, measured=False, with_refs=True):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript(index.SCHEMA)
        contents = {
            "include/A.h": b"struct Measure { virtual void Virt(); };\n",
            "include/B.h": b"void Ext();\n",
            self.tu_a: (
                b'#include "A.h"\n#include "B.h"\n'
                b"// FUNCTION: BFME2 0x100\n"
                b"// FUNCTION: BFME2 0x120\n"
                b"// FUNCTION: BFME2 0x140\n"
                b"// FUNCTION: BFME2 0x160\n"
                b"// FUNCTION: BFME2 0x180\n"
                b"// FUNCTION: BFME2 0x1A0\n"
            ),
            self.tu_b: b'#include "B.h"\n// FUNCTION: BFME2 0x200\n',
            self.tu_empty: b'#include "A.h"\n',
        }
        files = {p: SimpleNamespace(oid=p, regular=True) for p in contents}
        git = SimpleNamespace(read_blob=lambda oid, limit: (len(contents[oid]), contents[oid]))
        anchors, coverage = index.index_sources(db, git, files)

        def fn(name, owner, size, *, role="owned", ev="N:ledger", aliases=()):
            return dict(name=name, role=role, size=size, object=owner,
                        name_evidence=ev, confidence="medium", accepted_names=aliases)

        rows = {
            0x0F0: fn("?MissingAnchor@Measure@@QAEXXZ", "a", 40),  # no // FUNCTION: line
            0x100: fn("?DonorTarget@Measure@@QAEXXZ", "a", 80),
            0x120: fn("?rva00000120@Stub@@QAEXXZ", "a", 60, ev="?:placeholder",
                      aliases=["?RealAlias@Measure@@QAEXXZ", "?SecondAlias@Measure@@QAEXH@Z"]),
            0x140: fn("?Virt@Measure@@UAEXXZ", "a", 90),
            0x160: fn("?NamedWork@Measure@@QAEXXZ", "a", 50),
            0x180: fn("?MatchedProven@Measure@@QAEXXZ", "a", 70),
            0x1A0: fn("?MatchedUnproven@Measure@@QAEXXZ", "a", 30),
            0x1C0: fn("?InlineHelper@Measure@@QAEXXZ", "a", 20, role="comdat"),
            0x200: fn("?ExternalCaller@Other@@QAEXXZ", "b", 40),
        }
        labels = {
            "?rva00000120@Stub@@QAEXXZ": "void __thiscall Stub::rva00000120(void)",
            "?RealAlias@Measure@@QAEXXZ": "void __thiscall Measure::RealAlias(void)",
            "?Virt@Measure@@UAEXXZ": "virtual void __thiscall Measure::Virt(void)",
            "?ExternalCaller@Other@@QAEXXZ": "void __thiscall Other::ExternalCaller(void)",
        }
        meas = {}
        if measured:
            meas = {
                0x0F0: ("MISSING", 0, False, False),
                0x100: ("DIFF", 40, False, False),
                0x120: ("PARTIAL", 50, False, False),
                0x140: ("DIFF", 20, False, False),
                0x160: ("DIFF", 75, False, False),
                0x180: ("MATCH", 100, True, True),
                0x1A0: ("MATCH", 100, False, False),
                0x200: ("MATCH", 100, True, True),
            }
        index.insert_rows(db, rows, {"a": self.tu_a, "b": self.tu_b}, anchors, labels, meas)
        contents["worklist"] = (
            b"rva\tzero_hour_file\tzero_hour_line\tzero_hour_function\treference_kind\n"
            b"0x100\treference/Old.cpp\t12\tMeasure::DonorTarget\tdef\n"
            b"0x100\treference/Old.h\t4\tMeasure::DonorTarget\tdecl\n"
        )
        index.index_donors(db, git, SimpleNamespace(oid="worklist", regular=True),
                           {"reference/Old.cpp", "reference/Old.h"})
        meta = dict(revision=self.revision, checker="f" * 64 if measured else None,
                    measured=len(meas), header_inventory=coverage)
        if with_refs:
            _create_ref_tables(db)
            ref_stats = dict(call_coverage="partial (linear near32 calls to exact code entries)",
                             slot_coverage="partial (listed tables, retail pointers to exact code entries)",
                             decoder="test", decoded_rows=8, partial_rows=1, indirect_calls=3)
            db.execute("INSERT INTO ref_meta VALUES (?)", (json.dumps(ref_stats),))
            db.executemany(
                "INSERT INTO ref_code VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [(rva, rows[rva]["name"], rows[rva]["role"], self.tu_a if rva < 0x200 else self.tu_b,
                  rows[rva]["name_evidence"], "medium", len(rows[rva]["accepted_names"]),
                  "partial" if rva == 0x160 else "decoded", rows[rva]["size"], rows[rva]["size"],
                  2 if rva == 0x140 else 0, 1 if rva == 0x160 else 0, 0)
                 for rva in rows if rva != 0x0F0])
            # Calls:
            # - 0x200 calls 0x120 3 times (strongest external caller)
            # - 0x180 calls 0x120 2 times (concrete same-TU caller)
            # - 0x120 calls 0x1C0 (same-TU comdat) 2 times and 0x160 1 time
            # - 0x180 calls 0x180 (matched self-call) 5 times -> should rank below actionable same-TU edges when measured
            db.executemany("INSERT INTO ref_call VALUES (?,?,?)", [
                (0x2000, 0x200, 0x120), (0x2004, 0x200, 0x120), (0x2008, 0x200, 0x120),
                (0x1810, 0x180, 0x120), (0x1814, 0x180, 0x120),
                (0x1210, 0x120, 0x1C0), (0x1214, 0x120, 0x1C0), (0x1218, 0x120, 0x160),
                (0x1820, 0x180, 0x180), (0x1824, 0x180, 0x180), (0x1828, 0x180, 0x180),
                (0x182C, 0x180, 0x180), (0x1830, 0x180, 0x180),
            ])
            db.execute("INSERT INTO ref_vtable VALUES (?,?,?)", (0x9000, 0, '[{"slots":2}]'))
            db.execute("INSERT INTO ref_slot VALUES (?,?,?,?)", (0x140, 0x9000, 1, "[320]"))
            meta["references"] = ref_stats
        return db, navigate.Search(db, meta, prepared=False)

    def _assert_indexed(self, db, fn):
        statements = []
        db.set_trace_callback(statements.append)
        try:
            res = fn()
        finally:
            db.set_trace_callback(None)
        self.assertTrue(statements)
        for sql in statements:
            plan = [r[3] for r in db.execute("EXPLAIN QUERY PLAN " + sql)]
            self.assertFalse(any(step.startswith("SCAN ") for step in plan), (sql, plan))
            self.assertNotIn(" LIKE ", sql.upper())
        return res

    def test_static_work_groups_callers_callees_aliases_same_tu_and_indexed(self):
        db, view = self._build_db(measured=False, with_refs=True)
        res = self._assert_indexed(db, lambda: view.find(r"work:a\measure.CPP", 6))
        self.assertEqual(res["path"], self.tu_a)
        self.assertFalse(res["path_ambiguous"])
        self.assertEqual(res["direct_includes"], ["include/A.h", "include/B.h"])
        self.assertEqual(res["provenance"], {
            "mode": "static_only", "measured": False, "navigation_only": False,
            "static_references": True, "donor_hints_only": True,
        })
        self.assertEqual([g["group"] for g in res["groups"]],
                         ["unanchored", "donor_hinted", "placeholder", "virtual_named", "named"])
        by_group = {g["group"]: g for g in res["groups"]}
        # Unanchored target has line=None and row_status='not_indexed' (never guessed).
        unanch = by_group["unanchored"]["targets"][0]
        self.assertEqual(unanch["rva"], "0x000000F0")
        self.assertIsNone(unanch["line"])
        self.assertEqual(unanch["row_status"], "not_indexed")
        # Donor target carries donor_hints_only=True.
        donor_t = by_group["donor_hinted"]["targets"][0]
        self.assertEqual(donor_t["rva"], "0x00000100")
        self.assertTrue(donor_t["donor_hints_only"])
        self.assertEqual(len(donor_t["donor_hints"]), 2)
        # Placeholder target exposes real aliases, strongest callers/callees and same-TU comdat callee.
        ph = by_group["placeholder"]["targets"][0]
        self.assertEqual(ph["rva"], "0x00000120")
        self.assertEqual(ph["aliases"], ["?RealAlias@Measure@@QAEXXZ", "?SecondAlias@Measure@@QAEXH@Z"])
        self.assertEqual(ph["alias_labels"]["?RealAlias@Measure@@QAEXXZ"],
                         "void __thiscall Measure::RealAlias(void)")
        self.assertEqual([(c["rva"], c["sites"], c["same_tu"]) for c in ph["callers"]],
                         [("0x00000200", 3, False), ("0x00000180", 2, True)])
        self.assertEqual([(c["rva"], c["sites"], c["same_tu"], c["role"]) for c in ph["callees"]],
                         [("0x000001C0", 2, True, "comdat"), ("0x00000160", 1, True, "owned")])
        self.assertEqual(ph["same_tu_callers_count"], 1)
        self.assertEqual(ph["same_tu_callees_count"], 2)
        # Virtual target exposes vtable slot and indirect call caveat; partial decode is disclosed.
        vt = by_group["virtual_named"]["targets"][0]
        self.assertEqual(vt["vtable_slots"], [{"vtable_rva": "0x00009000", "slot": 1}])
        self.assertEqual(vt["indirect_calls"], 2)
        named_by_rva = {t["rva"]: t for t in by_group["named"]["targets"]}
        self.assertEqual(named_by_rva["0x00000160"]["row_status"], "partial")
        self.assertEqual(named_by_rva["0x00000160"]["unsupported_calls"], 1)
        # Concrete same-TU references include owned->owned and owned->comdat edges with lines.
        edges = {(e["caller_rva"], e["callee_rva"]): e for e in res["same_tu_references"]}
        self.assertIn(("0x00000180", "0x00000120"), edges)
        self.assertEqual(edges[("0x00000180", "0x00000120")]["caller_line"], 7)
        self.assertEqual(edges[("0x00000180", "0x00000120")]["callee_line"], 4)
        self.assertEqual(edges[("0x00000120", "0x000001C0")]["callee_role"], "comdat")
        self.assertIn("coverage", res)

    def test_measured_work_separates_pending_proven_and_prioritizes_actionable_same_tu_edges(self):
        db, view = self._build_db(measured=True, with_refs=True)
        res = self._assert_indexed(db, lambda: view.find("work:" + self.tu_a, 6))
        self.assertEqual(res["provenance"]["mode"], "measured")
        self.assertTrue(res["provenance"]["measured"])
        self.assertEqual([g["group"] for g in res["groups"]],
                         ["unanchored", "pending_donor", "pending_placeholder",
                          "pending_virtual", "pending_named", "matched_unproven"])
        # Matched + proven (0x180) is excluded from actionable groups, counted in summary.
        all_rvas = {t["rva"] for g in res["groups"] for t in g["targets"]}
        self.assertNotIn("0x00000180", all_rvas)
        self.assertIn("0x000001A0", all_rvas)
        self.assertEqual(res["summary"]["matched"], 2)
        self.assertEqual(res["summary"]["proven"], 1)
        self.assertEqual(res["summary"]["pending"], 5)
        # Actionable same-TU edges rank above matched-only edge (0x180->0x180, 5 sites), tie-broken by RVA.
        self.assertEqual([(e["caller_rva"], e["callee_rva"]) for e in res["same_tu_references"]], [
            ("0x00000120", "0x000001C0"),
            ("0x00000180", "0x00000120"),
            ("0x00000120", "0x00000160"),
            ("0x00000180", "0x00000180"),
        ])
        self.assertEqual(res["same_tu_references"][1]["caller_status"], "MATCH")
        self.assertEqual(res["same_tu_references"][1]["callee_status"], "PARTIAL")

    def test_work_does_not_count_absent_measurements_as_failed_checks(self):
        db, view = self._build_db(measured=True, with_refs=True)
        db.execute("UPDATE functions SET status=NULL, percent=NULL, proven=NULL, verified=NULL WHERE rva=?", (0x120,))
        res = self._assert_indexed(db, lambda: view.find("work:" + self.tu_a, 6))
        self.assertEqual(res["summary"]["unmeasured"], 1)
        self.assertEqual(res["summary"]["pending"], 4)
        group = next(g for g in res["groups"] if g["group"] == "unmeasured")
        self.assertEqual([t["rva"] for t in group["targets"]], ["0x00000120"])
        self.assertIsNone(group["targets"][0]["status"])

    def test_limits_truncation_no_references_and_ambiguity_handling(self):
        db, view = self._build_db(measured=False, with_refs=True)
        # Ambiguous TU suffix refuses to guess; header and missing return empty.
        amb = view.find("work:Measure.cpp", 1)
        self.assertTrue(amb["path_ambiguous"] and amb["ambiguous"] and amb["truncated"])
        self.assertNotIn("groups", amb)
        self.assertEqual(view.find("work:A.h")["paths"], [])
        self.assertEqual(view.find("work:NoSuch.cpp")["paths"], [])
        # Empty TU succeeds cleanly.
        empty = view.find("work:Empty.cpp")
        self.assertEqual(empty["groups"], [])
        self.assertEqual(empty["summary"]["owned_functions"], 0)
        # Explicit limit=1 truncates peers, aliases, donors, includes and same-TU edges honestly.
        tight = view.find("work:" + self.tu_a, 1)
        self.assertTrue(tight["truncated"])
        self.assertEqual(tight["limits"]["per_target_peers"], 1)
        self.assertTrue(tight["same_tu_references_truncated"])
        ph = next(g for g in tight["groups"] if g["group"] == "placeholder")["targets"][0]
        self.assertTrue(ph["aliases_truncated"] and ph["callers_truncated"] and ph["callees_truncated"])
        # Explicit TU scan cap triggers tu_scan_truncated.
        with patch.object(navigate, "WORK_SCAN_LIMIT", 2):
            capped = view.find("work:" + self.tu_a, 6)
            self.assertTrue(capped["tu_scan_truncated"] and capped["truncated"])
            self.assertEqual(capped["summary"]["owned_functions"], 2)
        # Index without references works cleanly without ref_* tables.
        db_no_ref, view_no_ref = self._build_db(measured=False, with_refs=False)
        res = self._assert_indexed(db_no_ref, lambda: view_no_ref.find("work:" + self.tu_a, 6))
        self.assertFalse(res["provenance"]["static_references"])
        self.assertNotIn("coverage", res)
        self.assertNotIn("same_tu_references", res)
        self.assertEqual([g["group"] for g in res["groups"]],
                         ["unanchored", "donor_hinted", "placeholder", "named"])
        self.assertNotIn("callers", res["groups"][0]["targets"][0])


class WorkOverlayTests(unittest.TestCase):
    tu = "src/One.cpp"
    other = "src/Two.cpp"
    checker = "f" * 64

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "index.db"
        self.repo = Path(folder.name) / "repo"
        self.repo.mkdir()
        self.git = Git(self.repo)
        self.addCleanup(self.git.__exit__, None, None, None)
        self.git.run("init", "-q")
        self.old_body = (
            b'#include "Base.h"\n'
            b"// FUNCTION: BFME2 0x123\nvoid One::Step() {}\n"
            b"// FUNCTION: BFME2 0x124\nvoid One::Next() {}\n"
        )
        self.base = self._commit({
            self.tu: self.old_body,
            self.other: b'#include "Base.h"\n// FUNCTION: BFME2 0x125\nvoid Two::Call() {}\n',
            "include/Base.h": b"struct Base {};\n",
            "include/Extra.h": b"struct Extra {};\n",
            "config/map.json": b"{}",
            "baseline/game.dat": b"fixture",
        })
        self.tree = self.git.tree_oid(self.base)
        retail = patch.object(reference_index, "RETAIL_SHA256", hashlib.sha256(b"fixture").hexdigest())
        retail.start()
        self.addCleanup(retail.stop)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.executescript("PRAGMA application_id=0x42464D45;" + index.SCHEMA)
            _create_ref_tables(db)
            files = dict(self.git.tree(self.base, "src", "include"))
            anchors, inv = index.index_sources(db, self.git, files)
            rows = {
                0x123: dict(role="owned", object="One", size=20, name="One::Step", accepted_names=[]),
                0x124: dict(role="owned", object="One", size=12, name="One::Next",
                            name_evidence="?:placeholder", accepted_names=[]),
                0x125: dict(role="owned", object="Two", size=16, name="Two::Call", accepted_names=[]),
            }
            index.insert_rows(db, rows, {"One": self.tu, "Two": self.other}, anchors, {},
                              {rva: ("MATCH", 100, True, True) for rva in rows})
            db.executemany("INSERT INTO ref_code VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", [
                (rva, rows[rva]["name"], "owned", self.tu if rva < 0x125 else self.other,
                 None, None, 0, "decoded", 10, 10, 0, 0, 0) for rva in rows
            ])
            db.executemany("INSERT INTO ref_call VALUES (?,?,?)", [(0x500, 0x123, 0x124), (0x600, 0x125, 0x123)])
            refs = dict(revision=self.base, tree=self.tree, retail_sha256=reference_index.RETAIL_SHA256,
                        retail_blob=self.git.ledger_oid(self.tree, "baseline/game.dat"),
                        call_coverage="partial", slot_coverage="partial", decoder="test", decoded_rows=3)
            db.execute("INSERT INTO ref_meta VALUES (?)", (json.dumps(refs),))
            meta = dict(revision=self.base, tree=self.tree, schema=index.VERSION, map_sha256=hashlib.sha256(b"{}").hexdigest(),
                        rows=3, assigned=3, measured=3, checker=self.checker, hosted_verified=False,
                        donor_hints=0, header_inventory=inv, references=refs)
            db.execute("INSERT INTO metadata VALUES (?)", (json.dumps(meta),))

    def _commit(self, files):
        for rel, data in files.items():
            target = self.repo / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        self.git.run("add", "--all")
        self.git.run("-c", "user.name=Navigator", "-c", "user.email=test@example.invalid",
                     "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
        return index.resolve(self.repo, "HEAD")

    def test_work_overlay_updates_lines_includes_suppresses_measurements_and_stays_indexed(self):
        original = self.db.read_bytes()
        # Base is measured and all matched+proven -> work: has 0 actionable groups.
        base_view = navigate.Navigator(self.db, self.base, self.checker, repo=self.repo)
        self.addCleanup(base_view.close)
        base_res = base_view.find("work:One.cpp")
        self.assertTrue(base_res["provenance"]["measured"])
        self.assertEqual(base_res["groups"], [])

        # Commit shifted lines + new literal include -> refresh overlay must reflect both and stay static-only.
        new_body = (
            b'#include "Base.h"\n#include "Extra.h"\n\n'
            b"// FUNCTION: BFME2 0x123\nvoid One::Step() {\n    // shifted\n}\n"
            b"// FUNCTION: BFME2 0x124\nvoid One::Next() {}\n"
        )
        head = self._commit({self.tu: new_body})
        overlay = navigate.Navigator(self.db, head, refresh_from=self.base, repo=self.repo)
        self.addCleanup(overlay.close)

        statements = []
        overlay.db.set_trace_callback(statements.append)
        try:
            ans = json.loads(overlay.response(dict(revision=head, query="work:One.cpp", limit=6)))
        finally:
            overlay.db.set_trace_callback(None)
        self.assertTrue(statements)
        for sql in statements:
            plan = [r[3] for r in overlay.query("EXPLAIN QUERY PLAN " + sql)]
            self.assertFalse(any(step.startswith("SCAN ") for step in plan), (sql, plan))
            self.assertNotIn(" LIKE ", sql.upper())

        self.assertTrue(ans["navigation_only"])
        self.assertEqual(ans["refreshed_from"], self.base)
        self.assertEqual(ans["provenance"], {
            "mode": "static_only", "measured": False, "navigation_only": True,
            "static_references": True, "donor_hints_only": True,
        })
        self.assertEqual(ans["direct_includes"], ["include/Base.h", "include/Extra.h"])
        targets = {t["rva"]: t for g in ans["groups"] for t in g["targets"]}
        self.assertEqual(targets["0x00000123"]["line"], 4)
        self.assertEqual(targets["0x00000124"]["line"], 8)
        self.assertEqual(targets["0x00000123"]["focus_args"][3], head)
        for t in targets.values():
            for key in ("status", "percent", "proven", "verified"):
                self.assertIsNone(t[key])
        edge = ans["same_tu_references"][0]
        self.assertEqual((edge["caller_line"], edge["callee_line"]), (4, 8))
        self.assertNotIn("caller_status", edge)
        self.assertEqual(original, self.db.read_bytes())


if __name__ == "__main__":
    unittest.main()
