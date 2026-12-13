"""Small, synthetic navigator fixtures. No game image, object inventory or Git subprocess."""
import json
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import navigate
import navigator_index as index


class NavigationRelations(unittest.TestCase):
    revision = "b" * 40
    primary = "?Step@Measure@Demo@@QAEXXZ"
    alias = "?Hit@Alias@Demo@@QAEXXZ"
    first = "src/a/Measure.cpp"
    second = "src/b/Measure.cpp"
    header = "include/core/Measure.h"

    def setUp(self):
        db = self.db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript(index.SCHEMA)
        contents = {
            self.header: b"""namespace Demo {
struct Measure {
    void Read(int n);
    void Read(float n);
    void Step() { InnerCall(); }
};
struct Alias { void Hit(); };
// void CommentOnly();
}
""",
            "include/other/Measure.h": b"struct Other {};",
            "include/Else.h": b"",
            "include/Wrapper.h": b'#include "core/Measure.h"\n',
            self.first: b'#include "core/Measure.h"\n#include "Else.h"\n// FUNCTION: BFME2 0x123\n',
            self.second: b'#include "Measure.h"\n',
            "src/Transitive.cpp": b'#include "Wrapper.h"\n',
            "src/Computed.cpp": b"#include HEADER_NAME\n",
        }
        files = {path: SimpleNamespace(oid=path, regular=True) for path in contents}
        git = SimpleNamespace(read_blob=lambda oid, limit: (len(contents[oid]), contents[oid]))
        anchors, coverage = index.index_sources(db, git, files)

        def owned(name, owner, *aliases):
            return dict(name=name, role="owned", size=10, object=owner, accepted_names=aliases)

        rows = {
            0x123: owned(self.primary, "a", self.alias, "?Hit@Alias@Demo@@QAEXH@Z"),
            0x124: owned("?Read@Measure@Demo@@QAEXH@Z", "a"),
            0x125: owned("?Read@Measure@Demo@@QAEXM@Z", "b"),
        }
        labels = {self.primary: "void __thiscall Demo::Measure::Step(class ParameterOnly *)"}
        measured = {0x123: ("MATCH", 100, False, False), 0x124: ("PARTIAL", 50, False, False)}
        index.insert_rows(db, rows, {"a": self.first, "b": self.second}, anchors, labels, measured)
        contents["worklist"] = (
            b"rva\tzero_hour_file\tzero_hour_line\tzero_hour_function\treference_kind\n"
            b"0x123\treference/Old.h\t10\tOld::Step\tdecl\n"
            b"0x123\treference/Old.cpp\t30\tOld::Step\tdef\n"
            b"0x124\treference/absent.h\t21\tOld::Missing\tdecl\n"
            b"0x125\tinclude/Else.h\t11\tOld::Invalid\tdecl\n")
        entry = SimpleNamespace(oid="worklist", regular=True)
        index.index_donors(db, git, entry, {"reference/Old.h", "reference/Old.cpp", "include/Else.h"})
        meta = dict(revision=self.revision, checker=None, measured=2, header_inventory=coverage)
        self.view = navigate.Search(db, meta, prepared=False)

    def test_exact_symbols_aliases_and_overload_ambiguity_before_limit(self):
        find = self.view.find
        self.assertEqual(find("symbol:" + self.alias)["function"]["name"], self.primary)
        self.assertEqual(find("symbol:" + self.alias.lower())["matches"], [])
        self.assertEqual(find("symbol:?Hit@*")["function"]["rva"], "0x00000123")
        self.assertEqual(find("Alias::Hit")["function"]["rva"], "0x00000123")
        self.assertEqual(find("ParameterOnly")["function"]["name"], self.primary)
        self.assertEqual(find("name:ParameterOnly")["matches"], [])
        for query in ("name:measure::read", "name:Demo::Measure::R*", "symbol:?Read@*", "context:Read"):
            with self.subTest(query=query):
                response = find(query, limit=1)
                self.assertTrue(response["ambiguous"])
                self.assertTrue(response["truncated"])
                self.assertEqual(len(response["matches"]), 1)
                self.assertNotIn("function", response)
                self.assertNotIn("header_candidates", response)
        self.assertFalse(find("name:Read", limit=2)["truncated"])

    def test_tu_suffix_pending_and_conservative_reverse_edges(self):
        find = self.view.find
        for query in ("tu:Measure.cpp", "tu:meas*", "includers:Measure.h"):
            result = find(query, limit=1)
            self.assertTrue(result["ambiguous"])
            self.assertTrue(result["truncated"])
            self.assertEqual(len(result["paths"]), 1)
            self.assertNotIn("path", result)
        self.assertEqual(find("tu:Measure.h")["paths"], [])
        self.assertEqual(find(r"tu:a\measure.CPP")["path"], self.first)
        self.assertTrue(find("tu:" + self.second)["direct_includes_ambiguous"])
        self.assertEqual(find("pending:" + self.first)["function"]["rva"], "0x00000124")
        result = find("includers:core/Measure.h", limit=2)
        self.assertEqual(result["direct_includers"], ["include/Wrapper.h", self.first])
        self.assertTrue(result["direct_includers_truncated"])
        self.assertTrue(result["include_target_ambiguous"])
        self.assertEqual(result["computed_includers"], ["src/Computed.cpp"])
        self.assertEqual(result["impact_count"], 4)
        self.assertTrue(result["impact_sample_truncated"])
        wider = find("file:" + self.header)
        self.assertIn("src/Transitive.cpp", wider["impact_sample"])
        self.assertNotIn("src/Transitive.cpp", wider["direct_includers"])
        self.assertFalse(wider["direct_includers_truncated"])
        self.assertTrue(find("file:" + self.header, 1)["declarations_truncated"])

    def test_lexical_sites_and_worklist_names_are_separate(self):
        find = self.view.find
        result = find("decl:Measure::Read", limit=1)
        self.assertTrue(result["ambiguous"] and result["truncated"])
        self.assertEqual(result["declarations"], [
            dict(path=self.header, line=3, name="Demo::Measure::Read", kind="function")])
        self.assertEqual([r["line"] for r in find("decl:Read")["declarations"]], [3, 4])
        self.assertEqual(find("decl:CommentOnly")["declarations"], [])
        self.assertEqual(find("decl:InnerCall")["declarations"], [])
        self.assertTrue(find("mentions:InnerCall")["text_candidates"])
        self.assertEqual(find("name:Old::Step")["matches"], [])
        self.assertEqual(find("zh:Demo::Measure::Step")["donor_hints"], [])
        hints = find("zh:old::*", limit=1)
        self.assertTrue(hints["truncated"] and hints["ambiguous"] and hints["hint_only"])
        self.assertEqual(hints["source"], index.DONOR_WORKLIST)
        self.assertEqual(hints["donor_hints"][0]["worklist_rva"], "0x00000123")
        self.assertEqual(len(find("zh:Old::*")["donor_hints"]), 2)
        self.assertNotIn("function", hints)

    def test_bounded_context_uses_the_requested_alias_and_keeps_pins(self):
        request = dict(revision=self.revision, query="context:" + self.alias, limit=1)
        result = json.loads(self.view.response(request))
        self.assertFalse(result["hosted_verified"])
        self.assertEqual(result["function"]["line"], 3)
        self.assertTrue(result["function"]["aliases_truncated"])
        self.assertTrue(result["function"]["donor_hints_truncated"])
        self.assertTrue(result["direct_includes_truncated"] and result["truncated"])
        self.assertEqual(result["header_candidates"]["declarations"][0]["name"], "Demo::Alias::Hit")
        self.assertEqual(self.view.find("context:Hit")["header_candidates"]["declarations"][0]["name"],
                         "Demo::Alias::Hit")
        self.assertEqual(self.view.find("context:Hit")["declaration_name"], "Demo::Alias::Hit")
        full = self.view.find("context:0x123", 2)
        self.assertFalse(full["truncated"])
        self.assertEqual(full["declaration_name"], "Demo::Measure::Step")
        for changed in ({"revision": "a" * 40}, {"limit": False}, {"query": "decl:*"},
                        {"query": "zh:"}, {"query": "context:Hi*"}):
            with self.assertRaises(ValueError):
                self.view.response(request | changed)

    def test_prepared_and_live_results_agree_on_caps(self):
        self.db.executemany("INSERT INTO names VALUES (?,291,'')",
                            ((f"extra{i}",) for i in range(navigate.DEFAULT_LIMIT)))
        request = dict(revision=self.revision, query="0x123")
        joined = self.view.answer(request)
        self.assertTrue(joined["truncated"] and joined["function"]["aliases_truncated"])
        self.assertFalse(joined["function"]["donor_hints_truncated"])
        navigate.render_owned(self.db, self.view.meta)
        self.view.prepared = True
        self.assertEqual(json.loads(self.view.response(request)), joined)

    def test_interior_context_uses_the_covering_row_for_every_join(self):
        # A short fold from a different object ends just before the query.
        start, fold = 0x003A0700, 0x003A0774
        rows = {
            start: dict(role="owned", object="a", size=0x77, name=self.primary, accepted_names=[self.alias]),
            fold: dict(role="icf_fold", object="b", size=2, name="Fold", accepted_names=[]),
        }
        index.insert_rows(self.db, rows, {"a": self.first, "b": self.second},
                          {(self.first, start): 8}, {}, {start: ("MATCH", 100, True, True)})
        self.view.meta["checker"] = "f" * 64
        request = dict(revision=self.revision, checker=self.view.meta["checker"], query="context:0x003A0776")
        result = self.view.answer(request)
        exact = self.view.answer(request | {"query": "context:0x003A0700"})
        self.assertEqual(result, exact | dict(query=request["query"], requested_rva="0x003A0776", offset=0x76))
        self.assertEqual(result["function"], self.view.find("0x003A0700")["function"])
        self.assertEqual(result["function"]["focus_args"][-1], "0x003A0700")
        self.assertEqual(result["declaration_name"], "Demo::Measure::Step")
        self.assertTrue(self.view.find(request["query"], 1)["direct_includes_truncated"])
        with self.assertRaisesRegex(ValueError, "not a row start"):
            self.view.find("0x003A0776")
        self.assertEqual(self.view.find("context:003A0777")["matches"], [])
        navigate.render_owned(self.db, self.view.meta)
        self.view.prepared = True
        self.assertEqual(json.loads(self.view.response(request)), result)

        for point in ("003A0774", "003A0775"):
            with self.subTest(point=point):
                answer = self.view.find("context:" + point, 2)
                self.assertTrue(answer["ambiguous"])
                self.assertFalse(answer["truncated"])
                self.assertNotIn("function", answer)
                self.assertNotIn("header_candidates", answer)
                self.assertEqual([(m["rva"], m["offset"], m["owner"], m["tu"], m["status"])
                                  for m in answer["matches"]],
                                 [("0x003A0774", int(point, 16) - fold, "b", self.second, None),
                                  ("0x003A0700", int(point, 16) - start, "a", self.first, "MATCH")])
                first = self.view.find("context:" + point, 1)
                self.assertTrue(first["ambiguous"] and first["truncated"])
                self.assertEqual(first["matches"], answer["matches"][:1])

    def test_full_precision_at_maximum_overlap_and_limit(self):
        end = 1 << 32
        rows = {rva: dict(role="icf_fold", object="b", size=end - rva, name="", accepted_names=[])
                for rva in range(end - index.MAX_RESULTS - 2, end)}
        index.insert_rows(self.db, rows, {}, {}, {}, {})
        for point in (end - 3, end - 2, end - 1):
            result = self.view.find(f"context:0x{point:x}", index.MAX_RESULTS)
            self.assertTrue(result["ambiguous"])
            self.assertEqual(result["truncated"], point > end - 3)
            self.assertEqual([(m["rva"], m["offset"], m["owner"], m["tu"]) for m in result["matches"]],
                             [(f"0x{point - i:08X}", i, "b", None) for i in range(index.MAX_RESULTS)])

    def test_legacy_index_keeps_point_lookups_and_requires_rebuild_for_numeric_context(self):
        self.db.execute("DROP TABLE function_ranges")
        legacy = navigate.Search(self.db, self.view.meta, prepared=False)
        self.assertEqual(legacy.find("0x125")["function"]["tu"], self.second)
        self.assertEqual(legacy.find("context:Hit")["function"]["name"], self.primary)
        for query in ("context:0x125", "context:0x126"):
            with self.assertRaisesRegex(ValueError, "rerun build"):
                legacy.find(query)

    def test_impact_summary_keeps_full_count_beyond_largest_page(self):
        target = "include/Wide.h"
        units = [f"src/Wide{i:03d}.cpp" for i in range(index.MAX_RESULTS + 2)]
        index.index_impact(self.db, {target: set(units)}, [target, *units], lambda p: p in units)
        self.db.execute("INSERT INTO sources VALUES (?, 'wide.h', 'b')", (target,))
        result = self.view.find("includers:Wide.h", limit=index.MAX_RESULTS)
        self.assertEqual(result["impact_count"], len(units))
        self.assertEqual(result["impact_sample"], units[:index.MAX_RESULTS])
        self.assertTrue(result["impact_sample_truncated"])
        stored = self.db.execute("SELECT units FROM impact WHERE target=?", (target,)).fetchone()
        self.assertEqual(len(json.loads(stored[0])), index.MAX_RESULTS)

    def test_qualified_aliases_templates_operators_and_global_scope(self):
        self.assertEqual(
            index.symbol_name("?push_back@?$vector@HV?$allocator@H@_STL@@@_STL@@QAEXABH@Z",
                              "public: void __thiscall _STL::vector<int,class _STL::allocator<int> >::push_back(int const &)"),
            "_STL::vector::push_back")
        self.assertEqual(
            index.symbol_name("??1?$Box@H@@UAE@XZ",
                              "public: virtual __thiscall Box<int>::~Box<int>(void)"),
            "Box::~Box")
        self.assertEqual(index.symbol_name("??4Measure@Demo@@QAEAAV01@ABV01@@Z", ""), "Demo::Measure::operator=")
        self.assertEqual(index.symbol_name("?Foo@0@QAEXXZ", ""), "Foo::Foo")
        self.assertEqual(
            index.symbol_name("??6?$Box@H@@QAE_NH@Z",
                              "public: bool __thiscall Box<int>::operator<<(int)"),
            "Box::operator<<")
        self.assertEqual(
            index.symbol_name("??R?$Fn@H@@QAEXH@Z",
                              "public: void __thiscall Fn<int>::operator()(int)"),
            "Fn::operator()")
        self.assertEqual(
            index.symbol_name("??$getFn@H@Foo@@QAEP6AXM@ZH@Z",
                              "public: void (__cdecl * __thiscall Foo::getFn<int>(int))(float)"),
            "Foo::getFn")
        self.assertEqual(
            index.symbol_name("??_GMeasure@Demo@@UAEPAXI@Z",
                              "public: virtual void * __thiscall Demo::Measure::`scalar deleting destructor'(unsigned int)"),
            "")

        extra = {
            0x200: dict(role="owned", object="a", size=24,
                        name="?clear@?$Box@H@@QAEXXZ",
                        accepted_names=["??4Measure@Demo@@QAEAAV01@ABV01@@Z", "?Hit@Other@Demo@@QAEXXZ"]),
            0x210: dict(role="owned", object="b", size=12,
                        name="??2Measure@Demo@@SAPAXI@Z", accepted_names=[]),
        }
        labels = {
            "?clear@?$Box@H@@QAEXXZ": "public: void __thiscall Box<int>::clear(void)",
            "??4Measure@Demo@@QAEAAV01@ABV01@@Z": "public: struct Demo::Measure & __thiscall Demo::Measure::operator=(struct Demo::Measure const &)",
            "?Hit@Other@Demo@@QAEXXZ": "public: void __thiscall Demo::Other::Hit(void)",
            "??2Measure@Demo@@SAPAXI@Z": "public: static void * __cdecl Demo::Measure::operator new(unsigned int)",
        }
        index.insert_rows(self.db, extra, {"a": self.first, "b": self.second}, {}, labels, {})
        self.assertEqual(self.view.find("name:Box::clear")["function"]["rva"], "0x00000200")
        self.assertEqual(self.view.find("name:::Demo::Measure::operator=")["function"]["rva"], "0x00000200")
        self.assertEqual(self.view.find("name:Demo::Measure::operator new")["function"]["rva"], "0x00000210")
        self.assertEqual(self.view.find("name:Measure::operator new tu:b/Measure.cpp")["function"]["rva"], "0x00000210")
        self.assertEqual(self.view.find("0x200")["function"]["alias_labels"]["??4Measure@Demo@@QAEAAV01@ABV01@@Z"],
                         labels["??4Measure@Demo@@QAEAAV01@ABV01@@Z"])
        # Multi-match on alias surfaces matched_aliases on summaries.
        hits = self.view.find("name:Hit")
        self.assertTrue(hits["ambiguous"])
        by_rva = {m["rva"]: m for m in hits["matches"]}
        self.assertEqual({a["name"] for a in by_rva["0x00000123"]["matched_aliases"]},
                         {self.alias, "?Hit@Alias@Demo@@QAEXH@Z"})
        self.assertEqual([a["name"] for a in by_rva["0x00000200"]["matched_aliases"]],
                         ["?Hit@Other@Demo@@QAEXXZ"])

    def test_directional_relations_vtables_and_multi_evidence_where(self):
        # Add non-overlapping rows: unnamed 0x300 called by 0x123 and calling 0x380,
        # plus a second callee 0x340 of 0x123 and vtable entries.
        rows = {
            0x300: dict(role="owned", object="a", size=32, name="", accepted_names=[]),
            0x340: dict(role="owned", object="b", size=48, name="?Helper@Demo@@YAXXZ", accepted_names=[]),
            0x380: dict(role="owned", object="a", size=16, name="?Leaf@Demo@@YAXXZ", accepted_names=[]),
        }
        index.insert_rows(self.db, rows, {"a": self.first, "b": self.second}, {}, {}, {})
        self.db.executescript("""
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
        ref_stats = dict(call_coverage="partial (linear near32 calls to exact code entries)",
                         slot_coverage="partial (listed tables, retail pointers to exact code entries)",
                         decoder="test", decoded_rows=6, partial_rows=0, indirect_calls=1)
        self.db.execute("INSERT INTO ref_meta VALUES (?)", (json.dumps(ref_stats),))
        self.db.executemany(
            "INSERT INTO ref_code VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(rva, "", "owned", self.first, None, None, 0, "decoded", 10, 10, 1 if rva == 0x123 else 0, 0, 0)
             for rva in (0x123, 0x124, 0x125, 0x300, 0x340, 0x380)])
        # 0x123 calls 0x300 twice and 0x340 once; 0x300 calls 0x380; 0x340 calls 0x125.
        self.db.executemany(
            "INSERT INTO ref_call VALUES (?,?,?)",
            [(0x1250, 0x123, 0x300), (0x1258, 0x123, 0x300), (0x1260, 0x123, 0x340),
             (0x3010, 0x300, 0x380), (0x3410, 0x340, 0x125)])
        bindings = [dict(symbol="??_7Measure@Demo@@6B@", rva="0x00002000", slots=2,
                         candidates=1, uncertain_from=1)]
        self.db.execute("INSERT INTO ref_vtable VALUES (?,?,?)", (0x2000, 0, json.dumps(bindings)))
        self.db.executemany("INSERT INTO ref_vtable_key VALUES (?,?)",
                            [("demo::measure", 0x2000), ("measure", 0x2000), ("??_7measure@demo@@6b@", 0x2000)])
        self.db.executemany("INSERT INTO ref_slot VALUES (?,?,?,?)",
                            [(0x123, 0x2000, 0, json.dumps([0x123])),
                             (0x300, 0x2000, 1, json.dumps([None]))])
        self.view.meta["references"] = ref_stats
        view = navigate.Search(self.db, self.view.meta, prepared=False)

        # Directional correctness: callers vs callees + dedup of repeated call sites.
        callers = view.find("callers:0x300")
        self.assertEqual(callers["relation"], "callers")
        self.assertEqual(callers["function"]["rva"], "0x00000123")
        self.assertEqual(callers["call_sites"], ["0x00001250", "0x00001258"])
        self.assertFalse(callers["ambiguous"])
        callees = view.find("callees:0x123", limit=1)
        self.assertTrue(callees["ambiguous"] and callees["truncated"])
        self.assertEqual([m["rva"] for m in callees["matches"]], ["0x00000300"])
        self.assertEqual(callees["anchor"]["indirect_calls"], 1)
        # Interior RVA anchor resolves to covering row with offset; overlap refuses to guess.
        interior = view.find("callers:0x304")
        self.assertEqual(interior["anchor"]["rva"], "0x00000300")
        self.assertEqual(interior["anchor"]["offset"], 4)
        self.assertEqual(interior["function"]["rva"], "0x00000123")
        overlap = view.find("callers:0x124")
        self.assertTrue(overlap["anchor_ambiguous"] and overlap["ambiguous"])
        self.assertEqual([m["rva"] for m in overlap["anchor_matches"]], ["0x00000124", "0x00000123"])
        # Ambiguous name anchor refuses to guess.
        amb = view.find("callers:Measure::Read")
        self.assertTrue(amb["anchor_ambiguous"] and amb["ambiguous"])
        self.assertEqual(len(amb["anchor_matches"]), 2)
        self.assertEqual(amb["matches"], [])

        # Vtable lookup by qualified class suffix + open-extent slot ambiguity.
        vt_all = view.find("vtable:Measure")
        self.assertEqual(vt_all["vtable"]["vtable_rva"], "0x00002000")
        self.assertEqual([s["slot"] for s in vt_all["slots"]], [0, 1])
        self.assertFalse(vt_all["slots"][0]["open_extent"])
        self.assertTrue(vt_all["slots"][1]["open_extent"] and vt_all["slots"][1]["slot_ambiguous"])
        slot0 = view.find("vtable:Demo::Measure@0")
        self.assertEqual(slot0["function"]["rva"], "0x00000123")
        self.assertFalse(slot0["ambiguous"])
        self.assertEqual(view.find("vtable:??_7Measure@Demo@@6B@"), vt_all)
        self.assertEqual(view.find("vtable:??_7Measure@Demo@@6B@@0"), slot0)
        with self.assertRaisesRegex(ValueError, "vtable slot"):
            view.find("vtable:??_7Measure@Demo@@6B@@bad")
        slot1 = view.find("vtable:0x2000@1")
        self.assertEqual(slot1["function"]["rva"], "0x00000300")
        self.assertTrue(slot1["vtable_ambiguous"] and slot1["ambiguous"])

        # Multi-evidence intersection finds unnamed 0x300 in a single query.
        sandwich = view.find("callees:Demo::Measure::Step callers:0x380 named:no size:16..64")
        self.assertEqual(sandwich["function"]["rva"], "0x00000300")
        self.assertFalse(sandwich["ambiguous"])
        # Overload disambiguation by TU in one query.
        disamb = view.find("name:Measure::Read tu:a/Measure.cpp")
        self.assertEqual(disamb["function"]["rva"], "0x00000124")
        # Open-extent vtable clause flags uncertainty in where:.
        vt_where = view.find("where:vtable:Measure@1 callees:0x123")
        self.assertEqual(vt_where["function"]["rva"], "0x00000300")
        self.assertTrue(vt_where["vtable_ambiguous"])
        # Zero Hour worklist clause preserves hint_only provenance.
        zh_where = view.find("where:zh:Old::Step role:owned")
        self.assertEqual(zh_where["function"]["rva"], "0x00000123")
        self.assertTrue(zh_where["hint_only"])
        # Ambiguous clause or driverless where fails closed.
        amb_where = view.find("where:callers:Measure::Read tu:a/Measure.cpp")
        self.assertTrue(amb_where["clause_ambiguous"] and amb_where["ambiguous"])
        amb_tu = view.find("where:name:Read tu:Measure.cpp")
        self.assertTrue(amb_tu["clause_ambiguous"] and amb_tu["path_ambiguous"])
        with self.assertRaisesRegex(ValueError, "indexed clause"):
            view.find("where:size:10..50")
        with self.assertRaisesRegex(ValueError, "invalid where clause"):
            view.find("where:bogus:1")

        # Verify every new query stays 100% indexed (no SCAN, no LIKE).
        statements = []
        self.db.set_trace_callback(statements.append)
        try:
            for q in ("callers:0x300", "callees:0x123", "vtable:Measure", "vtable:Measure@0",
                      "callees:0x123 callers:0x380 named:no size:16..64",
                      "name:Read tu:a/Measure.cpp", "where:vtable:Measure role:owned",
                      "where:zh:Old::* role:owned", "where:symbol:?Read@* tu:b/Measure.cpp"):
                view.find(q, 2)
        finally:
            self.db.set_trace_callback(None)
        self.assertTrue(statements)
        for sql in statements:
            with self.subTest(sql=sql):
                plan = [r[3] for r in self.db.execute("EXPLAIN QUERY PLAN " + sql)]
                self.assertFalse(any(step.startswith("SCAN ") for step in plan), plan)
                self.assertNotIn(" LIKE ", sql.upper())

        # Legacy index without ref_vtable_key fails closed on vtable:.
        self.db.execute("DROP TABLE ref_vtable_key")
        legacy = navigate.Search(self.db, self.view.meta, prepared=False)
        with self.assertRaisesRegex(ValueError, "rerun build"):
            legacy.find("vtable:Measure")

    def test_resident_lookups_use_index_searches(self):
        statements = []
        self.db.set_trace_callback(statements.append)
        try:
            for query in ("symbol:?Read@*", "name:read", "tu:meas*", "includers:core/Measure.h",
                          "decl:measure::*", "zh:Step", "context:0x123", "context:0x125",
                          "context:0x126", "context:0x12e", "context:0x12f"):
                self.view.find(query, 1)
        finally:
            self.db.set_trace_callback(None)
        self.assertTrue(statements)
        for sql in statements:
            with self.subTest(sql=sql):
                plan = [r[3] for r in self.db.execute("EXPLAIN QUERY PLAN " + sql)]
                self.assertFalse(any(step.startswith("SCAN ") for step in plan), plan)
                self.assertNotIn(" LIKE ", sql.upper())


class VerifiedCoverage(unittest.TestCase):
    def test_verified_needs_nonempty_exact_proof_coverage(self):
        path, rev, checker = "src/File.cpp", "a" * 40, "f" * 64
        rows = {"0x123": ["MATCH", 100], "0x124": ["MATCH", 100]}

        def bind(owned_rows, proven, verified=True, gates=()):
            unit = dict(rows=owned_rows, proven=proven, verified=verified, error=False, gate_sha256=list(gates))
            snapshot = dict(schema=1, sha=rev, checker=checker, tus={path: unit})
            owned = {int(rva, 16): path for rva in owned_rows}
            with patch.object(index, "authoritative_units", return_value=[path]), \
                    patch.object(index, "load", return_value=snapshot):
                return index.bind_measurements(None, rev, "state", checker, owned)

        for addresses, proof in (({}, []), (rows, []), (rows, ["0x123"])):
            with self.assertRaisesRegex(ValueError, "contradictory object"):
                bind(addresses, proof)
        with self.assertRaisesRegex(ValueError, "contradictory object"):
            bind(rows, list(rows), gates=[checker])
        self.assertEqual(bind({}, [], verified=False), {})
        self.assertEqual(bind(rows, ["0x123"], verified=False)[0x124], ("MATCH", 100, False, False))
        self.assertEqual(bind(rows, list(rows))[0x124], ("MATCH", 100, True, True))


if __name__ == "__main__":
    unittest.main()
