"""PR-7b: one prehashed multiset gate transport, all-row PARTIAL regressions, the exact single-pass compact select-any
join, mandatory versus droppable transport, the fail-closed rollout and the 7,900-byte summary."""
import ast
import copy
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
CHECK = ROOT / "ci" / "managed-check"
STATE = ROOT / "ci" / "managed-state"
JUDGE = ROOT / "tools" / "judge"
for _path in (Path(__file__).resolve().parent, STATE, JUDGE, ROOT / "ci" / "managed-nt2", CHECK):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import common  # noqa: E402
import compact_extras  # noqa: E402
import compact_matrix  # noqa: E402
import compare  # noqa: E402
import emission_policy as ep  # noqa: E402
import fork_admission  # noqa: E402
import github_io  # noqa: E402
import identity_index  # noqa: E402
import managed_matrix  # noqa: E402
import merge_queue_report as mq_report  # noqa: E402
import provider_state  # noqa: E402
import quality_format  # noqa: E402
import source_constructs  # noqa: E402
import state_evidence  # noqa: E402
import state_snapshot  # noqa: E402
import wide  # noqa: E402
from gateway import projection  # noqa: E402
from reporting import GATES  # noqa: E402
from wide_plan import identity  # noqa: E402

ROLLOUT = {"object_drift_mode": "report", "object_drift_generation": 1}
RUN = {"id": "4242", "attempt": "1"}
BASE, HEAD, TREE = "a" * 40, "b" * 40, "c" * 40
TU = "src/Game/Unit.cpp"


def sha(text):
    return common.digest(text.encode("utf-8"))


def launch_env(extra=None):
    """`env -i` for a child interpreter: PATH only on POSIX (the workflow boundary). Some Windows interpreter
    installs find their standard library only through their environment and registry, so there every BFME_ and
    PYTHONPATH value is removed instead."""
    if os.name == "nt":
        env = {key: value for key, value in os.environ.items()
               if not key.upper().startswith("BFME_") and key.upper() != "PYTHONPATH"}
    else:
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}
    return env | {"PYTHONDONTWRITEBYTECODE": "1"} | (extra or {})


# No script directory, current directory, PYTHONPATH or user site on the child's path (-I where the install allows).
ISOLATED = ["-s", "-P", "-B"] if os.name == "nt" else ["-I", "-B"]


def gates_for(phrase, count, key=("unit", "construct")):
    """The producer's ordinalized gate strings for COUNT identical constructs (no line number in the key)."""
    return source_constructs.gate_strings([(phrase, key)] * count)


def outcome(rows=(), gates=(), *, verified=True, expected=()):
    return {"rows": [dict(row) for row in rows], "gates": list(gates), "object_verified": verified,
            "expected": [dict(row) for row in expected], "verification_blockers": [] if verified else ["x"],
            "rejected_extras": []}


def partial(rva, pct, symbol=None, status="PARTIAL"):
    row = {"rva": hex(rva), "status": status}
    if status == "PARTIAL":
        row["pct"] = pct
    if symbol is not None:
        row["symbol"] = symbol
    if status == "MATCH":
        row.update(credited=True, proof="proven")
    return row


def reduce(old, new, mode="report", scope=frozenset(), trusted=frozenset()):
    return compare.reduction(compare.index(old), compare.index(new), edited_scope=scope, object_drift_mode=mode,
                             trusted_attested_tus=trusted)


def gate_rules(rules):
    return rules & {"annotation", "source-construct", "assembly", "native-source"}


# ------------------------------------------------------------------------------------------------- Item 1: gates
class GateTransportTests(unittest.TestCase):
    def test_every_reporting_phrase_is_a_producer_phrase(self):
        self.assertEqual(len(GATES), 17)
        self.assertEqual(tuple(GATES), source_constructs.GATE_PHRASES)

    def test_label_keeps_category_and_remedy_for_all_17_phrases(self):
        for phrase in GATES:
            with self.subTest(phrase=phrase):
                raw = gates_for(phrase, 1)[0]
                fingerprint = managed_matrix.gate_fingerprint(raw)
                label, digest = fingerprint.rsplit(" ", 1)
                self.assertEqual(digest, sha(raw))
                self.assertIn(phrase, label)
                self.assertEqual(compare.gate_rule(fingerprint), compare.gate_rule(raw))
                self.assertEqual(managed_matrix.canonical_gate(fingerprint), fingerprint)
                self.assertEqual(managed_matrix.canonical_gate(raw), fingerprint)
                # state_evidence re-exports the one shared rule.
                self.assertIs(state_evidence.gate_fingerprint, managed_matrix.gate_fingerprint)

    def test_one_to_two_adds_one_gate_and_moves_keep_it_on_every_route(self):
        for phrase in GATES:
            one, two = gates_for(phrase, 1), gates_for(phrase, 2)
            self.assertEqual(two[0], one[0])
            routes = {
                "narrow": lambda gates: outcome(gates=gates),
                "cached": lambda gates: dict(outcome(), gates=state_evidence.native_record(outcome(gates=gates))["gates"]),
                "wide": lambda gates: wide.sanitize_outcome(outcome(gates=gates), TU, set()),
            }
            for name, build in routes.items():
                with self.subTest(phrase=phrase, route=name):
                    counts, rules, hints = reduce({TU: build(one)}, {TU: build(two)})
                    self.assertEqual(counts["new_source_gates"], 1)
                    self.assertEqual(gate_rules(rules), {compare.gate_rule(one[0])})
                    self.assertIn(GATES[phrase], hints)
                    counts, rules, _ = reduce({TU: build(two)}, {TU: build(two)})
                    self.assertEqual(counts["new_source_gates"], 0)
                    self.assertEqual(gate_rules(rules), set())
            with self.subTest(phrase=phrase, route="cached base, narrow head"):
                base = dict(outcome(), gates=state_evidence.native_record(outcome(gates=one))["gates"])
                counts, _, _ = reduce({TU: base}, {TU: outcome(gates=two)})
                self.assertEqual(counts["new_source_gates"], 1)
            with self.subTest(phrase=phrase, route="group"):
                _, rules, _ = reduce({TU: outcome(gates=one)}, {TU: outcome(gates=two)})
                self.assertTrue(gate_rules(rules) and not gate_rules(rules) & compact_extras.RESOLVED_RULES)
            with self.subTest(phrase=phrase, route="state"):
                measured = [state_snapshot.compact({"binding": {}, "results": [
                    {"tu": TU, "rows": [], "gates": gates, "object_verified": True}]}, {TU})[TU]["gate_sha256"]
                    for gates in (one, two)]
                carried = [state_snapshot.compact({"binding": {}, "results": [
                    state_evidence.native_record(outcome(gates=gates)) | {"tu": TU}]}, {TU}, prehashed=True)[TU][
                    "gate_sha256"] for gates in (one, two)]
                self.assertEqual(measured, carried)
                self.assertEqual(len(measured[1]) - len(measured[0]), 1)
                self.assertTrue(set(measured[0]) < set(measured[1]))
                for digests in carried:
                    self.assertTrue(all(re.fullmatch(r"[0-9a-f]{64}", d) for d in digests))
                    self.assertEqual(digests, sorted(set(digests)))

    def test_a_moved_construct_keeps_its_string(self):
        moved = source_constructs.gate_strings([("shortcut", ("a.cpp", "shortcut", "why", "x"))] * 2)
        self.assertEqual(moved, gates_for("shortcut", 2, ("a.cpp", "shortcut", "why", "x")))

    def test_512_occurrences_pass_and_513_are_refused_before_collapse(self):
        for count in (512, 513):
            gates = [f"shortcut: {i:016x}#1" for i in range(count)]
            raw = outcome(gates=gates)
            routes = (
                ("check_native", lambda: managed_matrix.check_native({"rows": [], "gates": gates, "object_verified": True})),
                ("sanitize_outcome", lambda: wide.sanitize_outcome(raw, TU, set())),
                ("native_record", lambda: state_evidence.native_record(raw)),
                ("compact", lambda: state_snapshot.compact({"binding": {}, "results": [raw | {"tu": TU}]}, {TU})),
                ("compact prehashed", lambda: state_snapshot.compact({"binding": {}, "results": [
                    {"tu": TU, "rows": [], "object_verified": True,
                     "gates": [managed_matrix.gate_fingerprint(g) for g in gates]}]}, {TU}, prehashed=True)),
            )
            for name, call in routes:
                with self.subTest(count=count, route=name):
                    if count == 512:
                        call()
                    else:
                        with self.assertRaisesRegex(ValueError, "512"):
                            call()
        # Identical repeats are also counted before the set: 513 copies of one string are refused.
        with self.assertRaisesRegex(ValueError, "512"):
            managed_matrix.gate_fingerprints(["shortcut: 0000000000000000#1"] * 513)


# --------------------------------------------------------------------------------------- Item 2: PARTIAL facts
class PartialRegressionTests(unittest.TestCase):
    def pair(self, before, after):
        return {TU: outcome(rows=before)}, {TU: outcome(rows=after)}

    def test_integer_tenths_tolerance_and_modes(self):
        for after, finding in ((97.9, False), (97.8, True), (40.0, True), (98.0, False), (99.0, False)):
            old, new = self.pair([partial(0x1000, 98.0, "?f@@YAXXZ")], [partial(0x1000, after, "?f@@YAXXZ")])
            with self.subTest(after=after):
                counts, rules, _ = reduce(old, new, "report")
                self.assertEqual(counts["partial_regressed"], int(finding))
                self.assertNotIn("partial-regression", rules)
                counts, rules, hints = reduce(old, new, "enforce")
                self.assertEqual("partial-regression" in rules, finding)
                if finding:
                    self.assertTrue(any("PARTIAL 98.0%" in hint for hint in hints))

    def test_partial_losses_edited_collateral_and_attested_junk(self):
        for status in ("MISSING", "MISNAMED", "WRONG_REFERENCE", "COMPILE_ERROR"):
            head = partial(0x1000, None, "?f@@YAXXZ", status=status)
            with self.subTest(status=status):
                for scope, edited in ((frozenset({(TU, 0x1000)}), True), (frozenset(), False)):
                    old, new = self.pair([partial(0x1000, 60.0, "?f@@YAXXZ")], [head])
                    findings, _ = compare.partial_regressions(compare.index(old), compare.index(new),
                                                              edited_scope=scope)
                    self.assertEqual([(f["reason"], f["after_status"], f["edited"]) for f in findings],
                                     [("loss", status, edited)])
                    self.assertIn("partial-regression", reduce(old, new, "enforce", scope)[1])
        for pct, allowed in ((24.9, True), (25.0, False)):
            old, new = self.pair([partial(0x1000, pct, "?f@@YAXXZ")], [partial(0x1000, None, status="MISSING")])
            with self.subTest(pct=pct):
                _, rules, _ = reduce(old, new, "enforce", trusted=frozenset({TU}))
                self.assertEqual("partial-regression" in rules, not allowed)
                # An unattested unit never gets the junk allowance.
                self.assertIn("partial-regression", reduce(old, new, "enforce")[1])

    def test_unknown_rva_missing_rows_and_malformed_rows_stop_paired_comparison(self):
        good = [partial(0x1000, 50.0, "?f@@YAXXZ")]
        cases = {
            "UNKNOWN_RVA head": (good, [{"rva": "0x1000", "status": "UNKNOWN_RVA"}]),
            "UNKNOWN_RVA both": ([{"rva": "0x1000", "status": "UNKNOWN_RVA"}], [{"rva": "0x1000", "status": "UNKNOWN_RVA"}]),
            "row only on base": (good, []),
            "row only on head": ([], good),
            "MISMATCH status": (good, [{"rva": "0x1000", "status": "MISMATCH"}]),
            "NaN pct": (good, [partial(0x1000, float("nan"), "?f@@YAXXZ")]),
            "inf pct": (good, [partial(0x1000, float("inf"), "?f@@YAXXZ")]),
            "bool pct": (good, [partial(0x1000, True, "?f@@YAXXZ")]),
            "pct above 100": (good, [partial(0x1000, 100.1, "?f@@YAXXZ")]),
            "pct below 0": (good, [partial(0x1000, -0.1, "?f@@YAXXZ")]),
            "PARTIAL without pct": (good, [{"rva": "0x1000", "status": "PARTIAL", "symbol": "?f@@YAXXZ"}]),
            "repeated numeric row": (good + [partial(0x01000, 50.0)], good + [partial(0x01000, 50.0)]),
        }
        for name, (before, after) in cases.items():
            with self.subTest(case=name):
                with self.assertRaisesRegex(ValueError, "Incomplete paired evidence"):
                    reduce(*self.pair(before, after))
        with self.assertRaisesRegex(ValueError, "Incomplete paired evidence"):
            reduce({TU: outcome(rows=good)}, {})

    def test_legacy_single_revision_callers_keep_their_semantics(self):
        # precheck.py:669 calls reduction(index(prior), index(new)) with its own dropped rows and UNKNOWN_RVA rows.
        for after in ([], [{"rva": "0x1000", "status": "UNKNOWN_RVA"}]):
            old, new = self.pair([partial(0x1000, 50.0, "?f@@YAXXZ")], after)
            counts, rules, _ = compare.reduction(compare.index(old), compare.index(new))
            self.assertNotIn("partial-regression", rules)
            self.assertEqual(counts["partial_regressed"], 1)

    def test_check_row_status_pct_and_symbol_validation(self):
        good = {"rva": "0x1000", "status": "PARTIAL", "pct": 50.0, "symbol_sha256": "e" * 64}
        self.assertTrue(managed_matrix.check_row(good))
        for status in compare.VALID_STATUSES:
            self.assertTrue(managed_matrix.check_row({"rva": "0x1000", "status": status}))
        for bad in ({"status": "MISMATCH"}, {"status": "NONE"}, {"pct": float("nan")}, {"pct": float("inf")},
                    {"pct": True}, {"pct": False}, {"pct": 100.5}, {"pct": -1}, {"pct": "50"},
                    {"symbol_sha256": "E" * 64}, {"symbol_sha256": "e" * 63}, {"symbol_sha256": 5},
                    {"rva": 4096}, {"rva": "4096"}):
            with self.subTest(bad=bad):
                self.assertFalse(managed_matrix.check_row(good | bad))
        self.assertFalse(managed_matrix.check_row({"rva": "0x1000", "status": "MISSING", "symbol_sha256": "e" * 64}))
        self.assertTrue(managed_matrix.check_row({"rva": "0x1000", "status": "MISSING", "symbol_sha256": None}))
        with self.assertRaises(ValueError):
            managed_matrix.check_native({"rows": [good | {"status": "MISMATCH"}], "gates": [], "object_verified": True})

    def test_sibling_re_pair_requires_positive_one_to_one_evidence(self):
        s1, s2, s3 = "?a@@YAXXZ", "?b@@YAXXZ", "?c@@YAXXZ"
        cases = {
            "clean swap": ([partial(0x1000, 90.0, s1), partial(0x1010, 80.0, s2)],
                           [partial(0x1000, 80.0, s2), partial(0x1010, 90.0, s1)], 0),
            "sibling gained MATCH": ([partial(0x1000, 90.0, s1), partial(0x1010, 50.0, s2)],
                                     [partial(0x1000, 50.0, s2), partial(0x1010, None, s1, status="MATCH")], 0),
            "non-sibling drop": ([partial(0x1000, 90.0, s1)], [partial(0x1000, 50.0, s3)], 1),
            "old symbol paired twice": ([partial(0x1000, 90.0, s1), partial(0x1010, 50.0, s2),
                                         partial(0x1020, 40.0, s3)],
                                        [partial(0x1000, 50.0, s2), partial(0x1010, None, s1, status="MATCH"),
                                         partial(0x1020, None, s1, status="MATCH")], 1),
            "sibling that neither swapped nor matched": ([partial(0x1000, 90.0, s1), partial(0x1010, 40.0, s3)],
                                                         [partial(0x1000, 50.0, s2), partial(0x1010, 40.0, s1)], 1),
            "same symbol drop": ([partial(0x1000, 90.0, s1)], [partial(0x1000, 80.0, s1)], 1),
            "legacy symbol absent": ([partial(0x1000, 90.0)], [partial(0x1000, 80.0)], 1),
        }
        for name, (before, after, findings) in cases.items():
            with self.subTest(case=name):
                old, new = {TU: outcome(rows=before)}, {TU: outcome(rows=after)}
                counts, rules, _ = reduce(old, new, "enforce")
                self.assertEqual(counts["partial_regressed"], findings)
                self.assertEqual("partial-regression" in rules, bool(findings))
                # The wide route transports the same facts: PARTIAL symbols and newly matched head symbols only.
                base = wide.sanitize_outcome(old[TU], TU, set())
                head = wide.sanitize_outcome(new[TU], TU, set(), baseline=base)
                self.assertEqual(reduce({TU: base}, {TU: head}, "enforce")[0]["partial_regressed"], findings)

    def test_symbol_sha256_is_carried_hashed_never_raw(self):
        raw = outcome(rows=[partial(0x1000, 50.0, "?secret@@YAXXZ"), partial(0x1010, None, "?m@@YAXXZ", "MATCH")])
        base = wide.sanitize_outcome(raw, TU, set())
        self.assertEqual(base["rows"][0]["symbol_sha256"], sha("?secret@@YAXXZ"))
        self.assertNotIn("symbol_sha256", base["rows"][1])
        self.assertNotIn("?secret@@YAXXZ", json.dumps(base))
        record = state_evidence.native_record(raw)
        self.assertEqual(record["rows"][0]["symbol_sha256"], sha("?secret@@YAXXZ"))
        self.assertNotIn("symbol_sha256", record["rows"][1])
        state_evidence.validate_native(record, {"status": "compiled"})
        for bad in ("E" * 64, 7, "e" * 65):
            broken = copy.deepcopy(record)
            broken["rows"][0]["symbol_sha256"] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                state_evidence.validate_native(broken, {"status": "compiled"})
        # Single-side state rows carry it on PARTIAL rows only.
        broken = copy.deepcopy(record)
        broken["rows"][1]["symbol_sha256"] = "e" * 64
        with self.assertRaises(ValueError):
            state_evidence.validate_native(broken, {"status": "compiled"})
        self.assertIn("symbol_sha256", compact_matrix.ROWS)

    def test_rules_are_registered_and_published(self):
        for rule in ("partial-regression", "object-drift"):
            self.assertIn(rule, quality_format.RULES)
        clean = projection({"kind": "regression", "codes": ["partial-regression"], "gains": 0, "judged": 1,
                            "lost_count": 0, "verified_count": 0, "progress": None}, set())
        self.assertEqual(clean["rules"], ["partial-regression"])

    def test_transported_partial_facts_must_equal_the_complete_reduction(self):
        old, new = {TU: outcome(rows=[partial(0x1000, 90.0, "?f@@YAXXZ")])}, {TU: outcome(rows=[partial(0x1000, 50.0, "?f@@YAXXZ")])}
        findings, _ = compare.partial_regressions(compare.index(old), compare.index(new), edited_scope=frozenset())
        head = dict(new[TU], partial_regressed=[["0x00001000", "drop", 900, "PARTIAL", 500]])
        compare.verify_transported_partials({TU: head}, findings)
        for forged in ([], [["0x00001000", "drop", 900, "PARTIAL", 510]]):
            with self.subTest(forged=forged), self.assertRaises(ValueError):
                compare.verify_transported_partials({TU: dict(head, partial_regressed=forged)}, findings)


# ------------------------------------------------------------------------------- Item 3: compact select-any pass
WHY = "retail duplicate WRONG_RELOCATION: discarded copy"


def provider_key(owner, rva, symbol, link):
    return {"object": owner, "owner": owner, "link_index": link, "rva": rva, "symbol": symbol}


def judge_result(tu, *, provides=(), consumes=(), plain=(), other=()):
    """A judge-shaped, pre-resolution result. provides/consumes hold (owner, rva, symbol, link_index)."""
    rejected = [{"symbol": c[2], "section": 3, "comdat_selection": 2, "referenced_by_kept": False,
                 "classification": "extra_rejected", "why": WHY, "select_any_candidate": provider_key(*c)}
                for c in consumes]
    rejected += [{"symbol": s, "section": 4, "comdat_selection": 2, "referenced_by_kept": True,
                  "classification": "extra_rejected", "why": "no retail identity"} for s in plain]
    blockers = set(other) | ({ep.extra_blocker(rejected)} if rejected else set())
    verified = not blockers
    return {"tu": tu, "rows": [], "expected": [], "gates": [], "verification_blockers": sorted(blockers),
            "object_verified": verified, "rejected_extras": rejected, "accepted_extras": [],
            "unexpected_symbols": [r["symbol"] for r in rejected],
            "source_completeness": {"object_verified": verified},
            "select_any_providers": [provider_key(*p) for p in provides]}


def compact_record(result):
    return {"object_verified": bool(result["object_verified"]), "blockers": compare.native_blockers(result),
            "select_any_facts": compare.select_any_facts(result)}


X = ("OP", 0x2000, "?shared@@YAHXZ")
Y = ("OB", 0x3000, "?other@@YAHXZ")


class CompactExtrasParityTests(unittest.TestCase):
    def parity(self, results, saved=()):
        saved = sorted(saved)
        judged = copy.deepcopy(results)
        ep.resolve_batch_extras(judged, [(tu, provider_key(o, r, s, l)) for tu, o, r, s, l in saved])
        tables = {tu: compact_record(result) for tu, result in results.items()}
        resolved = compact_extras.resolve_compact_extras(tables, saved)
        self.assertEqual(tables, {tu: compact_record(result) for tu, result in results.items()}, "input changed")
        for tu in results:
            expected = {f[1] for f in compare.native_blockers(judged[tu]) if f[0] == "unexpected-code"}
            self.assertEqual(resolved[tu]["object_verified"], judged[tu]["object_verified"], tu)
            self.assertEqual({f[1] for f in resolved[tu]["blockers"] if f[0] == "unexpected-code"}, expected, tu)
        return {tu: judged[tu]["object_verified"] for tu in results}

    def test_unique_provider_then_earlier_link_index(self):
        consumer = ("src/C.cpp", dict(consumes=[(*X, 2)]))
        cases = (
            ("providers {1}", {"src/P1.cpp": dict(provides=[(*X, 1)])}, True),
            ("providers {1,3}", {"src/P1.cpp": dict(provides=[(*X, 1)]), "src/P3.cpp": dict(provides=[(*X, 3)])}, False),
            ("providers {3}", {"src/P3.cpp": dict(provides=[(*X, 3)])}, False),
            ("unverified provider", {"src/P1.cpp": dict(provides=[(*X, 1)], other=["compile error: x"])}, False),
            ("no provider", {}, False),
        )
        for name, providers, verified in cases:
            with self.subTest(case=name):
                results = {tu: judge_result(tu, **spec) for tu, spec in providers.items()}
                results[consumer[0]] = judge_result(consumer[0], **consumer[1])
                self.assertEqual(self.parity(results)[consumer[0]], verified)
        # A saved provider and a measured one at link 3 are still two matches for a link-2 consumer.
        results = {"src/C.cpp": judge_result("src/C.cpp", consumes=[(*X, 2)]),
                   "src/P3.cpp": judge_result("src/P3.cpp", provides=[(*X, 3)])}
        self.assertFalse(self.parity(results, [("src/S1.cpp", *X, 1)])["src/C.cpp"])
        del results["src/P3.cpp"]
        self.assertTrue(self.parity(results, [("src/S1.cpp", *X, 1)])["src/C.cpp"])

    def test_chains_resolve_one_level_in_both_directions(self):
        forward = {"src/A.cpp": judge_result("src/A.cpp", provides=[(*X, 1)]),
                   "src/B.cpp": judge_result("src/B.cpp", consumes=[(*X, 2)], provides=[(*Y, 2)]),
                   "src/C.cpp": judge_result("src/C.cpp", consumes=[(*Y, 3)])}
        self.assertEqual(self.parity(forward), {"src/A.cpp": True, "src/B.cpp": True, "src/C.cpp": False})
        backward = {"src/C.cpp": judge_result("src/C.cpp", provides=[(*Y, 1)]),
                    "src/B.cpp": judge_result("src/B.cpp", consumes=[(*Y, 2)], provides=[(*X, 2)]),
                    "src/A.cpp": judge_result("src/A.cpp", consumes=[(*X, 3)])}
        self.assertEqual(self.parity(backward), {"src/A.cpp": False, "src/B.cpp": True, "src/C.cpp": True})

    def test_measured_set_overrides_saved_witnesses(self):
        results = {"src/P.cpp": judge_result("src/P.cpp", provides=[(*X, 1)], other=["compile error: x"]),
                   "src/C.cpp": judge_result("src/C.cpp", consumes=[(*X, 2)])}
        self.assertFalse(self.parity(results, [("src/P.cpp", *X, 1)])["src/C.cpp"])
        # Casefolded: a saved witness never stands in for a measured unit of the same case-insensitive path.
        tables = {tu: compact_record(result) for tu, result in results.items()}
        resolved = compact_extras.resolve_compact_extras(tables, [("src/p.CPP", *X, 1)])
        self.assertFalse(resolved["src/C.cpp"]["object_verified"])

    def test_only_resolved_blockers_are_stripped(self):
        results = {"src/P.cpp": judge_result("src/P.cpp", provides=[(*X, 1)]),
                   "src/C.cpp": judge_result("src/C.cpp", consumes=[(*X, 2)], plain=["?plain@@YAXXZ"]),
                   "src/D.cpp": judge_result("src/D.cpp", consumes=[(*X, 3)], other=["compile error: d"])}
        verdicts = self.parity(results)
        self.assertEqual(verdicts, {"src/P.cpp": True, "src/C.cpp": False, "src/D.cpp": False})
        tables = {tu: compact_record(result) for tu, result in results.items()}
        resolved = compact_extras.resolve_compact_extras(tables)
        self.assertEqual([f for f in resolved["src/C.cpp"]["blockers"] if f[0] == "unexpected-code"],
                         [["unexpected-code", common.digest(common.encoded("?plain@@YAXXZ"))]])

    def scenario(self):
        return {f"src/U{i}.cpp": judge_result(f"src/U{i}.cpp", **spec) for i, spec in enumerate((
            dict(provides=[(*X, 1)]), dict(consumes=[(*X, 2)]), dict(consumes=[(*X, 3)], provides=[(*Y, 3)]),
            dict(consumes=[(*Y, 4)]), dict(provides=[(*Y, 5)]), dict(consumes=[(*Y, 6)]), dict(),
            dict(plain=["?plain@@YAXXZ"]), ))}

    def test_shard_partition_order_and_cache_invariance(self):
        results = self.scenario()
        expected = self.parity(results)
        records = {tu: compact_record(result) for tu, result in results.items()}
        for size in (1, 2, 8):
            for seed in range(4):
                with self.subTest(size=size, seed=seed):
                    names = sorted(records)
                    random.Random(seed).shuffle(names)
                    shards = [names[i:i + size] for i in range(0, len(names), size)]
                    random.Random(seed + 7).shuffle(shards)
                    joined = {}
                    for shard in shards:
                        joined.update({tu: json.loads(json.dumps(records[tu])) for tu in shard})
                    resolved = compact_extras.resolve_compact_extras(joined)
                    self.assertEqual({tu: r["object_verified"] for tu, r in resolved.items()}, expected)
        # A chunk-local pass would not be shard-invariant: U1 alone never sees its provider.
        alone = {"src/U1.cpp": copy.deepcopy(results["src/U1.cpp"])}
        ep.resolve_batch_extras(alone)
        self.assertFalse(alone["src/U1.cpp"]["object_verified"])
        self.assertTrue(expected["src/U1.cpp"])
        # A warm base cache serves the same pre-resolution outcome, so the same facts.
        warm = json.loads(json.dumps(results))
        self.assertEqual({tu: compact_record(r) for tu, r in warm.items()}, records)

    def test_single_pass_never_promotes_a_newly_verified_provider(self):
        results = self.scenario()
        resolved = compact_extras.resolve_compact_extras({tu: compact_record(r) for tu, r in results.items()})
        self.assertTrue(resolved["src/U2.cpp"]["object_verified"])
        self.assertFalse(resolved["src/U3.cpp"]["object_verified"])

    def test_facts_are_validated(self):
        facts = compare.select_any_facts(judge_result("src/C.cpp", consumes=[(*X, 2)]))
        compact_extras.check_select_any_facts(facts)
        for change in ({"verified": True}, {"rejected_extras": 0}, {"has_non_extra_blockers": True},
                       {"candidates": facts["candidates"] * 2}, {"providers": [["OP", 0, "x", 1]]},
                       {"independent_blockers": {"count": 1, "sha256": "e" * 64}}, {"extra": 1}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                compact_extras.check_select_any_facts(facts | change)
        record = compact_record(judge_result("src/C.cpp", consumes=[(*X, 2)]))
        record["blockers"] = []
        with self.assertRaisesRegex(ValueError, "candidate"):
            compact_extras.resolve_compact_extras({"src/C.cpp": record})

    def test_real_judge_outputs_resolve_identically(self):
        from test_comdat_pairing import build_coff_obj, load_judge_module, make_pe_layout, make_row, run_judge_case
        with tempfile.TemporaryDirectory(prefix="bfme-pr7b-judge-") as tmp:
            tmp = Path(tmp)
            judge = load_judge_module(tmp, "tools")
            a, b, key = "src/a.cpp", "src/b.cpp", "_shared"
            rows = [make_row(0x1000, 1, "owned", key, "first"), make_row(0x1010, 1, "owned", "_other", "second")]
            pe = make_pe_layout(0x1000, [(0x1000, b"\xc3"), (0x1010, b"\xc3")])
            for order, expected in (("1", True), ("3", False)):
                objects = [dict(tu=a, object_id="first", link_index=order), dict(tu=b, object_id="second", link_index="2")]
                results, objs = {}, {}
                for path, oid, addr, specs in ((a, "first", 0x1000, [dict(symbol=key, data=b"\xc3", selection=2)]),
                                               (b, "second", 0x1010, [dict(symbol="_other", data=b"\xc3", selection=1),
                                                                      dict(symbol=key, data=b"\x90\xc3", selection=2)])):
                    results[path], objs[path] = run_judge_case(judge, tmp, tu=path, object_id=oid, rows=rows,
                                                               pe_bytes=pe, obj_bytes=build_coff_obj(specs),
                                                               objects=objects,
                                                               source_text=f"// FUNCTION: BFME2 0x{addr:08X}\n")
                with self.subTest(order=order):
                    tables = {path: {"object_verified": r["object_verified"],
                                     "blockers": compare.native_blockers(r, judge=judge, obj=objs[path]),
                                     "select_any_facts": compare.select_any_facts(r, judge=judge, obj=objs[path])}
                              for path, r in results.items()}
                    judged = copy.deepcopy(results)
                    judge.resolve_batch_extras(judged)
                    resolved = compact_extras.resolve_compact_extras(tables)
                    self.assertEqual(judged[b]["object_verified"], expected)
                    self.assertEqual({p: r["object_verified"] for p, r in resolved.items()},
                                     {p: r["object_verified"] for p, r in judged.items()})


class WitnessArtifactTests(unittest.TestCase):
    def test_empty_versus_missing_and_tampered_witnesses(self):
        with tempfile.TemporaryDirectory() as tmp:
            binding = compact_extras.write_witnesses(tmp, BASE, [])
            self.assertEqual(binding["count"], 0)
            self.assertEqual(compact_extras.load_witnesses(tmp, binding, base=BASE), [])
            for bad in (None, {}, binding | {"count": 1}, binding | {"sha256": "0" * 64}, binding | {"bytes": 1},
                        binding | {"path": "../" + compact_extras.WITNESS_FILE}):
                with self.subTest(binding=bad), self.assertRaises(ValueError):
                    compact_extras.load_witnesses(tmp, bad, base=BASE)
            with self.assertRaises(ValueError):
                compact_extras.load_witnesses(tmp, binding, base=HEAD)
            (Path(tmp) / compact_extras.WITNESS_FILE).unlink()
            with self.assertRaisesRegex(ValueError, "missing"):
                compact_extras.load_witnesses(tmp, binding, base=BASE)

    def test_large_witness_file_stays_outside_the_manifest(self):
        rows = sorted(("src/unk/O%08X.cpp" % i, "O%08X" % i, 0x1000 + i, "?" + "x" * 900 + "@@YAXXZ%d" % i, i)
                      for i in range(3000))
        with tempfile.TemporaryDirectory() as tmp:
            binding = compact_extras.write_witnesses(tmp, BASE, rows)
            self.assertGreater(binding["bytes"], 2 * 1024**2)
            self.assertLess(len(common.encoded(binding)), 256)
            self.assertEqual(compact_extras.load_witnesses(tmp, binding, base=BASE), [tuple(r) for r in rows])
            self.assertEqual(compare.saved_witnesses(Path(tmp), {"select_any_witnesses": binding, "base": BASE}),
                             [tuple(r) for r in rows])
            self.assertIsNone(compare.saved_witnesses(Path(tmp), {"base": BASE}))

    def test_pre_resolution_verifies_the_judge_seal_first(self):
        document = {"objects": [{"object_id": "OP", "tu": "src/P.cpp", "link_index": "4"}],
                    "rows": [{"rva": "0x00002000", "name": X[2], "accepted_names": [X[2]], "object": "OP",
                              "role": "owned"}]}
        git = SimpleNamespace(run=lambda *args: SimpleNamespace(stdout=json.dumps(document).encode()))
        with patch.object(provider_state, "verify_bundle", side_effect=AssertionError("must not run")):
            self.assertEqual(provider_state.pre_resolve_witnesses(git, BASE, {}), [])
            self.assertEqual(provider_state.pre_resolve_witnesses(git, BASE, None), [])
        calls = []
        real = provider_state.verify_bundle
        with patch.object(provider_state, "verify_bundle", side_effect=lambda root: calls.append(root) or real(root)):
            rows = provider_state.pre_resolve_witnesses(git, BASE, {"src/P.cpp": [0x2000]})
        self.assertEqual(calls, [provider_state.JUDGE])
        self.assertEqual(rows, [["src/P.cpp", "OP", 0x2000, X[2], 4]])
        compact_extras.check_witness_rows(rows)
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp)
            shutil.copy(provider_state.JUDGE / "bundle.sha256", bad / "bundle.sha256")
            with self.assertRaises(ValueError):
                provider_state.verify_bundle(bad)

    def test_intake_binds_witnesses_and_rollout_before_the_plan_hash(self):
        import intake
        from test_merge_queue import commit_queue, make_repo, run_git
        files = {"include/Foo.h": "#define VALUE 1\n", "src/A.cpp": '#include "Foo.h"\nint a() { return VALUE; }\n',
                 "expected/A.cpp.json": "{}\n"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work, remote, base = make_repo(root, files)
            head = commit_queue(work, remote, {"include/Foo.h": "#define VALUE 2\n"})
            receive = root / "receive"
            receive.mkdir()
            run_git(root, "clone", "-q", "--bare", str(remote), str(receive / "source.git"))
            common.write(receive / "event.json", {"base": base, "head": head, "number": 42, "login": "test",
                                                  "uid": 1, "approved": True, "drift_policy": "ordinary",
                                                  "cleanup_class": "none"})
            env = {"GITHUB_OUTPUT": str(root / "output"), "BFME_OBJECT_DRIFT_MODE": "enforce",
                   "BFME_OBJECT_DRIFT_GENERATION": "3"}
            out = root / "plan"
            with patch.dict(os.environ, env):
                os.environ.pop("BFME_PROVIDER_STATE", None)
                intake.main(receive, out)
            plan, decision = common.read(out / "plan.json"), common.read(out / "decision.json")
            rollout = {"object_drift_mode": "enforce", "object_drift_generation": 3}
            self.assertEqual(common.check_rollout(plan), rollout)
            self.assertEqual(common.check_rollout(decision), rollout)
            self.assertEqual(decision["plan"], common.digest((out / "plan.json").read_bytes()))
            self.assertEqual(plan["select_any_witnesses"]["count"], 0)
            self.assertEqual(compare.saved_witnesses(out, plan), [])
            self.assertNotIn("select_any", plan)
            with patch.dict(os.environ, env | {"BFME_OBJECT_DRIFT_GENERATION": ""}), self.assertRaises(ValueError):
                intake.main(receive, root / "refused")

    def test_sparse_report_checkout_imports_without_engine_or_judge(self):
        with tempfile.TemporaryDirectory() as tmp:
            sparse = Path(tmp) / "ci" / "managed-check"
            shutil.copytree(CHECK, sparse, ignore=shutil.ignore_patterns("tests", "__pycache__"))
            code = (
                "import sys\n"
                f"sys.path.insert(0, {str(sparse)!r})\n"
                "import compact_extras, merge_queue_report\n"
                "bad = sorted(m for m in sys.modules if m in {'gitrepo', 'pool_protocol', 'measure', 'emission_policy',"
                " 'binary_model', 'identity_index', 'reporting', 'managed_matrix'})\n"
                "assert not bad, bad\n"
                "facts = {'verified': True, 'providers': [['OP', 4096, '_s', 1]], 'candidates': [], 'rejected_extras': 0,"
                " 'independent_blockers': {'count': 0, 'sha256': '0' * 64}, 'has_non_extra_blockers': False}\n"
                "rec = {'object_verified': True, 'blockers': [], 'select_any_facts': facts}\n"
                "print(compact_extras.resolve_compact_extras({'src/a.cpp': rec})['src/a.cpp']['object_verified'])\n")
            done = subprocess.run([sys.executable, *ISOLATED, "-c", code], cwd=tmp, env=launch_env(),
                                  capture_output=True, text=True, timeout=120)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(done.stdout.strip(), "True")
            self.assertFalse((Path(tmp) / "ci" / "managed-nt2").exists() or (Path(tmp) / "tools").exists())

    def test_compact_extras_imports_only_stdlib_and_common(self):
        tree = ast.parse((CHECK / "compact_extras.py").read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                names.add(node.module.split(".")[0])
        self.assertEqual({n for n in names if n not in sys.stdlib_module_names}, {"common"})


# ------------------------------------------------------------------------ Item 3/4: merge-queue group resolution
class MergeQueueGroupTests(unittest.TestCase):
    PLAN = {0: "d" * 64, 1: "e" * 64}

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.plans, self.verdicts, self.receipts = (self.root / name for name in ("plans", "verdicts", "receipts"))
        self.plans.mkdir()
        self.env = {"GITHUB_RUN_ID": RUN["id"], "GITHUB_RUN_ATTEMPT": RUN["attempt"],
                    "BFME_OBJECT_DRIFT_MODE": "report", "BFME_OBJECT_DRIFT_GENERATION": "1",
                    "GITHUB_STEP_SUMMARY": str(self.root / "summary.md")}

    def tearDown(self):
        self._tmp.cleanup()

    def manifest(self, witnesses=(), total=None, **extra):
        from test_merge_queue import GROUP_FIELDS
        binding = compact_extras.write_witnesses(self.plans, BASE, sorted(witnesses))
        common.write(self.plans / "manifest.json", {
            "status": "planned", "shards": [0, 1], "base": BASE, "head": HEAD, "tree": TREE,
            "total_tus": 2 if total is None else total, "changed_count": 1,
            "shard_plans": {str(k): v for k, v in self.PLAN.items()}, "select_any_witnesses": binding,
            "run": RUN, **ROLLOUT, **GROUP_FIELDS} | extra)

    def record(self, result, side):
        rec = compact_record(result)
        if side == "head":
            rec.update(objects_identical=False, unexplained_drift_units_ordinary=None,
                       unexplained_drift_units_strict=None, partial_conditional_rows=None, partial_regressed=[],
                       emitted_complete_rows=[])
        return rec

    def shard(self, index, base, head, *, rules=(), run=RUN, rollout=ROLLOUT, write_receipt=True):
        binding = {"repo": common.REPO_ID, "number": 1, "base": BASE, "head": HEAD, "tree": TREE,
                   "plan": self.PLAN[index]}
        name = f"{run['id']}-{run['attempt']}-{index}"
        (self.verdicts / f"bfme-mq-verdict-{name}").mkdir(parents=True)
        common.write(self.verdicts / f"bfme-mq-verdict-{name}" / "verdict.json",
                     {"version": 1, **{k: v for k, v in binding.items() if k != "plan"}, "plan": binding["plan"],
                      "report": {"kind": "ok", "judged": len(base), "messages": []}, "counts": {"gained": 0},
                      "functions": [], "run": run, **rollout, **mq_report.GROUP_POLICY})
        if write_receipt:
            receipt = {"schema": 1, "run": run, "binding": binding, **rollout, "independent_rules": sorted(rules),
                       "tables": {"base": {tu: self.record(r, "base") for tu, r in base.items()},
                                  "head": {tu: self.record(r, "head") for tu, r in head.items()}}}
            (self.receipts / f"bfme-mq-receipt-{name}").mkdir(parents=True)
            common.write(self.receipts / f"bfme-mq-receipt-{name}" / "receipt.json", receipt)

    def run_report(self):
        calls = []
        api = SimpleNamespace(status=lambda binding, state, text, context=None: calls.append((state, text)))
        code = mq_report.report_merge_group(self.plans, self.verdicts, self.receipts, env=self.env, api=api)
        return code, calls[-1]

    def provider(self, link=1, **extra):
        return judge_result("src/P.cpp", provides=[(*X, link)], **extra)

    def consumer(self):
        return judge_result("src/C.cpp", consumes=[(*X, 2)])

    def test_group_resolution_across_shards_passes(self):
        self.manifest()
        self.shard(0, {"src/P.cpp": self.provider()}, {"src/P.cpp": self.provider()})
        self.shard(1, {"src/C.cpp": self.consumer()}, {"src/C.cpp": self.consumer()})
        code, (state, text) = self.run_report()
        self.assertEqual((code, state), (0, "success"), text)
        self.assertIn("2 TUs across 2 shard(s)", text)

    def test_head_regression_found_only_by_the_complete_group(self):
        self.manifest()
        broken = self.provider(other=["compile error: x"])
        self.shard(0, {"src/P.cpp": self.provider()}, {"src/P.cpp": broken})
        self.shard(1, {"src/C.cpp": self.consumer()}, {"src/C.cpp": self.consumer()})
        code, (state, text) = self.run_report()
        self.assertEqual((code, state), (1, "failure"))
        summary = (self.root / "summary.md").read_text(encoding="utf-8")
        self.assertIn("| 1 | Fail | Refused by rules: unexpected-code, verified |", summary)

    def test_saved_witness_resolves_an_unmeasured_provider(self):
        self.manifest(witnesses=[("src/Saved.cpp", *X, 1)])
        self.shard(0, {"src/A.cpp": judge_result("src/A.cpp")}, {"src/A.cpp": judge_result("src/A.cpp")})
        self.shard(1, {"src/C.cpp": self.consumer()}, {"src/C.cpp": self.consumer()})
        self.assertEqual(self.run_report()[0], 0)

    def test_missing_receipt_mixed_attempt_stale_rollout_and_coverage_refuse(self):
        cases = {
            "missing receipt": dict(write_receipt=False),
            "mixed attempt": dict(run={"id": RUN["id"], "attempt": "2"}),
            "foreign run": dict(run={"id": "999", "attempt": "1"}),
            "stale rollout": dict(rollout={"object_drift_mode": "report", "object_drift_generation": 2}),
            "mixed mode": dict(rollout={"object_drift_mode": "enforce", "object_drift_generation": 1}),
        }
        for name, options in cases.items():
            with self.subTest(case=name):
                self.tearDown()
                self.setUp()
                self.manifest()
                self.shard(0, {"src/P.cpp": self.provider()}, {"src/P.cpp": self.provider()})
                self.shard(1, {"src/C.cpp": self.consumer()}, {"src/C.cpp": self.consumer()}, **options)
                self.assertEqual(self.run_report()[0], 1)
        self.tearDown()
        self.setUp()
        self.manifest(total=3)
        self.shard(0, {"src/P.cpp": self.provider()}, {"src/P.cpp": self.provider()})
        self.shard(1, {"src/C.cpp": self.consumer()}, {"src/C.cpp": self.consumer()})
        self.assertIn("do not cover", self.run_report()[1][1])
        self.tearDown()
        self.setUp()
        self.manifest()
        self.shard(0, {"src/P.cpp": self.provider()}, {"src/P.cpp": self.provider()})
        self.shard(1, {"src/P.cpp": self.provider()}, {"src/P.cpp": self.provider()})
        self.assertIn("measured twice", self.run_report()[1][1])

    def test_manifest_rollout_and_attempt_are_checked_before_any_exit(self):
        from test_merge_queue import GROUP_FIELDS
        for env_change, manifest_change in ((({"BFME_OBJECT_DRIFT_GENERATION": "2"}), {}),
                                            ({"BFME_OBJECT_DRIFT_MODE": ""}, {}),
                                            ({}, {"run": {"id": RUN["id"], "attempt": "9"}}),
                                            ({}, {"object_drift_mode": "enforce"})):
            with self.subTest(env=env_change, manifest=manifest_change):
                self.tearDown()
                self.setUp()
                self.env.update(env_change)
                common.write(self.plans / "manifest.json", {"status": "noop", "shards": [], "base": BASE,
                                                            "head": HEAD, "tree": TREE, "total_tus": 0,
                                                            "run": RUN, **ROLLOUT, **GROUP_FIELDS} | manifest_change)
                code, (state, text) = self.run_report()
                self.assertEqual((code, state), (1, "failure"), text)
        # The same noop manifest passes with the current rollout and attempt.
        self.tearDown()
        self.setUp()
        common.write(self.plans / "manifest.json", {"status": "noop", "shards": [], "base": BASE, "head": HEAD,
                                                    "tree": TREE, "total_tus": 0, "run": RUN, **ROLLOUT,
                                                    **GROUP_FIELDS})
        self.assertEqual(self.run_report()[:2], (0, ("success", f"No translation units affected on main {BASE[:12]}")))

    def test_planner_binds_witnesses_rollout_run_and_the_shard_marker(self):
        from gitrepo import Git
        import merge_queue_plan as mq_plan
        from test_merge_queue import commit_queue, make_repo, mq_env
        files = {"include/Foo.h": "#define VALUE 1\n"}
        for i in range(10):
            files[f"src/U{i}.cpp"] = f'#include "Foo.h"\nint f{i}() {{ return VALUE; }}\n'
            files[f"expected/U{i}.cpp.json"] = "{}\n"
        work, remote, base = make_repo(self.root, files)
        head = commit_queue(work, remote, {"include/Foo.h": "#define VALUE 2\n"})
        out = self.root / "mq-plans"
        env = mq_env(self.root, base, head)
        with patch.object(mq_plan, "_prepare_git", return_value=Git(remote)):
            manifest = mq_plan.plan_merge_group(out, env=env, repo_dir=remote, remote=str(remote))
        self.assertEqual(manifest["status"], "planned")
        self.assertEqual((manifest["run"], manifest["object_drift_mode"], manifest["object_drift_generation"]),
                         ({"id": "123456", "attempt": "1"}, "report", 1))
        binding = manifest["select_any_witnesses"]
        self.assertEqual((binding["count"], binding["path"]), (0, compact_extras.WITNESS_FILE))
        self.assertEqual(compact_extras.load_witnesses(out, binding, base=base), [])
        for index in manifest["shards"]:
            plan = common.read(out / f"shard-{index}/plan.json")
            decision = common.read(out / f"shard-{index}/decision.json")
            self.assertIs(plan["sharded"], True)
            self.assertEqual(plan["select_any_witnesses"], binding)
            self.assertNotIn("select_any", plan)
            self.assertEqual(common.check_rollout(plan), ROLLOUT)
            self.assertEqual(common.check_rollout(decision), ROLLOUT)
            self.assertEqual(decision["plan"], common.digest((out / f"shard-{index}/plan.json").read_bytes()))
        for change in ({"BFME_OBJECT_DRIFT_MODE": ""}, {"BFME_OBJECT_DRIFT_GENERATION": "0"},
                       {"GITHUB_RUN_ATTEMPT": ""}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                mq_plan.plan_merge_group(self.root / "refused", env=env | change, repo_dir=remote, remote=str(remote))

    def test_missing_witness_artifact_refuses_the_group(self):
        self.manifest()
        (self.plans / compact_extras.WITNESS_FILE).unlink()
        self.shard(0, {"src/P.cpp": self.provider()}, {"src/P.cpp": self.provider()})
        self.shard(1, {"src/C.cpp": self.consumer()}, {"src/C.cpp": self.consumer()})
        self.assertIn("witness", self.run_report()[1][1])


# ----------------------------------------------------------------- Item 4: mandatory vs droppable transport
def matrix(tus, shards=1):
    scope = {"version": 1, "request_paths": sorted(tus), "base": BASE, "head": HEAD, "tree": TREE,
             "image_sha256": "1" * 64, "profile_sha256": "2" * 64, "checker": "3" * 64, "policy": "4" * 64}
    commands = {side: [{"tu": tu, "source": sha(side + tu), "flags": [], "env": {}, "contract": "5" * 64}
                       for tu in sorted(tus)] for side in ("base", "head")}
    return managed_matrix.make(scope, commands, limit=shards)


def sanitized(side, *, emitted=0):
    raw = judge_result(TU)
    raw["rows"] = [partial(0x1000, 50.0, "?f@@YAXXZ")]
    raw["expected"] = [{"rva": hex(0x5000 + i), "status": "MISSING", "symbol": "?e%d@@YAXXZ" % i}
                       for i in range(emitted)]
    raw["select_any_facts"] = compare.select_any_facts(raw)
    if side == "head":
        raw.update(objects_identical=None, unexplained_drift_units_ordinary=None,
                   unexplained_drift_units_strict=None, partial_conditional_rows=None, partial_regressed=[],
                   emitted_complete_rows=compare.emitted_complete_rows(raw))
    return wide.sanitize_outcome(raw, TU, set(), include_symbols=side == "head")


def receipts_for(doc, *, rollout=ROLLOUT, craft=None, head=None):
    out = []
    for index, shard in enumerate(doc["partition"]["shards"]):
        rows, native = [], {"base": {}, "head": {}}
        for row in shard["compile"]:
            rows.append({k: row[k] for k in ("side", "tu", "source", "contract")}
                        | {"status": "compiled", "object_sha256": "6" * 64, "dependencies": []})
            side = "base" if row["side"] == "parent" else "head"
            native[side][row["tu"]] = sanitized(side) if side == "base" else (head or sanitized("head"))
        out.append(compact_matrix.make_compact(
            doc, expected=identity(doc), run=RUN["id"], attempt=RUN["attempt"], rollout=rollout,
            compiler=managed_matrix.compiler_receipt(doc, index, rows), native=native,
            craft=craft or {"gained_proven": 1, "gained_unproven": 0, "proof_upgrades": 0}))
    return out


class MandatoryTransportTests(unittest.TestCase):
    def join(self, doc, receipts, **options):
        return compact_matrix.join_compact(doc, receipts, expected=identity(doc), run=RUN["id"],
                                           attempt=RUN["attempt"], **options)

    def test_round_trip_keeps_the_exact_three_tuple(self):
        doc = matrix([TU])
        result = self.join(doc, receipts_for(doc))
        self.assertIsInstance(result, tuple)
        native, details, inline = result
        self.assertEqual((details, inline), ({}, []))
        compact_extras.check_side_record(native["head"][TU], "candidate")
        compact_extras.check_side_record(native["base"][TU], "parent")
        self.assertEqual(compact_matrix.craft_total(receipts_for(doc)),
                         {"gained_proven": 1, "gained_unproven": 0, "proof_upgrades": 0})

    def test_mandatory_head_facts_are_required_and_never_dropped(self):
        doc = matrix([TU])
        for name in compact_extras.PAIRED_FIELDS:
            head = sanitized("head")
            del head[name]
            with self.subTest(missing=name), self.assertRaises(ValueError):
                receipts_for(doc, head=head)
            receipt = receipts_for(doc)[0]
            for row in receipt["records"]:
                if row["side"] == "candidate":
                    del row["native"][name]
            with self.subTest(stripped=name), self.assertRaises(ValueError):
                self.join(doc, [receipt])
        receipt = receipts_for(doc)[0]
        for row in receipt["records"]:
            if row["side"] == "parent":
                row["native"]["objects_identical"] = True
        with self.assertRaises(ValueError):
            self.join(doc, [receipt])
        receipt = receipts_for(doc)[0]
        del receipt["records"][0]["native"]["select_any_facts"]
        with self.assertRaises(ValueError):
            self.join(doc, [receipt])

    def test_mixed_missing_or_stale_rollout_is_refused(self):
        doc = matrix(["src/A.cpp", "src/B.cpp"], shards=2)
        receipts = receipts_for(doc)
        self.join(doc, receipts, rollout=ROLLOUT)
        mixed = copy.deepcopy(receipts)
        mixed[1]["object_drift_mode"] = "enforce"
        stale = copy.deepcopy(receipts)
        stale[1]["object_drift_generation"] = 2
        missing = copy.deepcopy(receipts)
        del missing[0]["object_drift_generation"]
        for name, bad in (("mixed", mixed), ("stale", stale), ("missing", missing)):
            with self.subTest(case=name), self.assertRaises(ValueError):
                self.join(doc, bad)
        with self.assertRaises(ValueError):
            self.join(doc, receipts, rollout={"object_drift_mode": "report", "object_drift_generation": 2})

    def test_emitted_complete_rows_never_collide_with_capped_emitted_rows(self):
        head = sanitized("head", emitted=40)
        self.assertEqual(len(head["emitted_complete_rows"]), 40)
        self.assertEqual(len(head["emitted_rows"]), 32)
        doc = matrix([TU])
        receipt = receipts_for(doc, head=head)[0]
        for row in receipt["records"]:
            if row["side"] == "candidate":
                self.assertEqual(len(row["native"]["emitted_complete_rows"]), 40)
                self.assertNotIn("emitted_rows", row["native"])
                row["native"]["emitted_rows"] = head["emitted_rows"]
        with self.assertRaisesRegex(ValueError, "private"):
            self.join(doc, [receipt])

    def test_four_mib_boundary_drops_craft_before_inline(self):
        def sized(total, *, craft=None, inline=None):
            receipt = {"details": "", "craft": craft, "inline": inline}
            receipt["details"] = "x" * (total - len(common.encoded(receipt)))
            self.assertEqual(len(common.encoded(receipt)), total)
            return receipt
        limit = wide.MAX_RECEIPT
        self.assertEqual(limit, 4 * 1024**2)
        for total in (limit - 1, limit):
            receipt = sized(total, craft={"gained_proven": 1}, inline={"x": 1})
            self.assertEqual(wide.fit_receipt(copy.deepcopy(receipt)), receipt)
        with self.assertRaisesRegex(ValueError, "4 MiB"):
            wide.fit_receipt(sized(limit + 1))
        craft = {"gained_proven": 1, "gained_unproven": 2, "proof_upgrades": 3}
        receipt = sized(limit + 1, craft=craft, inline={"x": 1})
        fitted = wide.fit_receipt(receipt)
        self.assertIsNone(fitted["craft"])
        self.assertEqual(fitted["inline"], {"x": 1})
        inline = {"atoms": "y" * 4096}
        receipt = sized(limit + 2048, craft=craft, inline=inline)
        fitted = wide.fit_receipt(receipt)
        self.assertEqual((fitted["craft"], fitted["inline"]), (None, None))
        self.assertLessEqual(len(common.encoded(fitted)), limit)

    def test_paired_validation_runs_unconditionally_before_the_report(self):
        tree = ast.parse((CHECK / "compare.py").read_text(encoding="utf-8"))
        main = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "main")
        parents = {}
        for node in ast.walk(main):
            for child in ast.iter_child_nodes(node):
                parents[child] = node

        def calls(name):
            return [node for node in ast.walk(main) if isinstance(node, ast.Call)
                    and getattr(node.func, "id", getattr(node.func, "attr", None)) == name]

        report_line = calls("make_report")[0].lineno
        for name in ("paired_fields", "check_side_record", "check_gate_budget"):
            for call in calls(name):
                self.assertLess(call.lineno, report_line, name)
                node = call
                while node in parents:
                    node = parents[node]
                    self.assertNotIsInstance(node, ast.Try, name)
                    if isinstance(node, ast.If):
                        self.assertNotIn("BFME_INLINE_EXPORT", ast.unparse(node.test), name)

    def test_no_local_name_shadows_a_called_module_function(self):
        # wide.compile_assigned and compare.main run only on the Boat image; a parameter such as the shard `index`
        # must never hide a module-level callable those functions call.
        for name in ("compact_extras", "compact_matrix", "managed_matrix", "compare", "wide", "intake",
                     "merge_queue_plan", "merge_queue_report", "provider_state", "quality_format", "github_io",
                     "fork_admission", "inline_payload", "common"):
            tree = ast.parse((CHECK / f"{name}.py").read_text(encoding="utf-8"))
            module = set()
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                    module.add(node.name)
                elif isinstance(node, (ast.Import, ast.ImportFrom)):
                    module.update(alias.asname or alias.name.split(".")[0] for alias in node.names)
            for function in (node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)):
                arguments = function.args
                local = {a.arg for a in arguments.args + arguments.kwonlyargs + arguments.posonlyargs}
                local |= {node.id for node in ast.walk(function) if isinstance(node, ast.Name)
                          and isinstance(node.ctx, ast.Store)}
                called = {node.func.id for node in ast.walk(function) if isinstance(node, ast.Call)
                          and isinstance(node.func, ast.Name)}
                with self.subTest(module=name, function=function.name):
                    self.assertEqual(local & module & called, set())

    def test_objects_identical_distinguishes_compile_errors(self):
        from test_comdat_pairing import build_coff_obj
        obj = build_coff_obj([dict(symbol="_f", data=b"\xc3", selection=1)])
        other = build_coff_obj([dict(symbol="_f", data=b"\x90\xc3", selection=1)])
        with tempfile.TemporaryDirectory() as tmp:
            a, b, c = (Path(tmp) / name for name in ("a.obj", "b.obj", "c.obj"))
            a.write_bytes(obj)
            b.write_bytes(obj)
            c.write_bytes(other)
            self.assertIs(compare.objects_identical(a, b), True)
            self.assertIs(compare.objects_identical(a, c), False)
            self.assertIsNone(compare.objects_identical(a, None))
            self.assertIsNone(compare.objects_identical(a, Path(tmp) / "missing.obj"))
            judge = SimpleNamespace(map_index=identity_index.map_index,
                                    MAP={"objects": [{"object_id": "O1", "tu": TU}],
                                         "rows": [{"rva": "0x1000", "object": "O1", "accepted_names": ["_f"]}]})
            self.assertEqual(compare.tu_ledger_names(judge, TU), frozenset({"_f"}))
            base, head = outcome(rows=[partial(0x1000, 50.0, "_f")]), outcome(rows=[partial(0x1000, 50.0, "_f")])
            fields = compare.paired_fields(judge, TU, base, head, a, b)
            self.assertEqual((fields["objects_identical"], fields["unexplained_drift_units_strict"]), (True, []))
            fields = compare.paired_fields(judge, TU, base, head, a, None)
            self.assertIsNone(fields["objects_identical"])
            compact_extras.check_paired_fields(head | fields | {"error": "compile error"})
            with self.assertRaises(ValueError):
                compact_extras.check_paired_fields(head | fields | {"objects_identical": True, "error": "x"})
            with self.assertRaises(ValueError):
                compact_extras.check_paired_fields(head | fields | {"objects_identical": True,
                                                                   "unexplained_drift_units_ordinary": ["T|x"]})


# --------------------------------------------------------------------------------------------- Item 4: rollout
class RolloutTests(unittest.TestCase):
    def test_drift_rollout_values(self):
        for mode in ("report", "enforce"):
            for generation in ("1", "2", "10", "9999999999"):
                self.assertEqual(common.drift_rollout({"BFME_OBJECT_DRIFT_MODE": mode,
                                                       "BFME_OBJECT_DRIFT_GENERATION": generation}),
                                 {"object_drift_mode": mode, "object_drift_generation": int(generation)})
        for env in ({}, {"BFME_OBJECT_DRIFT_MODE": "report"}, {"BFME_OBJECT_DRIFT_GENERATION": "1"},
                    *({"BFME_OBJECT_DRIFT_MODE": mode, "BFME_OBJECT_DRIFT_GENERATION": "1"}
                      for mode in ("", "Report", "off", "enforce ", "strict")),
                    *({"BFME_OBJECT_DRIFT_MODE": "report", "BFME_OBJECT_DRIFT_GENERATION": generation}
                      for generation in ("", "0", "-1", "01", " 1", "1.0", "+1", "١", "1e3", "10000000000"))):
            with self.subTest(env=env), self.assertRaises(ValueError):
                common.drift_rollout(env)

    def test_check_rollout_refuses_missing_unknown_mixed_and_stale(self):
        self.assertEqual(common.check_rollout(dict(ROLLOUT, other=1)), ROLLOUT)
        self.assertEqual(common.check_rollout(ROLLOUT, ROLLOUT), ROLLOUT)
        for item in ({}, {"object_drift_mode": "report"}, dict(ROLLOUT, object_drift_generation=True),
                     dict(ROLLOUT, object_drift_generation="1"), dict(ROLLOUT, object_drift_generation=0),
                     dict(ROLLOUT, object_drift_mode="off")):
            with self.subTest(item=item), self.assertRaises(ValueError):
                common.check_rollout(item)
        for expected in ({"object_drift_mode": "enforce", "object_drift_generation": 1},
                         {"object_drift_mode": "report", "object_drift_generation": 2}):
            with self.assertRaises(ValueError):
                common.check_rollout(ROLLOUT, expected)

    def test_env_dash_i_launch(self):
        code = ("import sys\n"
                f"sys.path.insert(0, {str(CHECK)!r})\n"
                "import common\n"
                "print(common.drift_rollout())\n")
        for extra, ok in (({"BFME_OBJECT_DRIFT_MODE": "report", "BFME_OBJECT_DRIFT_GENERATION": "1"}, True),
                          ({"BFME_OBJECT_DRIFT_MODE": "enforce", "BFME_OBJECT_DRIFT_GENERATION": "2"}, True),
                          ({}, False), ({"BFME_OBJECT_DRIFT_MODE": "report"}, False),
                          ({"BFME_OBJECT_DRIFT_MODE": "audit", "BFME_OBJECT_DRIFT_GENERATION": "1"}, False),
                          ({"BFME_OBJECT_DRIFT_MODE": "report", "BFME_OBJECT_DRIFT_GENERATION": "0"}, False)):
            with self.subTest(env=extra):
                done = subprocess.run([sys.executable, *ISOLATED, "-c", code], env=launch_env(extra),
                                      capture_output=True, text=True, timeout=120)
                self.assertEqual(done.returncode == 0, ok, done.stderr)
                if ok:
                    self.assertIn(extra["BFME_OBJECT_DRIFT_MODE"], done.stdout)

    def test_workflows_forward_the_rollout_through_every_boundary(self):
        pr = (ROOT / ".github/workflows/managed-pr.yml").read_text(encoding="utf-8")
        top = pr.split("\nconcurrency:", 1)[0]
        for name in ("BFME_OBJECT_DRIFT_MODE", "BFME_OBJECT_DRIFT_GENERATION"):
            self.assertIn(f"  {name}: '${{{{ vars.{name} }}}}'\n", top)
        forward = ('BFME_OBJECT_DRIFT_MODE="${BFME_OBJECT_DRIFT_MODE:-}" '
                   'BFME_OBJECT_DRIFT_GENERATION="${BFME_OBJECT_DRIFT_GENERATION:-}"')
        for entry in ("intake.py", "compare.py", "wide.py plan", "wide.py compile", "wide.py join"):
            lines = [line for line in pr.splitlines() if "env -i" in line and f"ci/managed-check/{entry}" in line]
            with self.subTest(entry=entry):
                self.assertEqual(len(lines), 1)
                self.assertIn(forward, lines[0])
        mq = (ROOT / ".github/workflows/merge-queue-boat.yml").read_text(encoding="utf-8")
        jobs = {name: mq.split(f"\n  {name}:\n", 1)[1].split("\n  report:\n" if name != "report" else "\0", 1)[0]
                for name in ("plan", "boat", "report")}
        for name, text in jobs.items():
            env_block = text.split("\n    env:\n", 1)[1].split("\n    ", 1)[0] if "\n    env:\n" in text else ""
            with self.subTest(job=name):
                self.assertIn("BFME_OBJECT_DRIFT_MODE: '${{ vars.BFME_OBJECT_DRIFT_MODE }}'", text)
                self.assertIn("BFME_OBJECT_DRIFT_GENERATION: '${{ vars.BFME_OBJECT_DRIFT_GENERATION }}'", text)
                self.assertIn("BFME_OBJECT_DRIFT_MODE", env_block + text.split("\n    steps:\n", 1)[0])
        step = mq.split("- name: Publish aggregate BFME II / Boat status", 1)[1]
        self.assertIn("          BFME_OBJECT_DRIFT_MODE: '${{ vars.BFME_OBJECT_DRIFT_MODE }}'", step)
        self.assertIn('"$RUNNER_TEMP/bfme-mq-receipts"', step)
        plan_line = next(line for line in mq.splitlines() if "env -i" in line and "merge_queue_plan.py" in line)
        boat_line = next(line for line in mq.splitlines() if "env -i" in line and "compare.py" in line)
        for line in (plan_line, boat_line):
            self.assertIn(forward, line)
            self.assertIn('GITHUB_RUN_ID="$GITHUB_RUN_ID" GITHUB_RUN_ATTEMPT="$GITHUB_RUN_ATTEMPT"', line)
        qualified = "-${{ github.run_id }}-${{ github.run_attempt }}"
        for name in ("bfme-mq-plans" + qualified, "bfme-mq-verdict" + qualified + "-${{ matrix.shard }}",
                     "bfme-mq-receipt" + qualified + "-${{ matrix.shard }}", "bfme-mq-verdict" + qualified + "-*",
                     "bfme-mq-receipt" + qualified + "-*"):
            self.assertIn(name, mq)
        self.assertNotRegex(mq, r"bfme-mq-(?:plans|verdict|receipt)(?:-\$\{\{ matrix\.shard \}\}|\n|-\*)")
        self.assertEqual(mq.count("name: bfme-mq-plans" + qualified), 3)

    def test_decisions_carry_the_rollout(self):
        binding = {"number": 7, "base": BASE, "head": HEAD}
        decision = {"version": 1, "repo": common.REPO_ID, "number": 7, "base": BASE, "head": HEAD, "tree": TREE,
                    "kind": "compile", "plan": "5" * 64, "automatic_author": 9, **ROLLOUT,
                    "drift_policy": "ordinary", "cleanup_class": "none"}
        self.assertTrue(fork_admission.decision_matches(decision, binding))
        self.assertTrue(fork_admission.decision_matches(decision | {"automatic_kind": "wide", "kind": "wide"}, binding))
        for name in common.ROLLOUT_KEYS:
            missing = dict(decision)
            del missing[name]
            with self.subTest(missing=name):
                self.assertFalse(fork_admission.decision_matches(missing, binding))
        for bad in ({"object_drift_mode": "off"}, {"object_drift_generation": 0},
                    {"object_drift_generation": "1"}, {"object_drift_generation": True}):
            with self.subTest(bad=bad):
                self.assertFalse(fork_admission.decision_matches(decision | bad, binding))

    def test_wide_and_compare_refuse_mixed_or_stale_rollouts(self):
        with tempfile.TemporaryDirectory() as tmp:
            common.write(Path(tmp) / "decision.json", ROLLOUT | {"kind": "wide"})
            env = {"BFME_OBJECT_DRIFT_MODE": "report", "BFME_OBJECT_DRIFT_GENERATION": "1"}
            with patch.dict(os.environ, env):
                self.assertEqual(wide.verify_rollout(tmp, dict(ROLLOUT)), ROLLOUT)
                with self.assertRaises(ValueError):
                    wide.verify_rollout(tmp, dict(ROLLOUT, object_drift_generation=2))
            with patch.dict(os.environ, env | {"BFME_OBJECT_DRIFT_GENERATION": "2"}):
                with self.assertRaises(ValueError):
                    wide.verify_rollout(tmp, dict(ROLLOUT))
            common.write(Path(tmp) / "decision.json", {"kind": "wide"})
            with patch.dict(os.environ, env), self.assertRaises(ValueError):
                wide.verify_rollout(tmp, dict(ROLLOUT))
        source = (CHECK / "compare.py").read_text(encoding="utf-8")
        main = source[source.index("def main(admission, out):"):]
        self.assertLess(main.index("check_rollout(plan, drift_rollout(os.environ))"), main.index("measure_pair("))
        self.assertLess(main.index("check_rollout(decision, rollout)"), main.index("measure_pair("))


# ----------------------------------------------------------------------------------------- Item 4: the summary
class SummaryCapTests(unittest.TestCase):
    def big_result(self, *, craft=True, rules=None):
        rows = [{"path": f"src/Dir{i}/File{i}.cpp", "rva": f"0x{0x1000 + i:08X}", "old": "PARTIAL",
                 "new": "MATCH / proven", "pct": 99.9, "function": "Class::Method" + "x" * 80 + str(i),
                 "line": i + 1, "owner": f"src/Dir{i}/File{i}.cpp", "compiled_size": 100, "retail_size": 100,
                 "first": 4, "explanation": "The emitted body differs from the reference — re-pair → check.",
                 "compiled_listing": [{"offset": 4, "text": "mov eax, 1"}] * 8} for i in range(40)]
        return {"kind": "regression", "edited": rows, "lost": rows[:20],
                "diagnostics": ["src/a.cpp(1): error C2065: identifier · not found — " + "y" * 200] * 20,
                "rules": rules if rules is not None else list(quality_format.RULES)[:18],
                "messages": ["A message — with multi-byte text → " + "z" * 300] * 8,
                "progress": {"matched": 1, "proven": 1, "finished": 0, "lost": 0, "drafts_before": 0,
                             "drafts_after": 0}, "judged": 40,
                "craft": {"gained_proven": 3, "gained_unproven": 1, "proof_upgrades": 2} if craft else None}

    def test_exact_utf8_cap_including_the_final_newline(self):
        result = self.big_result()
        text = quality_format.quality_report(BASE, HEAD, result)
        published = github_io.bounded_summary(text)
        self.assertEqual(published, text + "\n")
        self.assertLessEqual(len(published.encode("utf-8")), 7900)
        self.assertGreater(len(published.encode("utf-8")), len(published))
        for tag in result["rules"]:
            self.assertIn(f"**{quality_format.RULES[tag][0]}**", text)
        # Rules, bounded messages, the progress table and the Craft footer outrank function rows.
        self.assertIn("Craft: 4 newly matched", text)
        self.assertIn("Additional entries omitted from this section.", text)
        self.assertLessEqual(len(github_io.bounded_summary(
            quality_format.quality_report(BASE, HEAD, self.big_result(craft=False))).encode("utf-8")), 7900)

    def test_craft_footer_is_optional_and_dropped_first(self):
        small = {"kind": "ok", "edited": [], "lost": [], "rules": [], "messages": [], "progress": None, "judged": 1,
                 "craft": {"gained_proven": 3, "gained_unproven": 1, "proof_upgrades": 2}}
        text = quality_format.quality_report(BASE, HEAD, small)
        self.assertTrue(text.endswith("Craft: 4 newly matched (3 proven, 1 unproven) · 2 proof upgrades."))
        self.assertNotIn("Craft", quality_format.quality_report(BASE, HEAD, dict(small, craft=None)))
        self.assertNotIn("Craft", quality_format.quality_report(BASE, HEAD, dict(small, craft=dict.fromkeys(
            quality_format.CRAFT, 0))))
        # When rules and bounded messages leave no room, the Craft footer goes first; rules never do.
        tight = self.big_result()
        tight["messages"] = ["A long message — " + "w" * 1500] * 8
        text = quality_format.quality_report(BASE, HEAD, tight)
        self.assertNotIn("Craft", text)
        self.assertLessEqual(len((text + "\n").encode("utf-8")), 7900)
        for tag in tight["rules"]:
            self.assertIn(f"**{quality_format.RULES[tag][0]}**", text)

    def test_rules_survive_any_volume_of_other_content(self):
        for count in (1, 5, 18):
            rules = list(quality_format.RULES)[:count]
            text = quality_format.quality_report(BASE, HEAD, self.big_result(rules=rules))
            self.assertLessEqual(len((text + "\n").encode("utf-8")), 7900)
            for tag in rules:
                self.assertIn(f"**{quality_format.RULES[tag][0]}**", text)

    def test_bounded_summary_boundary(self):
        exact = "é" * 3949 + "a"
        self.assertEqual(len((exact + "\n").encode("utf-8")), 7900)
        self.assertEqual(github_io.bounded_summary(exact), exact + "\n")
        over = exact + "\n" + "b"
        self.assertEqual(github_io.bounded_summary(over), exact + "\n")
        self.assertLessEqual(len(github_io.bounded_summary("x" * 9000 + "\n" + "y").encode("utf-8")), 7900)

    def test_publish_writes_the_bounded_report_to_both_outputs(self):
        source = (CHECK / "github_io.py").read_text(encoding="utf-8")
        self.assertIn('report = bounded_summary(quality_report(binding["base"], binding["head"], record))', source)
        self.assertIn('(out / "summary.md").write_text(report, encoding="utf-8", newline="\\n")', source)
        self.assertIn('open("a", encoding="utf-8", newline="\\n") as stream:\n        stream.write(report)', source)
        # The Boat status text stays exactly as before.
        self.assertIn('"success": "BFME II comparison passed"', source)
        self.assertIn("api.status(binding, status, f\"{message} (main {binding['base'][:12]})\")", source)

    def test_allocate_with_large_title_and_reserved_never_overflows(self):
        title = ["a" * 200, "b" * 200, "c" * 200]
        body = ["body line"] * 20
        diagnostics = ["diag " + "d" * 40] * 10
        rules = ["r" * 500] * 14
        lines = quality_format.allocate(title + body, diagnostics, rules, [], [], [], limit=7900)
        self.assertLessEqual(quality_format.encoded_size(lines), 7900)

    def test_merge_queue_report_fails_non_ok_non_regression_shard_with_empty_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plans, verdicts, receipts = root / "plans", root / "verdicts", root / "receipts"
            plans.mkdir(); verdicts.mkdir(); receipts.mkdir()
            from test_merge_queue import GROUP_FIELDS
            witness_binding = compact_extras.write_witnesses(plans, BASE, [])
            plan_hash = "9" * 64
            run = {"id": "77", "attempt": "1"}
            manifest = {
                "status": "planned", "shards": [0], "base": BASE, "head": HEAD, "tree": TREE,
                "total_tus": 1, "changed_count": 1, "shard_plans": {"0": plan_hash},
                "select_any_witnesses": witness_binding, "run": run, **ROLLOUT, **GROUP_FIELDS,
            }
            common.write(plans / "manifest.json", manifest)
            vdir = verdicts / "bfme-mq-verdict-77-1-0"
            rdir = receipts / "bfme-mq-receipt-77-1-0"
            vdir.mkdir(); rdir.mkdir()
            common.write(vdir / "verdict.json", {
                "version": 1, "repo": common.REPO_ID, "number": 1, "base": BASE, "head": HEAD,
                "tree": TREE, "plan": plan_hash, "run": run, **ROLLOUT, **mq_report.GROUP_POLICY,
                "counts": {"gained": 0}, "functions": [],
                "report": {"kind": "infrastructure", "judged": 1, "messages": ["Worker crashed"]},
            })
            base_rec = {"object_verified": True, "blockers": [], "select_any_facts": {
                "verified": True, "providers": [], "candidates": [], "rejected_extras": 0,
                "independent_blockers": {"count": 0, "sha256": common.digest(common.encoded([]))},
                "has_non_extra_blockers": False,
            }}
            head_rec = dict(base_rec, objects_identical=True, unexplained_drift_units_ordinary=[],
                            unexplained_drift_units_strict=[], partial_conditional_rows=[],
                            partial_regressed=[], emitted_complete_rows=[])
            common.write(rdir / "receipt.json", {
                "schema": 1, "run": run,
                "binding": {"repo": common.REPO_ID, "number": 1, "base": BASE, "head": HEAD,
                            "tree": TREE, "plan": plan_hash},
                **ROLLOUT, "tables": {"base": {"src/a.cpp": base_rec}, "head": {"src/a.cpp": head_rec}},
                "independent_rules": [],
            })
            posted = []
            api = SimpleNamespace(status=lambda target, state, desc, context=None: posted.append((state, desc)))
            env = {"GITHUB_RUN_ID": "77", "GITHUB_RUN_ATTEMPT": "1",
                   "BFME_OBJECT_DRIFT_MODE": "report", "BFME_OBJECT_DRIFT_GENERATION": "1"}
            rc = mq_report.report_merge_group(plans, verdicts, receipts, env=env, api=api)
            self.assertEqual(rc, 1)
            self.assertEqual(posted[0][0], "failure")


if __name__ == "__main__":
    unittest.main()
