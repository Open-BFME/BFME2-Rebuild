"""Offline tests for the opt-in resident baseline comparison (no compiler, Wine, Docker or network).

The row and blocker reduction is the real ci/managed-check/compare.py of this checkout.
Run: python -m unittest discover -s tools/local_check -p "test_focus*.py" -v
"""
import ast
from contextlib import redirect_stdout
import copy
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import focus
import focus_session
from test_focus import BATCH_SOURCE, HEADER, TU, SessionFixture

SHA = "a" * 40
IDENTITY = {"pin": SHA, "tu": TU, "source_sha256": "0" * 64, "checker": "checker",
            "compiler_contract": "e" * 64, "reducer": "r" * 64}


def load_compare():
    saved = list(sys.path)
    try:
        return focus.precheck.ci_modules()[1]
    finally:
        sys.path[:] = saved


COMPARE = load_compare()


def make_unit(tu=TU, *, rows=None, expected=None, gates=None, verification_blockers=None,
              rejected_extras=None, accepted_extras=None, object_verified=True, error=None):
    unit = {
        "tu": tu,
        "rows": rows if rows is not None else [
            dict(rva="0x10", role="owned", status="PARTIAL", pct=80.0, credited=False, symbol="f1"),
            dict(rva="0x20", role="owned", status="MATCH", pct=100.0, credited=True, proof="proven", symbol="f2"),
            dict(rva="0x40", role="owned", status="MATCH", pct=100.0, credited=True, proof="proven", symbol="f4"),
        ],
        "expected": expected if expected is not None else [
            dict(rva="0x30", role="comdat", status="MATCH", symbol="c1")],
        "gates": gates if gates is not None else [],
        "verification_blockers": verification_blockers if verification_blockers is not None else [],
        "accepted_extras": accepted_extras if accepted_extras is not None else [],
        "rejected_extras": rejected_extras if rejected_extras is not None else [],
        "object_verified": object_verified,
    }
    if error is not None:
        unit["error"] = error
    return unit


def snapshot(unit=None, **identity):
    return focus.baseline_snapshot(TU, unit or make_unit(), identity=dict(IDENTITY, **identity),
                                   compare_module=COMPARE)


def compare(baseline, unit, targets=(0x10,), **options):
    return focus.compare_against_baseline(TU, baseline, unit, rev=SHA, baseline_cached=True, targets=targets,
                                          compare_module=COMPARE, **options)


def keys(value):
    if isinstance(value, dict):
        return set(value) | {key for item in value.values() for key in keys(item)}
    if isinstance(value, list):
        return {key for item in value for key in keys(item)}
    return set()


def row(unit, rva):
    return next(item for item in unit["rows"] if item["rva"] == rva)


class ComparisonTests(unittest.TestCase):
    def test_identical_unit_is_clean_and_grants_nothing(self):
        result = compare(snapshot(), make_unit())
        self.assertEqual((result["status"], result["provisional"], result["grants_credit"]),
                         ("provisional_clean", True, False))
        self.assertEqual(result["changed_rows"], [])
        self.assertEqual(result["unrequested_regressions"], [])
        self.assertFalse({"credited", "proof", "proofs"} & keys(result))
        self.assertEqual(result["baseline_identity"], IDENTITY)
        self.assertEqual(result["unit_health"]["baseline"], result["unit_health"]["current"])
        json.dumps(result, allow_nan=False)

    def test_sibling_regression_is_reported_even_when_every_requested_row_is_unchanged(self):
        current = make_unit()
        row(current, "0x40").update(status="PARTIAL", pct=90.0, credited=False, proof=None)
        result = compare(snapshot(), current, targets=(0x10, 0x20))
        self.assertEqual(result["status"], "provisional_regression")
        self.assertEqual(result["unrequested_regressions"], [
            {"rva": "0x00000040", "kind": "owned", "before": "MATCH", "after": "PARTIAL", "change": "lost_match",
             "requested": False}])
        self.assertEqual((result["counts"]["lost_credit"], result["counts"]["unrequested_regressions"]), (1, 1))
        self.assertIn("lost MATCH", "\n".join(result["new_issues"]))
        self.assertEqual(result["unit_health"]["current"]["owned_match"], 1)

    def test_requested_gain_does_not_hide_lost_proof_order_extras_or_verification(self):
        base = make_unit(rejected_extras=[{"symbol": "preexisting_extra", "classification": "extra_rejected"}])
        current = make_unit(
            verification_blockers=["compiled owned function order differs from retail RVA order"],
            rejected_extras=[{"symbol": "preexisting_extra", "classification": "extra_rejected"},
                             {"symbol": "new_extra_fn", "classification": "extra_rejected"}],
            object_verified=False)
        row(current, "0x10").update(status="MATCH", pct=100.0, credited=True, proof="proven")
        row(current, "0x20").update(proof="unproven")
        result = compare(snapshot(base), current)
        self.assertEqual(result["status"], "provisional_regression")
        self.assertEqual(result["counts"]["provisional_gained"], 1)
        self.assertEqual((result["counts"]["lost_proof"], result["counts"]["lost_verified"]), (1, 1))
        self.assertLessEqual({"owned-order", "unexpected-code", "reference-proof", "verified"},
                             set(result["new_rules"]))
        joined = "\n".join(result["new_issues"])
        self.assertIn("new_extra_fn", joined)
        self.assertNotIn("preexisting_extra", joined)
        self.assertEqual([(r["rva"], r["change"], r["requested"]) for r in result["changed_rows"]],
                         [("0x00000010", "provisional_gain", True), ("0x00000020", "lost_proof", False)])
        self.assertEqual([r["rva"] for r in result["unrequested_regressions"]], ["0x00000020"])

    def test_emitted_rows_are_compared_including_removal_the_reducer_cannot_see(self):
        removed = compare(snapshot(), make_unit(expected=[]))
        self.assertEqual(removed["status"], "provisional_regression")
        self.assertEqual(removed["new_rules"], [])
        self.assertEqual(removed["unrequested_regressions"], [
            {"rva": "0x00000030", "kind": "emitted", "before": "MATCH", "after": "absent", "change": "removed",
             "requested": False}])
        self.assertIn("emitted row removed", "\n".join(removed["new_issues"]))
        lost = compare(snapshot(), make_unit(expected=[dict(rva="0x30", role="comdat", status="PARTIAL",
                                                             symbol="c1")]))
        self.assertIn("emitted-row", lost["new_rules"])
        self.assertEqual(lost["unrequested_regressions"][0]["change"], "lost_match")
        self.assertEqual(lost["unit_health"]["current"]["emitted_match"], 0)

    def test_new_gate_compile_error_and_removed_owned_row(self):
        broken = make_unit(rows=[dict(r, status="COMPILE_ERROR", pct=None, credited=False, proof=None)
                                 for r in make_unit()["rows"][:2]],
                           gates=["header shortcut/banned construct: include/x.h"], object_verified=False,
                           error="compile failed")
        result = compare(snapshot(), broken)
        self.assertEqual(result["counts"]["new_compiler_errors"], 1)
        self.assertEqual(result["counts"]["new_source_gates"], 1)
        self.assertIn("compile", result["new_rules"])
        changes = {r["rva"]: r["change"] for r in result["changed_rows"]}
        self.assertEqual(changes["0x00000040"], "removed")
        self.assertEqual(changes["0x00000010"], "regression")
        self.assertIn("new judge gate", "\n".join(result["new_issues"]))
        self.assertTrue(result["unit_health"]["current"]["compile_error"])

    def test_rva_spelling_does_not_create_phantom_changes(self):
        current = make_unit()
        for item in current["rows"] + current["expected"]:
            item["rva"] = "0x%08X" % int(item["rva"], 16)
        self.assertEqual(compare(snapshot(), current)["status"], "provisional_clean")

    def test_incomplete_or_inconsistent_judge_data_is_refused_on_either_side(self):
        def broken(change):
            unit = make_unit()
            change(unit)
            return unit
        cases = [
            lambda u: u.pop("object_verified"),
            lambda u: u.update(object_verified=1),
            lambda u: u.pop("gates"),
            lambda u: u.update(verification_blockers=[None]),
            lambda u: u.update(rows={}),
            lambda u: u.update(rows=[]),
            lambda u: u.pop("expected"),
            lambda u: u.update(rejected_extras=[{"classification": "extra_rejected"}]),
            lambda u: u.update(accepted_extras=None),
            lambda u: u.update(tu="src/other.cpp"),
            lambda u: u.update(error=""),
            lambda u: u.update(error="compile failed"),
            lambda u: u["rows"][0].pop("status"),
            lambda u: u["rows"][0].update(rva="16"),
            lambda u: u["rows"][0].update(rva="0x123456789"),
            lambda u: u["rows"][0].update(pct=float("nan")),
            lambda u: u["rows"][0].update(pct=True),
            lambda u: u["rows"][0].update(pct=101),
            lambda u: u["rows"][0].update(credited="yes"),
            lambda u: u["rows"][0].update(proof=1),
            lambda u: u["rows"][1].update(rva="0x0010"),
            lambda u: u["expected"].append(dict(u["expected"][0])),
            lambda u: u["expected"].append("0x50"),
        ]
        good = snapshot()
        for number, case in enumerate(cases):
            with self.subTest(case=number):
                with self.assertRaisesRegex(ValueError, "refused: baseline unit"):
                    snapshot(broken(case))
                with self.assertRaisesRegex(ValueError, "refused: current unit"):
                    compare(good, broken(case))

    def test_only_an_unaltered_snapshot_of_this_pin_and_unit_is_compared(self):
        good = snapshot()
        self.assertTrue(focus.baseline_sealed(good))
        tampered = copy.deepcopy(good)
        tampered["indexed"]["rows"]["0x00000010"] = ("MATCH", 100.0)
        other = copy.deepcopy(good)
        other["identity"]["compiler_contract"] = "f" * 64
        unsealed = dict(good)
        unsealed.pop("seal")
        for bad in (tampered, other, unsealed, snapshot(pin="b" * 40), {}):
            self.assertRaisesRegex(ValueError, "not a sealed snapshot", compare, bad, make_unit())
        with self.assertRaisesRegex(ValueError, "identity"):
            focus.baseline_snapshot(TU, make_unit(), identity=dict(IDENTITY, tu="src/x.cpp"), compare_module=COMPARE)
        self.assertEqual(set(good), {"tu", "identity", "indexed", "expected", "select_any_uncertain", "seal"})
        self.assertIsInstance(good["indexed"]["blockers"], frozenset)

    def test_truncation_select_any_and_header_omissions_are_disclosed_and_printable(self):
        rows = [dict(rva="0x%X" % (0x100 + 16 * n), role="owned", status="MATCH", pct=100.0, credited=True,
                     proof="proven", symbol="f%d" % n) for n in range(80)]
        current = make_unit(rows=[dict(r, status="PARTIAL", pct=50.0, credited=False, proof=None) for r in rows],
                            rejected_extras=[{"symbol": "s", "select_any_candidate": {"key": 1}}])
        result = compare(snapshot(make_unit(rows=rows)), current, targets=(0x100,), dirty_paths=[HEADER, TU])
        self.assertTrue(result["changed_rows_truncated"])
        self.assertEqual(len(result["changed_rows"]), focus.MAX_BASELINE_ROWS)
        self.assertEqual(len(result["unrequested_regressions"]), focus.MAX_BASELINE_ROWS)
        self.assertEqual(result["counts"]["unrequested_regressions"], 79)
        self.assertTrue(result["new_issues_truncated"])
        notes = "\n".join(result["omissions"])
        for text in ("Allowlisted dirty headers", "SELECT_ANY candidates", "changed_rows truncated",
                     "unrequested_regressions truncated to 64 of 79", "new_issues truncated"):
            self.assertIn(text, notes)
        output = io.StringIO()
        with redirect_stdout(output):
            focus._print_baseline(result)
        self.assertIn("79 in unrequested rows", output.getvalue())
        self.assertIn("Unrequested owned row 0x00000110", output.getvalue())


class ReducerTests(unittest.TestCase):
    class View:
        def __init__(self, blobs):
            self.blobs = blobs
            self.tree = {path: ("100644", "blob") for path in blobs}

        def read(self, path):
            return self.blobs[path]

    def pinned(self):
        root = focus.precheck.REPO_ROOT / "ci" / "managed-check"
        return {f"ci/managed-check/{name}.py": (root / f"{name}.py").read_bytes()
                for name in focus_session.REDUCER_MODULES}

    def test_reducer_must_equal_the_pinned_blobs_and_leaves_sys_path_unchanged(self):
        before = list(sys.path)
        module, digest = focus_session.load_reducer(self.View(self.pinned()), focus.precheck.REPO_ROOT)
        self.assertIs(module, sys.modules["compare"])
        self.assertRegex(digest, "^[0-9a-f]{64}$")
        self.assertEqual(sys.path, before)
        for name in focus_session.REDUCER_MODULES:
            path = f"ci/managed-check/{name}.py"
            with self.subTest(name=name):
                changed = self.pinned()
                changed[path] += b"\n# edited\n"
                self.assertRaisesRegex(ValueError, "differs from the pinned", focus_session.load_reducer,
                                       self.View(changed), focus.precheck.REPO_ROOT)
                missing = self.pinned()
                del missing[path]
                self.assertRaisesRegex(ValueError, "differs from the pinned", focus_session.load_reducer,
                                       self.View(missing), focus.precheck.REPO_ROOT)
        self.assertRaisesRegex(ValueError, "is not ci/managed-check", focus_session.load_reducer,
                               self.View(self.pinned()), focus.precheck.REPO_ROOT / "tools")


class SessionBaselineTests(SessionFixture):
    source_blob = BATCH_SOURCE

    def setUp(self):
        super().setUp()
        self.dirty_statuses = {}
        self.headers_seen = []
        self.incomplete = None
        self.reducer = self.stack.enter_context(
            patch.object(focus_session, "load_reducer", return_value=(COMPARE, "r" * 64)))
        self.worker = self.session()

    def evaluate(self, job, tu, ledger):
        data = (job / tu).read_bytes()
        pinned = data == self.blobs[tu] and (job / HEADER).read_bytes() == self.blobs[HEADER]
        self.headers_seen.append((job / HEADER).read_bytes())
        self.expected_header = (job / HEADER).read_bytes()
        self.statuses = {} if pinned else self.dirty_statuses
        unit = super().evaluate(job, tu, ledger)
        unit["gates"] = []
        unit["object_verified"] = not unit.get("error") and all(r["status"] == "MATCH" for r in unit["rows"])
        if self.incomplete == ("pinned" if pinned else "dirty"):
            del unit["object_verified"]
        return unit

    def test_dirty_batch_reports_unrequested_regressions_against_one_cached_pinned_baseline(self):
        self.dirty_statuses = {0x40: "PARTIAL"}
        self.source.write_bytes(BATCH_SOURCE + b"// edit")
        request = dict(tu=TU, rvas=["0x10", "0x20"], dirty=True, compare_baseline=True)
        first, second, plain = self.query(request, request, dict(tu=TU, rvas=["0x10", "0x20"], dirty=True))
        self.assertEqual([r["exit_code"] for r in (first, second, plain)], [0, 0, 0], [first, second, plain])
        self.assertEqual(self.seen, [BATCH_SOURCE, BATCH_SOURCE + b"// edit", BATCH_SOURCE + b"// edit",
                                     BATCH_SOURCE + b"// edit"])
        for report, cached in ((first, False), (second, True)):
            block = report["baseline_comparison"]
            self.assertEqual((block["baseline_cached"], block["status"]), (cached, "provisional_regression"))
            self.assertEqual([(r["rva"], r["change"]) for r in block["unrequested_regressions"]],
                             [("0x00000040", "lost_match")])
            self.assertEqual(block["baseline_identity"]["pin"], self.sha)
            self.assertFalse(report["credited"] or report["proof"] or report["hosted_verified"])
            self.assertFalse({"credited", "proof", "proofs"} & keys(block))
        self.assertEqual([t["status"] for t in first["targets"]], ["MATCH", "MATCH"])
        self.assertNotIn("baseline_comparison", plain)
        self.assertEqual((self.job / TU).read_bytes(), BATCH_SOURCE)
        self.assertFalse((self.job / "obj").exists())
        self.reducer.assert_called_once()

    def test_plain_requests_never_load_the_reducer_or_change_the_reply(self):
        plain, explicit = self.query(dict(tu=TU, rva="0x10"), dict(tu=TU, rva="0x10", compare_baseline=False))
        self.assertEqual(plain, explicit)
        self.assertNotIn("baseline_comparison", plain)
        self.reducer.assert_not_called()
        self.assertEqual(self.judge.judge_tu.call_count, 2)

    def test_clean_request_seeds_the_baseline_without_a_second_compile(self):
        self.source.write_bytes(BATCH_SOURCE + b"// edit")
        clean, dirty = self.query(dict(tu=TU, rva="0x10", compare_baseline=True),
                                  dict(tu=TU, rvas=["0x10", "0x40"], dirty=True, compare_baseline=True))
        self.assertEqual(self.seen, [BATCH_SOURCE, BATCH_SOURCE + b"// edit"])
        self.assertEqual((clean["baseline_comparison"]["baseline_cached"], clean["baseline_comparison"]["status"]),
                         (False, "provisional_clean"))
        self.assertTrue(dirty["baseline_comparison"]["baseline_cached"])

    def test_changed_contract_or_altered_snapshot_rejudges_the_pin(self):
        self.source.write_bytes(BATCH_SOURCE + b"// edit")
        request = dict(tu=TU, rva="0x10", dirty=True, compare_baseline=True)
        first, = self.query(request)
        self.judge.compilation_contract.side_effect = lambda flags, env, base: "c" * 64
        changed, = self.query(request)
        self.worker._baselines[TU]["indexed"]["rows"]["0x00000010"] = ("PARTIAL", 0.0)
        altered, = self.query(request)
        reused, = self.query(request)
        self.assertEqual([r["exit_code"] for r in (first, changed, altered, reused)], [0] * 4)
        self.assertEqual([r["baseline_comparison"]["baseline_cached"] for r in (first, changed, altered, reused)],
                         [False, False, False, True])
        self.assertEqual(changed["baseline_comparison"]["baseline_identity"]["compiler_contract"], "c" * 64)
        self.assertEqual(self.judge.judge_tu.call_count, 7)
        self.assertEqual(altered["baseline_comparison"]["status"], "provisional_clean")

    def test_changed_checker_or_reducer_refuses(self):
        request = dict(tu=TU, rva="0x10", compare_baseline=True)
        self.query(request)
        with patch.dict(sys.modules, {"compare": object()}):
            reducer, = self.query(request)
        self.assertIn("REDUCER_CHANGED", reducer["error"])
        self.judge.checker_hash.return_value = "other"
        checker, = self.query(request)
        self.assertIn("CHECKER_CHANGED", checker["error"])
        self.assertEqual(self.judge.judge_tu.call_count, 1)

    def test_incomplete_data_is_refused_and_never_cached_or_left_in_the_projection(self):
        self.source.write_bytes(BATCH_SOURCE + b"// edit")
        request = dict(tu=TU, rva="0x10", dirty=True, compare_baseline=True)
        self.incomplete = "pinned"
        baseline, = self.query(request)
        self.assertEqual(self.worker._baselines, {})
        self.incomplete = "dirty"
        current, = self.query(request)
        self.incomplete = None
        ok, = self.query(request)
        for report, side in ((baseline, "baseline"), (current, "current")):
            self.assertEqual(report["exit_code"], 2, report)
            self.assertIn(f"refused: {side} unit lacks object_verified", report["error"])
        self.assertEqual(ok["exit_code"], 0, ok)
        self.assertTrue(ok["baseline_comparison"]["baseline_cached"])
        self.assertEqual((self.job / TU).read_bytes(), BATCH_SOURCE)
        self.assertFalse((self.job / "obj").exists() or (self.job.parent / "original").exists())

    def test_header_overlay_baseline_uses_pinned_headers(self):
        self.header.write_bytes(b"overlay\n")
        self.dirty_statuses = {0x20: "WRONG_REFERENCE"}
        report, = self.query(dict(tu=TU, rvas=["0x10", "0x20"], dirty=True, dirty_paths=[HEADER],
                                  compare_baseline=True))
        self.assertEqual(report["exit_code"], 0, report)
        self.assertEqual(self.headers_seen, [b"original\n", b"overlay\n"])
        block = report["baseline_comparison"]
        self.assertIn("Allowlisted dirty headers", "\n".join(block["omissions"]))
        self.assertEqual([(r["rva"], r["requested"]) for r in block["changed_rows"] if r["kind"] == "owned"],
                         [("0x00000020", True)])
        self.assertEqual((self.job / HEADER).read_bytes(), self.blobs[HEADER])

    def test_baselines_are_bounded_in_memory(self):
        with patch.object(focus_session, "MAX_BASELINES", 2):
            for number in range(3):
                self.worker.store_baseline(f"src/{number}.cpp", {"n": number})
        self.assertEqual(list(self.worker._baselines), ["src/1.cpp", "src/2.cpp"])

    def test_human_report_prints_the_comparison(self):
        self.source.write_bytes(BATCH_SOURCE + b"// edit")
        self.dirty_statuses = {0x50: "MISSING"}
        report, = self.query(dict(tu=TU, rva="0x10", dirty=True, compare_baseline=True))
        output = io.StringIO()
        with redirect_stdout(output):
            focus.print_report(report)
        self.assertIn("Unrequested owned row 0x00000050: MATCH -> MISSING (lost_match)", output.getvalue())


class UpstreamReducerContractTests(unittest.TestCase):
    """The pinned reducer and judge provide the fields and signatures the comparison reads."""

    @classmethod
    def setUpClass(cls):
        root = focus.precheck.REPO_ROOT
        cls.compare = ast.parse((root / "ci/managed-check/compare.py").read_text(encoding="utf-8"))
        cls.judge = (root / "tools/judge/bin/judge.py").read_text(encoding="utf-8")
        cls.policy = (root / "tools/judge/emission_policy.py").read_text(encoding="utf-8")

    def test_reducer_signatures(self):
        functions = {node.name: node for node in self.compare.body if isinstance(node, ast.FunctionDef)}
        self.assertEqual(set(focus_session.REDUCER_API) - functions.keys(), set())
        for name, positional, keyword in (("native_blockers", ["outcome"], ["judge", "obj"]),
                                          ("unexpected_symbol_pairs", ["outcome"], ["judge", "obj", "baseline"]),
                                          ("emitted_row_pairs", ["outcome"], ["baseline"]),
                                          ("index", ["table"], []), ("reduction", ["old", "new"], [])):
            args = functions[name].args
            self.assertEqual([a.arg for a in args.args], positional, name)
            self.assertEqual([a.arg for a in args.kwonlyargs], keyword, name)
        imports = {alias.name: node.module for node in self.compare.body if isinstance(node, ast.ImportFrom)
                   for alias in node.names}
        self.assertEqual((imports["digest"], imports["encoded"], imports["GATES"], imports["SYMBOL"]),
                         ("common", "common", "reporting", "reporting"))
        self.assertTrue(callable(focus.precheck.ci_modules))

    def test_judge_unit_fields(self):
        for field in ("res['object_verified']", "res['rows']", "res['expected']", "res['verification_blockers']",
                      "res['accepted_extras']", "res['rejected_extras']", "res['gates']"):
            self.assertIn(field, self.judge)
        self.assertIn("select_any_candidate", self.policy)
        self.assertIn("extra_discarded_select_any", self.policy)


if __name__ == "__main__":
    unittest.main()
