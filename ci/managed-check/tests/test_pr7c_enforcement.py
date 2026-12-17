"""PR-7c: live unit-anchored object drift with one partition-independent strict-versus-ordinary resolution, the
separate `Cleanup:` class and owner-gated attested drift bound through decision.json, the PR policy receipt, the
credential-isolated merge-queue attestation with exact 3-way `git merge-tree` attribution and live report rechecks,
and local precheck.py parity."""
from contextlib import redirect_stdout
import copy
import io
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[3]
CHECK = ROOT / "ci" / "managed-check"
JUDGE = ROOT / "tools" / "judge"
LOCAL = ROOT / "tools" / "local_check"
for _path in (Path(__file__).resolve().parent, JUDGE, ROOT / "ci" / "managed-nt2", CHECK):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import binary_model  # noqa: E402
import common  # noqa: E402
import compact_extras  # noqa: E402
import compare  # noqa: E402
import fork_admission  # noqa: E402
import github_io  # noqa: E402
import github_status  # noqa: E402
import merge_queue_attest as mq_attest  # noqa: E402
import merge_queue_plan as mq_plan  # noqa: E402
import merge_queue_report as mq_report  # noqa: E402
from test_comdat_pairing import build_coff_obj  # noqa: E402
from test_merge_queue import (GIT_ENV, GROUP_FIELDS, QUEUE_REF, make_repo, mq_env,  # noqa: E402
                              run_git)

REPORT = {"object_drift_mode": "report", "object_drift_generation": 1}
ENFORCE = {"object_drift_mode": "enforce", "object_drift_generation": 2}
RUN = {"id": "123456", "attempt": "1"}
BASE, HEAD, TREE, PLAN = "a" * 40, "b" * 40, "c" * 40, "d" * 64
F, G = "?f@@YAHH@Z", "?g@@YAHH@Z"


# --------------------------------------------------------------------------------------------------- fixtures
def coff(f_body=b"\x8b\x44\x24\x04\x40\xc3", g_body=b"\x8b\xc1\xc3"):
    return build_coff_obj([dict(symbol=F, data=f_body, selection=1), dict(symbol=G, data=g_body, selection=1)])


BASE_OBJ = coff()
EDITED_OBJ = coff(f_body=b"\x8b\x44\x24\x04\x83\xc0\x07\xc3")   # f's body changed
RIDE_ALONG_OBJ = coff(g_body=b"\x8b\xc2\xc3")                   # only g's (unedited, MATCH) body changed


def row(rva, status, pct=None, symbol=None):
    out = {"rva": "0x%08X" % rva, "status": status, "role": "owned"}
    if pct is not None:
        out["pct"] = pct
    if symbol:
        out["symbol"] = symbol
    if status == "MATCH":
        out.update(credited=True, proof="proven")
    return out


def outcome(rows, *, error=None):
    result = {"rows": [dict(r) for r in rows], "expected": [], "gates": [], "object_verified": True,
              "verification_blockers": [], "rejected_extras": []}
    if error:
        result["error"] = error
    return result


def fake_judge(tu="src/Unit.cpp", rows=()):
    import identity_index
    return SimpleNamespace(map_index=identity_index.map_index,
                           MAP={"objects": [{"object_id": "O1", "tu": tu}],
                                "rows": [dict(r, object="O1", accepted_names=[r["symbol"]]) for r in rows
                                         if r.get("symbol")]})


def paired(base_pct, head_pct, *, head_obj=EDITED_OBJ, edited=True, base_obj=BASE_OBJ):
    """The mandatory paired facts compare.py stores for one compiled pair (f PARTIAL, g MATCH)."""
    before = [row(0x1000, "PARTIAL", base_pct, F), row(0x2000, "MATCH", symbol=G)]
    after = [row(0x1000, "PARTIAL", head_pct, F), row(0x2000, "MATCH", symbol=G)]
    with tempfile.TemporaryDirectory() as tmp:
        a, b = Path(tmp) / "base.obj", Path(tmp) / "head.obj"
        a.write_bytes(base_obj)
        b.write_bytes(head_obj)
        fields = compare.paired_fields(fake_judge(rows=before), "src/Unit.cpp", outcome(before), outcome(after), a, b,
                                       edited_scope={0x1000} if edited else None)
    return fields


def record(identical=False, ordinary=(), strict=(), conditional=(), partial=(), error=False):
    rec = {"objects_identical": identical,
           "unexplained_drift_units_ordinary": None if ordinary is None else list(ordinary),
           "unexplained_drift_units_strict": None if strict is None else list(strict),
           "partial_conditional_rows": None if conditional is None else list(conditional),
           "partial_regressed": list(partial), "emitted_complete_rows": []}
    if error:
        rec.update(error=True, objects_identical=None, unexplained_drift_units_ordinary=None,
                   unexplained_drift_units_strict=None, partial_conditional_rows=None)
    return rec


def resolve(tables, *, gained=1, cleanup="none", policy="ordinary", mode="enforce", base=None, **scopes):
    return compact_extras.evaluate_object_drift(tables, total_gained=gained, cleanup_class=cleanup,
                                                drift_policy=policy, object_drift_mode=mode, base_tables=base,
                                                **scopes)


# ----------------------------------------------------------------------- Item 1: the one drift resolution
class LiveDriftFactsTests(unittest.TestCase):
    def test_paired_fields_carry_both_explanations_while_objects_exist(self):
        for head_pct, ordinary_ok, strict_ok in ((98.0, True, False), (97.9, True, False), (98.1, True, True)):
            with self.subTest(head=head_pct):
                fields = paired(98.0, head_pct)
                compact_extras.check_paired_fields(fields)
                self.assertIs(fields["objects_identical"], False)
                self.assertEqual(fields["unexplained_drift_units_ordinary"] == [], ordinary_ok)
                self.assertEqual(fields["unexplained_drift_units_strict"] == [], strict_ok)
                conditional, = fields["partial_conditional_rows"]
                self.assertEqual((conditional["rva"], conditional["base_tenths"], conditional["head_tenths"],
                                  conditional["body_changed"], conditional["in_edited_scope"]),
                                 (0x1000, 980, round(head_pct * 10), True, True))
        # An unedited PARTIAL body rewrite at an equal score is unexplained in both modes.
        fields = paired(98.0, 98.0, edited=False)
        self.assertTrue(fields["unexplained_drift_units_ordinary"] and fields["unexplained_drift_units_strict"])
        # Identical objects: identity, empty drift, and conditional rows that say nothing changed.
        fields = paired(98.0, 98.0, head_obj=BASE_OBJ)
        self.assertEqual((fields["objects_identical"], fields["unexplained_drift_units_ordinary"],
                          fields["unexplained_drift_units_strict"]), (True, [], []))
        self.assertFalse(fields["partial_conditional_rows"][0]["body_changed"])

    def test_missing_object_and_comparator_fault(self):
        before = [row(0x1000, "PARTIAL", 50.0, F)]
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "a.obj"
            a.write_bytes(BASE_OBJ)
            fields = compare.paired_fields(fake_judge(rows=before), "src/Unit.cpp", outcome(before),
                                           outcome(before, error="C2065"), a, None)
            self.assertEqual([fields[k] for k in compact_extras.PAIRED_FIELDS[:4]], [None] * 4)
            compact_extras.check_paired_fields(fields | {"error": "C2065"})
            b = Path(tmp) / "b.obj"
            b.write_bytes(RIDE_ALONG_OBJ)
            with patch.object(binary_model, "compare_object_drift", side_effect=KeyError("bug")), \
                    patch("sys.stderr", new_callable=io.StringIO):
                fault = compare.paired_fields(fake_judge(rows=before), "src/Unit.cpp", outcome(before),
                                              outcome(before), a, b)
            self.assertEqual((fault["objects_identical"], fault["unexplained_drift_units_strict"],
                              fault["partial_conditional_rows"]), (False, [compare.DRIFT_FAULT], None))
            compact_extras.check_paired_fields(fault)
            with patch.object(binary_model, "compare_object_drift", side_effect=KeyError("bug")), \
                    patch("sys.stderr", new_callable=io.StringIO):
                same = compare.paired_fields(fake_judge(rows=before), "src/Unit.cpp", outcome(before),
                                             outcome(before), a, a)
            self.assertEqual((same["objects_identical"], same["unexplained_drift_units_ordinary"]), (True, []))

    def test_comparator_receives_ledger_rows_rows_scope_and_headers(self):
        seen = {}

        def spy(base, head, **kw):
            seen.update(kw)
            return binary_model.compare_object_drift(base, head, **kw)
        before = [row(0x1000, "PARTIAL", 50.0, F)]
        judge = fake_judge(rows=before)
        with tempfile.TemporaryDirectory() as tmp, patch.object(binary_model, "compare_object_drift", spy):
            job = Path(tmp) / "head"
            (job / "obj").mkdir(parents=True)
            (job / "include").mkdir()
            (job / "include" / "Mid.h").write_bytes(b"class Mid : public Base { };\n")
            sdk = Path(tmp) / "sdk.h"
            sdk.write_text("class Sdk { };\n", encoding="utf-8")
            head_obj = job / "obj" / "src_Unit.cpp.obj"
            head_obj.write_bytes(EDITED_OBJ)
            head_obj.with_suffix(".obj.includes.json").write_text(
                json.dumps(sorted([str(job / "include" / "Mid.h"), str(sdk)])), encoding="utf-8")
            base_obj = Path(tmp) / "base.obj"
            base_obj.write_bytes(BASE_OBJ)
            headers = compare.head_header_texts(job, head_obj)
            self.assertEqual(headers, {"include/Mid.h": "class Mid : public Base { };\n"})
            emitted = dict(outcome(before), expected=[row(0x5000, "MISSING")])
            compare.paired_fields(judge, "src/Unit.cpp", outcome(before), emitted,
                                  base_obj, head_obj, edited_scope=compare.tu_scope(
                                      [("src/Unit.cpp", 0x1000), ("src/Other.cpp", 0x9000), ("src/Unit.cpp", None)],
                                      "src/Unit.cpp"), head_headers=headers)
        self.assertIs(seen["ledger_rows"], judge.MAP["rows"])
        self.assertEqual(seen["edited_scope"], frozenset({0x1000}))
        self.assertEqual(seen["head_headers"], headers)
        self.assertEqual([r["rva"] for r in seen["head_rows"]], ["0x00001000", "0x00005000"])
        self.assertIsNone(compare.head_header_texts(Path(tempfile.gettempdir()), None))

    def test_transport_units_and_emitted_statuses_are_accepted(self):
        units = compact_extras.transport_units(["C|.text|?f@@YAHH@Z#1", "unreadable object", "x" * 600,
                                                ("BAD", 3), "C|.text|?f@@YAHH@Z#1"])
        self.assertEqual(len(units), 4)
        self.assertEqual(units, sorted(units))
        self.assertTrue(all(u == "C|.text|?f@@YAHH@Z#1" or u.startswith("#") for u in units))
        rec = record(ordinary=units, strict=units, conditional=[{
            "role": "comdat", "rva": 0x3000, "body_changed": True, "symbol_sha256": None,
            "base_status": "PARTIAL", "head_status": "WRONG_RELOCATION", "base_tenths": 500, "head_tenths": None,
            "in_edited_scope": False, "explained_ordinary": True, "explained_strict": False}])
        compact_extras.check_paired_fields(rec)
        with self.assertRaises(ValueError):
            compact_extras.check_paired_fields(record(identical=True, ordinary=["x"], strict=[]))
        many = compact_extras.transport_units(f"C|.text|u{i}#1" for i in range(5000))
        self.assertEqual(len(many), compact_extras.MAX_UNITS)

    def test_plan_policy_binds_policy_to_route(self):
        plan = {"drift_policy": "ordinary", "cleanup_class": "none", "identity_strict_tus": [],
                "trusted_attested_tus": [], "class_b_tus": []}
        self.assertEqual(compare.plan_policy(plan), {"drift_policy": "ordinary", "cleanup_class": "none"})
        for bad in (dict(plan, sharded=True), dict(plan, drift_policy="merge-group", cleanup_class="merge-group"),
                    {k: v for k, v in plan.items() if k != "class_b_tus"}, dict(plan, class_b_tus=["b", "a"]),
                    dict(plan, drift_policy="class-A"), {k: v for k, v in plan.items() if k != "drift_policy"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                compare.plan_policy(bad)
        group = dict(plan, drift_policy="merge-group", cleanup_class="merge-group", sharded=True)
        self.assertEqual(compare.plan_policy(group)["drift_policy"], "merge-group")


class DriftResolutionTests(unittest.TestCase):
    """compact_extras.evaluate_object_drift: one resolution once the complete gain is known."""

    TABLES = {"src/A.cpp": record(ordinary=[], strict=["C|.text|?f#1"]),        # a strict-only unexplained unit
              "src/B.cpp": record(identical=True),
              "src/C.cpp": record(ordinary=[], strict=[])}

    def test_strict_only_on_zero_gain_or_class_b(self):
        self.assertEqual(resolve(self.TABLES, gained=1)["rules"], set())
        zero = resolve(self.TABLES, gained=0)
        self.assertEqual((zero["rules"], zero["per_unit"]), ({"object-drift"}, {"src/A.cpp": ["object-drift"]}))
        self.assertEqual(resolve(self.TABLES, gained=5, cleanup="class-B")["per_unit"], {"src/A.cpp": ["object-drift"]})
        self.assertEqual(resolve(self.TABLES, gained=5, class_b_tus=["src/A.cpp"])["violations"], 1)
        self.assertEqual(resolve(self.TABLES, gained=5, class_b_tus=["src/C.cpp"])["violations"], 0)
        # Report mode records the same violation and refuses nothing.
        report = resolve(self.TABLES, gained=0, mode="report")
        self.assertEqual((report["rules"], report["per_unit"], report["violations"]), (set(), {}, 1))
        self.assertIn("src/A.cpp", report["hints"][0])

    def test_strict_needs_conditional_rows_and_ordinary_needs_no_units(self):
        tables = {"src/A.cpp": record(ordinary=[], strict=[], conditional=None)}
        self.assertEqual(resolve(tables, gained=1)["violations"], 0)
        self.assertEqual(resolve(tables, gained=0)["violations"], 1)
        tables = {"src/A.cpp": record(ordinary=["C|.text|?g#1"], strict=["C|.text|?g#1"])}
        self.assertEqual(resolve(tables, gained=3)["findings"][0]["reason"], "ordinary")

    def test_identity_policy_refuses_any_object_change_even_on_a_partial_edit(self):
        tables = {"src/A.cpp": record(ordinary=[], strict=[]), "src/B.cpp": record(identical=True)}
        for policy in ("class-A", "class-C"):
            with self.subTest(policy=policy):
                result = resolve(tables, gained=3, policy=policy, cleanup=policy)
                self.assertEqual(result["per_unit"], {"src/A.cpp": ["object-drift"]})
                self.assertFalse(result["all_objects_identical"])
        self.assertEqual(resolve(tables, gained=3, identity_strict_tus=["src/B.cpp"])["violations"], 0)
        self.assertEqual(resolve(tables, gained=3, identity_strict_tus=["src/A.cpp"])["violations"], 1)
        same = {"src/A.cpp": record(identical=True)}
        self.assertTrue(resolve(same, policy="class-A", cleanup="class-A")["all_objects_identical"])

    def test_attested_waives_drift_and_records_its_use(self):
        tables = {"src/A.cpp": record(ordinary=["C|.text|?f#1"], strict=["C|.text|?f#1"])}
        result = resolve(tables, gained=0, policy="attested", cleanup="attested-drift")
        self.assertEqual((result["violations"], result["trusted_drift_used"]), (0, True))
        result = resolve(tables, gained=0, trusted_attested_tus=["src/A.cpp"])
        self.assertEqual((result["violations"], result["trusted_drift_used"]), (0, True))
        clean = resolve({"src/A.cpp": record(identical=True)}, policy="attested", cleanup="attested-drift")
        self.assertFalse(clean["trusted_drift_used"])
        partial = {"src/A.cpp": record(ordinary=[], strict=[], partial=[["0x00001000", "drop", 500, "PARTIAL", 400]])}
        self.assertTrue(resolve(partial, policy="attested", cleanup="attested-drift")["trusted_drift_used"])
        # Zero-gain attested batch waiving strict-only drift still records trusted_drift_used.
        strict_only = {"src/A.cpp": record(ordinary=[], strict=["C|.text|?p#1"])}
        self.assertTrue(resolve(strict_only, gained=0, policy="attested", cleanup="attested-drift")["trusted_drift_used"])
        # Inconsistent unexplained partial_conditional_rows fail closed even if unit lists are empty.
        bad_cond = {"src/A.cpp": record(ordinary=[], strict=[], conditional=[{
            "role": "owned", "rva": 0x401000, "body_changed": True, "symbol_sha256": None,
            "base_status": "PARTIAL", "head_status": "PARTIAL", "base_tenths": 980, "head_tenths": 980,
            "in_edited_scope": True, "explained_ordinary": True, "explained_strict": False,
        }])}
        self.assertEqual(resolve(bad_cond, gained=0, cleanup="class-B")["per_unit"], {"src/A.cpp": ["object-drift"]})

    def test_missing_facts_fail_closed_and_compile_errors(self):
        missing = {"src/A.cpp": record(identical=False, ordinary=None, strict=None, conditional=None)}
        for policy, cleanup in (("ordinary", "none"), ("attested", "attested-drift"), ("class-A", "class-A")):
            with self.subTest(policy=policy):
                result = resolve(missing, policy=policy, cleanup=cleanup)
                self.assertEqual(result["findings"][0]["reason"], "missing")
        errored = {"src/A.cpp": record(error=True)}
        self.assertEqual(resolve(errored, gained=0, policy="class-A", cleanup="class-A")["violations"], 0)
        no_base = {"src/A.cpp": record(identical=None, ordinary=None, strict=None, conditional=None)}
        base = {"src/A.cpp": {"error": True}}
        self.assertEqual(resolve(no_base, base=base)["violations"], 0)
        self.assertEqual(resolve(no_base, base=base, gained=0, cleanup="class-B")["violations"], 0)
        self.assertEqual(resolve(no_base, base=base, policy="class-C", cleanup="class-C")["findings"][0]["reason"],
                         "base-error")
        for bad in (dict(gained=-1), dict(gained=True), dict(mode="off")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                resolve(self.TABLES, **bad)

    def test_partition_independent_over_shards_orders_and_shared_units(self):
        rng = random.Random(7)
        tus = {f"src/U{i}.cpp": record(ordinary=[] if i % 3 else ["C|.text|?h#1"],
                                       strict=[] if i % 2 else ["C|.text|?h#1"]) for i in range(16)}
        for gained, cleanup, scopes in ((0, "none", {}), (4, "none", {}), (4, "class-B", {}),
                                        (4, "merge-group", {"class_b_tus": ["src/U1.cpp", "src/U4.cpp"]})):
            expected = resolve(tus, gained=gained, cleanup=cleanup, **scopes)
            for shards in (1, 2, 8):
                names = list(tus)
                rng.shuffle(names)
                parts = [names[i::shards] for i in range(shards)]
                joined = {}
                for part in reversed(parts):
                    joined.update({tu: tus[tu] for tu in part})
                with self.subTest(gained=gained, cleanup=cleanup, shards=shards):
                    result = resolve(joined, gained=gained, cleanup=cleanup, **scopes)
                    self.assertEqual((result["rules"], result["per_unit"], result["findings"]),
                                     (expected["rules"], expected["per_unit"], expected["findings"]))

    def test_partial_98_under_gain_and_class_b(self):
        """98.0 -> 98.0 / 97.9 / 98.1 on an edited PARTIAL body: a GAIN change passes all three; Class B (or zero
        gain) passes only the strict increase, for the narrow, wide and merge-group resolution alike."""
        for head_pct, class_b_ok in ((98.0, False), (97.9, False), (98.1, True)):
            tables = {"src/Unit.cpp": paired(98.0, head_pct)}
            with self.subTest(head=head_pct):
                self.assertEqual(resolve(tables, gained=1)["violations"], 0)
                self.assertEqual(resolve(tables, gained=1, cleanup="class-B")["violations"] == 0, class_b_ok)
                self.assertEqual(resolve(tables, gained=0)["violations"] == 0, class_b_ok)
                self.assertEqual(resolve(tables, gained=7, cleanup="merge-group", policy="merge-group",
                                         class_b_tus=["src/Unit.cpp"])["violations"] == 0, class_b_ok)
        # MISSING -> PARTIAL (a first-cut body) is a strict increase.
        before = [row(0x1000, "MISSING"), row(0x2000, "MATCH", symbol=G)]
        after = [row(0x1000, "PARTIAL", 40.0, F), row(0x2000, "MATCH", symbol=G)]
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a.obj", Path(tmp) / "b.obj"
            a.write_bytes(build_coff_obj([dict(symbol=G, data=b"\x8b\xc1\xc3", selection=1)]))
            b.write_bytes(BASE_OBJ)
            fields = compare.paired_fields(fake_judge(rows=after), "src/Unit.cpp", outcome(before), outcome(after),
                                           a, b)
        self.assertEqual(resolve({"src/Unit.cpp": fields}, gained=0, cleanup="class-B")["violations"], 0)

    def test_resolved_rules_and_group_receipts_never_lock_in_object_drift(self):
        self.assertIn("object-drift", compact_extras.RESOLVED_RULES)
        base = {"object_verified": True, "blockers": [], "select_any_facts": {
            "verified": True, "providers": [], "candidates": [], "rejected_extras": 0,
            "independent_blockers": {"count": 0, "sha256": common.digest(b"[]")}, "has_non_extra_blockers": False}}
        receipt = {"schema": 1, "run": RUN, "binding": {"plan": PLAN}, **REPORT,
                   "tables": {"base": {"src/A.cpp": base}, "head": {"src/A.cpp": base | record()}},
                   "independent_rules": ["object-drift"]}
        with self.assertRaises(ValueError):
            compact_extras.check_group_receipt(receipt, run=RUN, binding={"plan": PLAN}, rollout=REPORT)
        # A parent compile error travels as a bare flag, so the group knows the pair has no base object.
        parent = compact_extras.receipt_record(dict(base, error="C2065: x"), "parent")
        self.assertIs(parent["error"], True)
        good = dict(receipt, independent_rules=[], tables={"base": {"src/A.cpp": parent},
                                                           "head": {"src/A.cpp": base | record()}})
        compact_extras.check_group_receipt(good, run=RUN, binding={"plan": PLAN}, rollout=REPORT)

    def test_make_report_resolves_once_and_never_on_a_shard(self):
        source = (CHECK / "compare.py").read_text(encoding="utf-8")
        body = source[source.index("def make_report("):source.index("def bounded_partials(")]
        self.assertIn('drift = resolve_object_drift(plan, rollout, old, new, counts["gained"])', body)
        self.assertIn('if plan.get("sharded") is not True:\n        rules |= drift["rules"]', body)
        self.assertLess(body.index("resolve_object_drift("), body.index('"kind": "regression" if rules else "ok"'))
        main = source[source.index("def main(admission, out):"):]
        self.assertIn("drift_summary(details[\"object_drift\"])", main)
        self.assertLess(main.index("edited_items(git, judge"), main.index("paired_fields("))
        wide = (CHECK / "wide.py").read_text(encoding="utf-8")
        self.assertIn('drift_summary(details["object_drift"])', wide)
        self.assertIn("edited_scope=tu_scope(edited_keys(), path)", wide)
        report = (CHECK / "merge_queue_report.py").read_text(encoding="utf-8")
        self.assertIn("evaluate_object_drift(", report)

    def test_drift_summary_is_bounded_and_source_free(self):
        tables = {f"src/U{i:02d}.cpp": record(ordinary=["C|.text|?x#1"], strict=["C|.text|?x#1"]) for i in range(40)}
        summary = compare.drift_summary(resolve(tables, gained=1))
        self.assertEqual(set(summary), {"all_objects_identical", "trusted_drift_used", "object_drift_violations"})
        self.assertEqual(len(summary["object_drift_violations"]), 16)
        self.assertEqual(set(summary["object_drift_violations"][0]), {"path", "policy", "reason", "units"})


# ------------------------------------------------------------- Item 2: Cleanup class and attested drift
def batch_pr(*, body="", labels=("trusted-batch",), association="OWNER", same_repo=True, number=410, head=HEAD):
    return {"number": number, "state": "open", "draft": False, "body": body, "author_association": association,
            "user": {"id": 1760627, "login": "Ancalgonn"},
            "labels": [{"name": name} for name in labels],
            "base": {"ref": "main", "repo": {"id": common.REPO_ID}},
            "head": {"sha": head, "repo": {"id": common.REPO_ID if same_repo else 999}}}


def label_event(tmp, pr, *, action="labeled", label="boat-ok"):
    """A pull_request_target event payload in its own file (one per call)."""
    path = Path(tmp) / f"event-{len(list(Path(tmp).iterdir()))}.json"
    path.write_text(json.dumps({"action": action, "label": {"name": label}, "pull_request": pr}), encoding="utf-8")
    return path


def owner_env(event_path, **extra):
    return {"GITHUB_EVENT_NAME": "pull_request_target", "GITHUB_EVENT_PATH": str(event_path),
            "GITHUB_ACTOR_ID": "1760627", "BFME_TRIGGERING_ACTOR": "Ancalgonn"} | extra


class CleanupClassTests(unittest.TestCase):
    def test_trailer_parsing(self):
        parse = fork_admission.parse_cleanup_trailer
        for token in fork_admission.CLEANUP_TOKENS:
            self.assertEqual(parse(f"Text\n\nCleanup: {token}\n"), token)
            self.assertEqual(parse(f"Cleanup:{token}  \r\nmore"), token)
        self.assertEqual(parse("Cleanup: class-B\nCleanup: class-B\n"), "class-B")
        for body in ("Cleanup: class-A\nCleanup: class-B", "Cleanup: class-a", "Cleanup: class-D", "  Cleanup: class-A",
                     "cleanup: class-A", "Cleanup: class-A extra", "", None, 7, "Cleanup:"):
            with self.subTest(body=body):
                self.assertIsNone(parse(body))

    def test_classify_policy_owner_gate(self):
        classify = fork_admission.classify_policy
        dispatch = {"GITHUB_EVENT_NAME": "repository_dispatch", "GITHUB_ACTOR_ID": "41898282",
                    "BFME_TRIGGERING_ACTOR": "github-actions[bot]"}
        for body, expected in (("Cleanup: class-A", ("class-A", "class-A")), ("Cleanup: class-C", ("class-C", "class-C")),
                               ("Cleanup: class-B", ("ordinary", "class-B")),
                               ("Cleanup: promote", ("ordinary", "promote")), ("", ("ordinary", "none"))):
            self.assertEqual(classify(batch_pr(body=body), dispatch), expected)
        attested = "Cleanup: attested-drift"
        with tempfile.TemporaryDirectory() as tmp:
            pr = batch_pr(body=attested, labels=("trusted-batch", "boat-ok"))
            event = label_event(tmp, pr)
            self.assertEqual(classify(pr, owner_env(event)), ("attested", "attested-drift"))
            for role in ("MEMBER", "COLLABORATOR"):
                member = dict(pr, author_association=role)
                self.assertEqual(classify(member, owner_env(label_event(tmp, member))), ("attested", "attested-drift"))
            refused = {
                "collaborator label": (pr, owner_env(event, GITHUB_ACTOR_ID="555", BFME_TRIGGERING_ACTOR="helper")),
                "owner re-run of a collaborator label": (pr, owner_env(event, GITHUB_ACTOR_ID="555")),
                "bot re-dispatch": (pr, dispatch),
                "self-attested (no owner label event)": (pr, owner_env(label_event(tmp, pr, action="synchronize"))),
                "other label event": (pr, owner_env(label_event(tmp, pr, label="trusted-batch"))),
                "boat-ok removed": (batch_pr(body=attested), owner_env(event)),
                "bare trusted-batch": (batch_pr(labels=("trusted-batch", "boat-ok")), owner_env(event)),
                "no trusted-batch label": (batch_pr(body=attested, labels=("boat-ok",)), owner_env(event)),
                "fork": (batch_pr(body=attested, labels=("trusted-batch", "boat-ok"), same_repo=False),
                         owner_env(event)),
                "contributor": (batch_pr(body=attested, labels=("trusted-batch", "boat-ok"), association="CONTRIBUTOR"),
                                owner_env(event)),
            }
            for name, (candidate, env) in refused.items():
                with self.subTest(case=name):
                    self.assertEqual(classify(candidate, env), ("ordinary", "none"))

    def test_authority_attaches_policy_on_every_path(self):
        binding = {"number": 410, "base": BASE, "head": HEAD, "event_association": "OWNER"}
        auto = {"BFME_AUTO_ADMISSION": "yes", "BFME_PR_COMPACT": "yes", "GITHUB_EVENT_NAME": "repository_dispatch",
                "GITHUB_ACTOR_ID": "41898282", "BFME_TRIGGERING_ACTOR": "github-actions[bot]",
                "GITHUB_RUN_ATTEMPT": "1", "GITHUB_RUN_ID": "9"}
        with tempfile.TemporaryDirectory() as tmp:
            pr = batch_pr(body="Cleanup: attested-drift", labels=("trusted-batch", "boat-ok"))
            direct = fork_admission.authority(pr, binding, owner_env(label_event(tmp, pr), **{
                "BFME_AUTO_ADMISSION": "yes", "BFME_PR_COMPACT": "yes"}))
            self.assertEqual((direct["approved"], direct["drift_policy"], direct["cleanup_class"]),
                             (True, "attested", "attested-drift"))
        automatic = fork_admission.authority(batch_pr(body="Cleanup: class-B"), binding, auto)
        self.assertTrue(automatic["automatic_pending"])
        self.assertEqual((automatic["drift_policy"], automatic["cleanup_class"]), ("ordinary", "class-B"))
        nobody = fork_admission.authority({"head": {}}, binding, auto)
        self.assertEqual(nobody, {"approved": False, "drift_policy": "ordinary", "cleanup_class": "none"})
        disabled = fork_admission.authority(batch_pr(body="Cleanup: class-C"), binding, {})
        self.assertEqual((disabled["approved"], disabled["drift_policy"]), (False, "class-C"))

    def test_check_policy_and_decision_four_fields(self):
        check = fork_admission.check_policy
        self.assertEqual(check({"drift_policy": "class-A", "cleanup_class": "class-A"}),
                         {"drift_policy": "class-A", "cleanup_class": "class-A"})
        for bad in ({}, {"drift_policy": "ordinary"}, {"drift_policy": "class-A", "cleanup_class": "class-B"},
                    {"drift_policy": "attested", "cleanup_class": "none"}, {"drift_policy": "x", "cleanup_class": "none"},
                    {"drift_policy": "ordinary", "cleanup_class": "attested-drift"}, None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check(bad)
        with self.assertRaises(ValueError):
            check({"drift_policy": "ordinary", "cleanup_class": "none"},
                  {"drift_policy": "ordinary", "cleanup_class": "class-B"})
        binding = {"number": 7, "base": BASE, "head": HEAD}
        decision = {"version": 1, "repo": common.REPO_ID, "number": 7, "base": BASE, "head": HEAD, "tree": TREE,
                    "kind": "compile", "plan": PLAN, "automatic_author": 9, **REPORT,
                    "drift_policy": "ordinary", "cleanup_class": "none"}
        self.assertTrue(fork_admission.decision_matches(decision, binding))
        self.assertEqual(fork_admission.POLICY_FIELDS,
                         ("drift_policy", "cleanup_class", "object_drift_mode", "object_drift_generation"))
        for name in fork_admission.POLICY_FIELDS:
            missing = dict(decision)
            del missing[name]
            with self.subTest(missing=name):
                self.assertFalse(fork_admission.decision_matches(missing, binding))
        for bad in ({"drift_policy": "merge-group", "cleanup_class": "merge-group"}, {"cleanup_class": "class-B",
                    "drift_policy": "class-A"}, {"drift_policy": "attested"}):
            with self.subTest(bad=bad):
                self.assertFalse(fork_admission.decision_matches(decision | bad, binding))
        self.assertTrue(fork_admission.decision_matches(decision | {"drift_policy": "class-C",
                                                                    "cleanup_class": "class-C"}, binding))

    def test_policy_current_rechecks_body_labels_role_and_owner(self):
        decision = {"drift_policy": "class-A", "cleanup_class": "class-A"}
        env = {"GITHUB_EVENT_NAME": "repository_dispatch"}
        self.assertTrue(fork_admission.policy_current(batch_pr(body="Cleanup: class-A"), decision, env))
        for body in ("Cleanup: class-B", "", "Cleanup: class-A\nCleanup: class-C"):
            with self.subTest(body=body):
                self.assertFalse(fork_admission.policy_current(batch_pr(body=body), decision, env))
        with tempfile.TemporaryDirectory() as tmp:
            pr = batch_pr(body="Cleanup: attested-drift", labels=("trusted-batch", "boat-ok"))
            env = owner_env(label_event(tmp, pr))
            attested = {"drift_policy": "attested", "cleanup_class": "attested-drift"}
            self.assertTrue(fork_admission.policy_current(pr, attested, env))
            for name, live in (("boat-ok removed", batch_pr(body="Cleanup: attested-drift")),
                               ("trusted-batch removed", batch_pr(body="Cleanup: attested-drift", labels=("boat-ok",))),
                               ("class edited", batch_pr(body="Cleanup: class-B",
                                                         labels=("trusted-batch", "boat-ok"))),
                               ("role changed", dict(pr, author_association="CONTRIBUTOR"))):
                with self.subTest(case=name):
                    self.assertFalse(fork_admission.policy_current(live, attested, env))


class IntakeBindingTests(unittest.TestCase):
    def run_intake(self, root, event_extra, *, env_extra=None):
        import intake
        from test_merge_queue import commit_queue
        files = {"include/Foo.h": "#define VALUE 1\n", "src/A.cpp": '#include "Foo.h"\nint a() { return VALUE; }\n',
                 "src/B.cpp": '#include "Foo.h"\nint b() { return VALUE; }\n',
                 "expected/A.cpp.json": "{}\n", "expected/B.cpp.json": "{}\n"}
        work, remote, base = make_repo(root, files)
        head = commit_queue(work, remote, {"include/Foo.h": "#define VALUE 2\n"})
        receive = root / "receive"
        receive.mkdir()
        run_git(root, "clone", "-q", "--bare", str(remote), str(receive / "source.git"))
        common.write(receive / "event.json", {"base": base, "head": head, "number": 42, "login": "test", "uid": 1,
                                              "approved": True} | event_extra)
        out = root / "plan"
        env = {"GITHUB_OUTPUT": str(root / "output"), "BFME_OBJECT_DRIFT_MODE": "report",
               "BFME_OBJECT_DRIFT_GENERATION": "1"} | (env_extra or {})
        with patch.dict(os.environ, env):
            os.environ.pop("BFME_PROVIDER_STATE", None)
            intake.main(receive, out)
        return common.read(out / "plan.json"), common.read(out / "decision.json"), out

    def test_policy_and_unit_sets_are_bound_before_the_plan_hash(self):
        cases = {("ordinary", "none"): ([], [], []), ("class-A", "class-A"): (["A", "B"], [], []),
                 ("class-C", "class-C"): (["A", "B"], [], []), ("ordinary", "class-B"): ([], [], ["A", "B"]),
                 ("attested", "attested-drift"): ([], ["A", "B"], []), ("ordinary", "promote"): ([], [], [])}
        for (policy, cleanup), (identity, attested, class_b) in cases.items():
            with self.subTest(policy=policy, cleanup=cleanup), tempfile.TemporaryDirectory() as tmp:
                plan, decision, out = self.run_intake(Path(tmp), {"drift_policy": policy, "cleanup_class": cleanup})
                paths = lambda names: [f"src/{n}.cpp" for n in names]  # noqa: E731
                self.assertEqual((plan["identity_strict_tus"], plan["trusted_attested_tus"], plan["class_b_tus"]),
                                 (paths(identity), paths(attested), paths(class_b)))
                for name in fork_admission.POLICY_FIELDS:
                    self.assertEqual(decision[name], plan[name])
                self.assertEqual(decision["plan"], common.digest((out / "plan.json").read_bytes()))
                self.assertEqual(compare.plan_policy(plan), {"drift_policy": policy, "cleanup_class": cleanup})

    def test_missing_or_merge_group_policy_fails_closed(self):
        for extra in ({}, {"drift_policy": "ordinary"}, {"drift_policy": "class-A", "cleanup_class": "class-B"},
                      {"drift_policy": "merge-group", "cleanup_class": "merge-group"}):
            with self.subTest(event=extra), tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
                self.run_intake(Path(tmp), extra)


class PublishPolicyTests(unittest.TestCase):
    """github_io.publish: the PR policy receipt and the live policy recheck before any success."""

    def publish(self, *, pr, decision_policy=("ordinary", "none"), verdict_kind="ok", event=None, env_extra=None,
                verdict_extra=None, decision_drop=(), decision_extra=None):
        from test_disjoint_ancestor_publish import StubGitHub
        StubGitHub.posted = []
        StubGitHub.responses = {f"pulls/{pr['number']}": pr, "git/ref/heads/main": {"object": {"sha": BASE}}}
        policy = {"drift_policy": decision_policy[0], "cleanup_class": decision_policy[1], **REPORT}
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            adm, res, rep = tmp / "adm", tmp / "res", tmp / "report"
            adm.mkdir()
            res.mkdir()
            event_path = event or (tmp / "event.json")
            if event is None:
                event_path.write_text(json.dumps({"action": "synchronize", "pull_request": pr}), encoding="utf-8")
            decision = {"version": 1, "repo": common.REPO_ID, "number": pr["number"], "base": BASE, "head": HEAD,
                        "tree": TREE, "plan": PLAN, "kind": "compile", **policy} | (decision_extra or {})
            for name in decision_drop:
                del decision[name]
            (adm / "decision.json").write_text(json.dumps(decision), encoding="utf-8")
            verdict = {"version": 1, "repo": common.REPO_ID, "number": pr["number"], "base": BASE, "head": HEAD,
                       "tree": TREE, "plan": PLAN, "report": {"kind": verdict_kind, "messages": [], "judged": 1},
                       "counts": {}, "functions": [], **policy, "all_objects_identical": True,
                       "trusted_drift_used": False} | (verdict_extra or {})
            (res / "verdict.json").write_text(json.dumps(verdict), encoding="utf-8")
            env = {"GITHUB_REPOSITORY": common.REPO, "GITHUB_REPOSITORY_ID": str(common.REPO_ID),
                   "GITHUB_REF": "refs/heads/main", "GITHUB_SHA": BASE, "GITHUB_EVENT_NAME": "pull_request_target",
                   "GITHUB_EVENT_PATH": str(event_path), "GITHUB_RUN_ID": "999001", "GITHUB_RUN_ATTEMPT": "1",
                   "GITHUB_ACTOR_ID": "1760627", "BFME_TRIGGERING_ACTOR": "Ancalgonn",
                   "BFME_AUTO_ADMISSION": "yes", "BFME_PR_COMPACT": "yes", "BFME_AUTOMATIC_CLAIM": "",
                   "BFME_OBJECT_DRIFT_MODE": "report", "BFME_OBJECT_DRIFT_GENERATION": "1",
                   "GITHUB_OUTPUT": str(tmp / "output"), "GITHUB_STEP_SUMMARY": str(tmp / "summary"),
                   "MANAGED_PUBLIC_REPORT": str(rep)} | (env_extra or {})
            fake_quality = SimpleNamespace(quality_report=lambda base, head, record: "report")
            code = 0
            with patch.dict(os.environ, env, clear=False), patch.dict(sys.modules, {"quality_format": fake_quality}), \
                    patch.object(github_io, "GitHub", StubGitHub), redirect_stdout(io.StringIO()):
                try:
                    github_io.publish("finish", adm, res)
                except SystemExit as exc:
                    code = exc.code
                except github_status.Superseded:
                    code = 2
            receipt = common.read(rep / mq_attest.POLICY_RECEIPT) if (rep / mq_attest.POLICY_RECEIPT).is_file() else None
            return code, list(StubGitHub.posted), receipt

    def test_success_publishes_the_bounded_receipt_and_the_unchanged_status_text(self):
        pr = batch_pr(body="Cleanup: class-A")
        code, posted, receipt = self.publish(pr=pr, decision_policy=("class-A", "class-A"))
        self.assertEqual(code, 0)
        self.assertEqual(posted[0][1]["description"], f"BFME II comparison passed (main {BASE[:12]})")
        self.assertEqual(receipt, {"schema": 1, "pr": 410, "head": HEAD, "measured_base": BASE, "measured_tree": TREE,
                                   "plan_hash": PLAN, "drift_policy": "class-A", "cleanup_class": "class-A",
                                   **REPORT, "all_objects_identical": True, "trusted_drift_used": False})
        mq_attest.check_policy_receipt(receipt, pr=410, head=HEAD)
        # A refused verdict publishes failure without needing live recheck and never writes policy-receipt.json.
        code, posted, receipt = self.publish(pr=batch_pr(body="Cleanup: class-B"), decision_policy=("class-A", "class-A"),
                                             verdict_kind="regression")
        self.assertEqual((code, posted[0][1]["state"], receipt), (1, "failure", None))

    def test_same_head_body_edit_or_label_removal_is_superseded(self):
        for body, policy in (("Cleanup: class-A", ("ordinary", "none")), ("", ("class-A", "class-A")),
                             ("Cleanup: class-B", ("class-C", "class-C")), ("Cleanup: attested-drift",
                                                                          ("ordinary", "class-B"))):
            with self.subTest(body=body, policy=policy):
                code, posted, receipt = self.publish(pr=batch_pr(body=body), decision_policy=policy)
                self.assertEqual((code, posted, receipt), (2, [], None))
        with tempfile.TemporaryDirectory() as tmp:
            measured = batch_pr(body="Cleanup: attested-drift", labels=("trusted-batch", "boat-ok"))
            event = label_event(tmp, measured)
            code, posted, receipt = self.publish(pr=measured, decision_policy=("attested", "attested-drift"),
                                                 event=event)
            self.assertEqual((code, posted[0][1]["state"], receipt["drift_policy"]), (0, "success", "attested"))
            for live in (batch_pr(body="Cleanup: attested-drift"),
                         batch_pr(body="Cleanup: attested-drift", labels=("boat-ok",)),
                         batch_pr(body="Cleanup: class-B", labels=("trusted-batch", "boat-ok"))):
                with self.subTest(live=live["labels"], body=live["body"]):
                    code, posted, receipt = self.publish(pr=live, decision_policy=("attested", "attested-drift"),
                                                         event=event)
                    self.assertEqual((code, posted), (2, []))
            # A collaborator's run of the same label event is never attested.
            code, posted, _ = self.publish(pr=measured, decision_policy=("attested", "attested-drift"), event=event,
                                           env_extra={"GITHUB_ACTOR_ID": "555", "BFME_TRIGGERING_ACTOR": "helper"})
            self.assertEqual((code, posted), (2, []))

    def test_automatic_trusted_batch_rechecks_its_live_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            event = Path(tmp) / "dispatch.json"
            event.write_text(json.dumps({"action": "bfme-remeasure",
                                         "client_payload": {"number": 410, "head": HEAD, "base": BASE}}),
                             encoding="utf-8")
            bot = {"GITHUB_EVENT_NAME": "repository_dispatch", "GITHUB_ACTOR_ID": "41898282",
                   "BFME_TRIGGERING_ACTOR": "github-actions[bot]", "BFME_AUTOMATIC_CLAIM": "yes"}
            automatic = {"automatic_author": 1760627, "automatic_kind": "trusted-batch"}
            code, posted, receipt = self.publish(pr=batch_pr(), event=event, env_extra=bot, decision_extra=automatic)
            self.assertEqual((code, posted[0][1]["state"], receipt["cleanup_class"]), (0, "success", "none"))
            code, posted, _ = self.publish(pr=batch_pr(labels=()), event=event, env_extra=bot,
                                           decision_extra=automatic)
            self.assertEqual((code, posted), (2, []))
            # A bot dispatch never publishes attested drift, even for the owner's labeled batch.
            code, posted, _ = self.publish(pr=batch_pr(body="Cleanup: attested-drift", labels=("trusted-batch",
                                                                                               "boat-ok")),
                                           decision_policy=("attested", "attested-drift"), event=event,
                                           env_extra=bot, decision_extra=automatic)
            self.assertEqual((code, posted), (2, []))

    def test_missing_or_stale_policy_and_facts_refuse_publication(self):
        for name in fork_admission.POLICY_FIELDS:
            with self.subTest(missing=name), self.assertRaises(ValueError):
                self.publish(pr=batch_pr(), decision_drop=(name,))
        for extra in ({"all_objects_identical": None}, {"trusted_drift_used": "no"}, {"drift_policy": "class-A",
                                                                                      "cleanup_class": "class-A"}):
            with self.subTest(verdict=extra), self.assertRaises(ValueError):
                self.publish(pr=batch_pr(), verdict_extra=extra)
        with self.assertRaises(ValueError):
            self.publish(pr=batch_pr(), env_extra={"BFME_OBJECT_DRIFT_GENERATION": "2"})
        # Missing rollout variables in os.environ fail closed rather than skipping validation.
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("BFME_OBJECT_DRIFT_MODE", None)
            os.environ.pop("BFME_OBJECT_DRIFT_GENERATION", None)
            with self.assertRaises(ValueError):
                self.publish(pr=batch_pr(), env_extra={"BFME_OBJECT_DRIFT_MODE": "", "BFME_OBJECT_DRIFT_GENERATION": ""})


# ------------------------------------------------------------------- Item 3: merge-queue attestation
def receipt(number, head, *, policy="ordinary", cleanup="none", rollout=REPORT, identical=False, trusted=False):
    return {"schema": 1, "pr": number, "head": head, "measured_base": BASE, "measured_tree": TREE, "plan_hash": PLAN,
            "drift_policy": policy, "cleanup_class": cleanup, **rollout, "all_objects_identical": identical,
            "trusted_drift_used": trusted}


def constituent(number, head, *, cleanup="none", receipt_doc=None, state="success", batch=False, role="CONTRIBUTOR",
                boat_ok=False, status_id=None):
    status = None if state is None else {
        "id": status_id or 7000 + number, "state": state, "created_at": "2026-12-15T10:00:00Z",
        "target_url": f"https://github.com/{common.REPO}/actions/runs/{5000 + number}"}
    return {"pr": number, "head": head, "head_repo_id": common.REPO_ID if batch else 99, "author_association": role,
            "trusted_batch": batch, "boat_ok_label": boat_ok, "cleanup_class": cleanup, "status": status,
            "receipt": receipt_doc, "receipt_sha256": common.digest(common.encoded(receipt_doc)) if receipt_doc else None}


def bot_status(ident, state, stamp, *, creator=fork_admission.BOT_ID, context=common.CONTEXT, run=5000,
               description=None):
    if description is None:
        description = (f"BFME II comparison passed (main {BASE[:12]})" if state == "success"
                       else f"BFME II check refused this patch (main {BASE[:12]})")
    return {"id": ident, "state": state, "created_at": stamp, "context": context, "creator": {"id": creator},
            "description": description, "target_url": f"https://github.com/{common.REPO}/actions/runs/{run}"}


def report_zip(doc, *, name=mq_attest.POLICY_RECEIPT, extra=None):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("summary.md", "report\n")
        archive.writestr(name, json.dumps(doc))
        if extra:
            archive.writestr(*extra)
    return buffer.getvalue()


class FakeApi:
    def __init__(self, responses, zips=None, errors=None):
        self.responses, self.zips, self.errors, self.reads = responses, zips or {}, errors or {}, []

    def get(self, path):
        self.reads.append(path)
        if path in self.errors:
            raise self.errors[path]
        if path not in self.responses:
            raise mq_attest.NotFoundError(f"The GitHub API returned HTTP 404. ({path})")
        return copy.deepcopy(self.responses[path])

    call = get

    def artifact_zip(self, ident, checksum):
        data = self.zips[ident]
        if common.digest(data) != checksum:
            raise ValueError("The artifact ZIP differs from its GitHub digest.")
        return data


def attest_responses(number, pr_head, *, statuses, run_event="pull_request_target", doc=None, body="",
                     labels=(), run_path=mq_attest.MANAGED_WORKFLOW, attempt=2, commit="e" * 40, base=BASE,
                     run_status="completed", run_conclusion="success"):
    doc = doc if doc is not None else receipt(number, pr_head)
    data = report_zip(doc)
    responses = {
        f"commits?sha={commit}&per_page=100&page=1": [
            {"sha": commit, "commit": {"message": f"Fix things (#{number})\n\nbody"}, "parents": [{"sha": base}]}],
        f"commits/{commit}/pulls": [],
        f"pulls/{number}": batch_pr(number=number, head=pr_head, body=body, labels=labels),
        f"commits/{pr_head}/statuses?per_page=100&page=1": statuses,
        f"actions/runs/{5000}": {"id": 5000, "repository": {"id": common.REPO_ID}, "path": run_path,
                                 "run_attempt": attempt, "event": run_event, "status": run_status,
                                 "conclusion": run_conclusion,
                                 "head_sha": pr_head if run_event == "pull_request_target" else BASE},
        f"actions/runs/5000/artifacts?name=bfme-report-{attempt}&per_page=5": {"artifacts": [{
            "id": 88, "name": f"bfme-report-{attempt}", "expired": False, "digest": "sha256:" + common.digest(data),
            "size_in_bytes": len(data), "workflow_run": {"id": 5000}}]},
    }
    return responses, {88: data}


class AttestTests(unittest.TestCase):
    PR_HEAD = "9" * 40

    def test_newest_status_never_skips_a_newer_failure(self):
        older = bot_status(1, "success", "2026-12-15T10:00:00Z")
        newer = bot_status(2, "failure", "2026-12-15T11:00:00Z")
        self.assertEqual(mq_attest.newest_boat_status([older, newer])["id"], 2)
        self.assertEqual(mq_attest.newest_boat_status([newer, older])["state"], "failure")
        spoofed = bot_status(3, "success", "2026-12-15T12:00:00Z", creator=555)
        other = bot_status(4, "success", "2026-12-15T12:00:00Z", context="BFME II / Inline virtual")
        self.assertEqual(mq_attest.newest_boat_status([older, spoofed, other])["id"], 1)
        tie = bot_status(5, "pending", "2026-12-15T10:00:00Z")
        self.assertEqual(mq_attest.newest_boat_status([older, tie])["id"], 5)
        self.assertIsNone(mq_attest.newest_boat_status([spoofed, other]))

    def test_attest_reads_the_receipt_of_the_newest_success_only(self):
        good = receipt(41, self.PR_HEAD, policy="class-A", cleanup="class-A", identical=True)
        statuses = [bot_status(1, "success", "2026-12-15T10:00:00Z")]
        responses, zips = attest_responses(41, self.PR_HEAD, statuses=statuses, doc=good, body="Cleanup: class-A")
        with redirect_stdout(io.StringIO()):
            doc = mq_attest.attest(FakeApi(responses, zips), BASE, "e" * 40, REPORT)
        item, = doc["constituents"]
        self.assertEqual((item["pr"], item["cleanup_class"], item["receipt"], item["status"]["id"]),
                         (41, "class-A", good, 1))
        self.assertEqual(item["receipt_sha256"], common.digest(common.encoded(good)))
        self.assertNotIn("changes", json.dumps(doc))
        # A newer failure hides the older success's receipt.
        failing = statuses + [bot_status(2, "failure", "2026-12-15T11:00:00Z")]
        responses, zips = attest_responses(41, self.PR_HEAD, statuses=failing, doc=good)
        with redirect_stdout(io.StringIO()):
            item, = mq_attest.attest(FakeApi(responses, zips), BASE, "e" * 40, REPORT)["constituents"]
        self.assertEqual((item["status"]["state"], item["receipt"]), ("failure", None))
        # An associated number that is no readable pull request into main is not a constituent; unreadable statuses
        # leave a constituent without a verified receipt.
        responses, zips = attest_responses(41, self.PR_HEAD, statuses=statuses, doc=good)
        responses["commits/" + "e" * 40 + "/pulls"] = [{"number": 77, "base": {"repo": {"id": common.REPO_ID}}}]
        del responses[f"commits/{self.PR_HEAD}/statuses?per_page=100&page=1"]
        with redirect_stdout(io.StringIO()):
            item, = mq_attest.attest(FakeApi(responses, zips), BASE, "e" * 40, REPORT)["constituents"]
        self.assertEqual((item["pr"], item["status"], item["receipt"]), (41, None, None))
        # More commits than one page walk back to the base; a history that never reaches it is refused.
        chain = [{"sha": f"{i:040x}", "commit": {"message": f"c{i}"}, "parents": [{"sha": f"{i - 1:040x}"}]}
                 for i in range(1, 6)]
        chain[0]["parents"] = [{"sha": BASE}]
        listing = {f"commits?sha={chain[-1]['sha']}&per_page=100&page=1": list(reversed(chain))}
        self.assertEqual([row["sha"] for row in mq_attest.first_parent_commits(FakeApi(listing), BASE, chain[-1]["sha"])],
                         [row["sha"] for row in chain])
        with self.assertRaises(ValueError):
            mq_attest.first_parent_commits(FakeApi(listing), "f" * 40, chain[-1]["sha"])

    def test_receipt_binding_failures_leave_no_receipt(self):
        statuses = [bot_status(1, "success", "2026-12-15T10:00:00Z")]
        cases = {
            "other pull request": dict(doc=receipt(99, self.PR_HEAD)),
            "other head": dict(doc=receipt(41, "8" * 40)),
            "other workflow": dict(run_path=".github/workflows/rules.yml"),
            "run measured another head": dict(run_event="repository_dispatch", doc=receipt(41, self.PR_HEAD) | {
                "measured_base": "f" * 40}),
            "merge-group policy": dict(doc=receipt(41, self.PR_HEAD, policy="merge-group", cleanup="merge-group")),
            "extra field": dict(doc=receipt(41, self.PR_HEAD) | {"source": "int x;"}),
            "failed rerun conclusion": dict(run_status="completed", run_conclusion="failure"),
            "cancelled rerun conclusion": dict(run_status="completed", run_conclusion="cancelled"),
            "mismatched status base description": dict(
                statuses=[bot_status(1, "success", "2026-12-15T10:00:00Z",
                                     description="BFME II comparison passed (main ffffffffffff)")]),
        }
        for name, options in cases.items():
            case_statuses = options.pop("statuses", statuses)
            responses, zips = attest_responses(41, self.PR_HEAD, statuses=case_statuses, **options)
            with self.subTest(case=name), redirect_stdout(io.StringIO()):
                item, = mq_attest.attest(FakeApi(responses, zips), BASE, "e" * 40, REPORT)["constituents"]
                self.assertIsNone(item["receipt"])
        responses, zips = attest_responses(41, self.PR_HEAD, statuses=statuses, run_event="repository_dispatch")
        with redirect_stdout(io.StringIO()):
            item, = mq_attest.attest(FakeApi(responses, zips), BASE, "e" * 40, REPORT)["constituents"]
        self.assertIsNotNone(item["receipt"])
        self.assertEqual(mq_attest.receipt_from_zip(report_zip({"a": 1})), {"a": 1})
        for bad in (report_zip({"a": 1}, name="other.json"), report_zip({"a": "x" * 70000})):
            with self.assertRaises(ValueError):
                mq_attest.receipt_from_zip(bad)

    def test_attestation_validation(self):
        item = constituent(41, self.PR_HEAD, receipt_doc=receipt(41, self.PR_HEAD))
        doc = {"schema": 1, "base": BASE, "head": HEAD, **REPORT, "constituents": [item], "metadata_errors": []}
        mq_attest.check_attestation(doc, base=BASE, head=HEAD, rollout=REPORT)
        bad_docs = {
            "foreign head": (doc, dict(base=BASE, head="1" * 40, rollout=REPORT)),
            "stale rollout": (doc, dict(base=BASE, head=HEAD, rollout=ENFORCE)),
            "unsorted": (dict(doc, constituents=[constituent(50, HEAD), constituent(41, HEAD)]),
                         dict(base=BASE, head=HEAD, rollout=REPORT)),
            "receipt without success": (dict(doc, constituents=[constituent(
                41, self.PR_HEAD, state="failure", receipt_doc=receipt(41, self.PR_HEAD))]),
                dict(base=BASE, head=HEAD, rollout=REPORT)),
            "wrong digest": (dict(doc, constituents=[dict(item, receipt_sha256="0" * 64)]),
                             dict(base=BASE, head=HEAD, rollout=REPORT)),
            "unknown class": (dict(doc, constituents=[dict(item, cleanup_class="merge-group")]),
                              dict(base=BASE, head=HEAD, rollout=REPORT)),
            "source blob": (dict(doc, constituents=[dict(item, changes=[])]),
                            dict(base=BASE, head=HEAD, rollout=REPORT)),
        }
        for name, (candidate, binding) in bad_docs.items():
            with self.subTest(case=name), self.assertRaises(ValueError):
                mq_attest.check_attestation(candidate, **binding)

    def test_main_writes_the_attestation_and_exports_it(self):
        statuses = [bot_status(1, "success", "2026-12-15T10:00:00Z")]
        responses, zips = attest_responses(41, self.PR_HEAD, statuses=statuses)
        with tempfile.TemporaryDirectory() as tmp:
            env = mq_env(Path(tmp), BASE, "e" * 40) | {"GITHUB_ENV": str(Path(tmp) / "github-env")}
            out = Path(tmp) / "bfme-mq-attestation.json"
            with patch.dict(os.environ, env), patch.object(mq_attest, "Api", lambda: FakeApi(responses, zips)), \
                    redirect_stdout(io.StringIO()):
                mq_attest.main(str(out))
            self.assertEqual((Path(tmp) / "github-env").read_text(encoding="utf-8"),
                             f"BFME_MQ_ATTESTATION={out}\n")
            doc = mq_attest.load_attestation(out, base=BASE, head="e" * 40, rollout=REPORT)
            self.assertEqual([c["pr"] for c in doc["constituents"]], [41])


# --------------------------------------------------------------------- git fixtures for 3-way attribution
def git_out(repo, *args, data=None, env=None):
    done = subprocess.run(["git", "--git-dir", str(repo), "-c", f"core.hooksPath={os.devnull}", *args],
                          input=data, env=GIT_ENV | (env or {}), capture_output=True, check=True)
    return done.stdout.decode().strip()


class Queue:
    """A bare remote with main, pull request heads (refs/pull/<n>/head) and GitHub-style squash queue commits."""

    def __init__(self, root, files):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.work, self.remote, self.main = make_repo(self.root, files)
        self.heads = {}

    def commit(self, parent, edits, message):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"GIT_INDEX_FILE": str(Path(tmp) / "index")}
            git_out(self.remote, "read-tree", parent, env=env)
            for path, text in edits.items():
                blob = git_out(self.remote, "hash-object", "-w", "--stdin", data=text.encode("utf-8"))
                git_out(self.remote, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
            tree = git_out(self.remote, "write-tree", env=env)
        return git_out(self.remote, "commit-tree", tree, "-p", parent, "-m", message)

    def pr(self, number, edits, *, base=None):
        sha = self.commit(base or self.main, edits, f"PR {number}")
        git_out(self.remote, "update-ref", f"refs/pull/{number}/head", sha)
        self.heads[number] = sha
        return sha

    def squash(self, parent, number, *, title=None):
        """GitHub's merge-queue squash of pull request NUMBER onto PARENT: the 3-way merge tree, one parent."""
        tree = git_out(self.remote, "merge-tree", "--write-tree", parent, self.heads[number]).splitlines()[0]
        return git_out(self.remote, "commit-tree", tree, "-p", parent, "-m", title or f"Change (#{number})")

    def group(self, *numbers, parent=None):
        head = parent or self.main
        for number in numbers:
            head = self.squash(head, number)
        git_out(self.remote, "update-ref", QUEUE_REF, head)
        return head

    def plan(self, head, constituents, *, rollout=REPORT, remote=None, repo_dir=None, sub="plan", metadata_errors=()):
        work = self.root / sub
        work.mkdir()
        env = mq_env(work, self.main, head, constituents=constituents, rollout=rollout, metadata_errors=metadata_errors)
        with redirect_stdout(io.StringIO()):
            manifest = mq_plan.plan_merge_group(work / "out", env=env, repo_dir=repo_dir or self.remote,
                                                remote=remote or str(self.remote))
        return manifest, work / "out"


FILES = {"include/T.h": "#define T_VALUE 1\n",
         "src/T.cpp": '#include "T.h"\nint t() { return T_VALUE; }\n// tail\n',
         "src/U.cpp": '#include "T.h"\nint u() { return T_VALUE; }\n',
         "src/A.cpp": "int a() { return 1; }\n", "src/B.cpp": "int b() { return 2; }\n"}
for _name in ("T", "U", "A", "B"):
    FILES[f"expected/{_name}.cpp.json"] = "{}\n"


def verified(number, head, cleanup, *, rollout=REPORT, policy=None, identical=False, batch=False, boat_ok=False,
             role="CONTRIBUTOR"):
    policy = policy or {"class-A": "class-A", "class-C": "class-C", "attested-drift": "attested"}.get(cleanup,
                                                                                                       "ordinary")
    return constituent(number, head, cleanup=cleanup, batch=batch, boat_ok=boat_ok, role=role,
                       receipt_doc=receipt(number, head, policy=policy, cleanup=cleanup, rollout=rollout,
                                           identical=identical))


def owner_batch(number, head, *, rollout=REPORT):
    return verified(number, head, "attested-drift", rollout=rollout, batch=True, boat_ok=True, role="OWNER")


class AttributionTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def queue(self):
        return Queue(self.root / f"q{len(list(self.root.iterdir()))}", FILES)

    def test_clean_three_way_squash_attribution_on_an_older_base(self):
        """#2956 shape: a pull request forked from an older main merges cleanly onto a moved main."""
        q = self.queue()
        q.pr(41, {"src/A.cpp": "int a() { return 7; }\n"})
        moved = q.commit(q.main, {"src/B.cpp": "int b() { return 9; }\n"}, "landed meanwhile (#40)")
        q.pr(42, {"src/T.cpp": '#include "T.h"\nint t() { return T_VALUE + 1; }\n// tail\n'})
        q.main = moved
        git_out(q.remote, "update-ref", "refs/heads/main", moved)
        head = q.group(41, 42)
        manifest, out = q.plan(head, [constituent(41, q.heads[41]), constituent(42, q.heads[42])])
        self.assertEqual(manifest["status"], "planned")
        proof = manifest["attestation_proof"]
        self.assertEqual([(row["pr"], row["head"]) for row in proof["constituents"]],
                         [(41, q.heads[41]), (42, q.heads[42])])
        self.assertEqual(proof["unattributed_commits"], 0)
        self.assertEqual((manifest["identity_strict_tus"], manifest["trusted_attested_tus"], manifest["class_b_tus"]),
                         ([], [], []))
        for index in manifest["shards"]:
            plan = common.read(out / f"shard-{index}/plan.json")
            decision = common.read(out / f"shard-{index}/decision.json")
            self.assertEqual((plan["drift_policy"], plan["cleanup_class"], decision["drift_policy"],
                              decision["cleanup_class"]), ("merge-group",) * 4)
            self.assertEqual(compare.plan_policy(plan)["drift_policy"], "merge-group")
            self.assertEqual(decision["plan"], common.digest((out / f"shard-{index}/plan.json").read_bytes()))
        mq_attest.check_attestation_proof(proof)

    def test_fetched_head_mismatch_refuses_the_group(self):
        q = self.queue()
        q.pr(41, {"src/A.cpp": "int a() { return 7; }\n"})
        head = q.group(41)
        manifest, _ = q.plan(head, [constituent(41, "1" * 40)])
        self.assertEqual(manifest["status"], "refused")
        self.assertIn("head moved", manifest["reason"])

    def test_attribution_requires_merge_tree_merge_base(self):
        q = self.queue()
        q.pr(41, {"src/A.cpp": "int a() { return 7; }\n"})
        head = q.group(41)
        for version, refused in (("git version 2.39.5", True), ("git version 2.40.0", False),
                                 ("git version 2.52.0.windows.1", False)):
            original = mq_plan.Git.value

            def value(self, *args, _version=version, **kwargs):
                return _version if args == ("version",) else original(self, *args, **kwargs)
            with self.subTest(version=version), patch.object(mq_plan.Git, "value", value):
                manifest, _ = q.plan(head, [constituent(41, q.heads[41])], sub=version.replace(" ", "_"))
                self.assertEqual(manifest["status"] == "refused", refused, manifest.get("reason"))

    def test_missing_malformed_or_foreign_attestation_refuses(self):
        q = self.queue()
        q.pr(41, {"src/A.cpp": "int a() { return 7; }\n"})
        head = q.group(41)
        work = self.root / "bad"
        work.mkdir()
        env = mq_env(work, q.main, head)
        for name, change in (("missing", {"BFME_MQ_ATTESTATION": ""}),
                             ("unreadable", {"BFME_MQ_ATTESTATION": str(work / "absent.json")})):
            with self.subTest(case=name), redirect_stdout(io.StringIO()):
                manifest = mq_plan.plan_merge_group(work / name, env=env | change, repo_dir=q.remote,
                                                    remote=str(q.remote))
                self.assertEqual(manifest["status"], "refused")
                self.assertIn("attestation", manifest["reason"])
        foreign = {"schema": 1, "base": q.main, "head": "1" * 40, **REPORT, "constituents": [], "metadata_errors": []}
        with redirect_stdout(io.StringIO()):
            manifest = mq_plan.plan_merge_group(work / "foreign", env=env, repo_dir=q.remote, remote=str(q.remote),
                                                attestation=foreign)
        self.assertEqual(manifest["status"], "refused")

    def test_shallow_history_deepens_until_the_merge_base_connects(self):
        q = self.queue()
        q.pr(41, {"src/A.cpp": "int a() { return 7; }\n"})
        tip = q.main
        for i in range(140):
            tip = q.commit(tip, {"src/B.cpp": f"int b() {{ return {i}; }}\n"}, f"main {i}")
        git_out(q.remote, "update-ref", "refs/heads/main", tip)
        q.main = tip
        head = q.group(41)
        checkout = q.root / "checkout"
        run_git(q.root, "clone", "-q", "--depth=1", q.remote.as_uri(), str(checkout))
        calls, original = [], mq_plan.Deepener.__call__

        def counting(self):
            calls.append(original(self))
            return calls[-1]
        with patch.object(mq_plan.Deepener, "__call__", counting):
            manifest, _ = q.plan(head, [verified(41, q.heads[41], "class-B")], remote=q.remote.as_uri(),
                                 repo_dir=checkout)
        self.assertEqual(manifest["status"], "planned", manifest.get("reason"))
        self.assertTrue(calls and calls[0] is True)
        self.assertEqual(manifest["class_b_tus"], ["src/A.cpp"])
        self.assertEqual([row["pr"] for row in manifest["attestation_proof"]["constituents"]], [41])

    def test_spoofed_title_is_never_attributed(self):
        q = self.queue()
        q.pr(7, {"src/A.cpp": "int a() { return 7; }\n"})            # the owner's attested batch
        q.pr(8, {"src/B.cpp": "int b() { return 8; }\n"})            # a public change
        spoof = q.squash(q.main, 8, title="Looks like the batch (#7)")
        git_out(q.remote, "update-ref", QUEUE_REF, spoof)
        claims = [owner_batch(7, q.heads[7]), constituent(8, q.heads[8])]
        manifest, _ = q.plan(spoof, claims)
        self.assertEqual(manifest["status"], "planned")
        self.assertEqual(manifest["trusted_attested_tus"], [])
        self.assertEqual([row["pr"] for row in manifest["attestation_proof"]["constituents"]], [8])
        self.assertIn("#7", manifest["attestation_proof"]["notes"][0])
        claims = [owner_batch(7, q.heads[7], rollout=ENFORCE), constituent(8, q.heads[8])]
        manifest, _ = q.plan(spoof, claims, rollout=ENFORCE, sub="enforce")
        self.assertEqual(manifest["status"], "refused")
        self.assertIn("#7", manifest["reason"])

    def test_identity_only_and_attested_only_groups(self):
        q = self.queue()
        q.pr(41, {"include/T.h": "#define T_VALUE 1 /* renamed */\n"})
        head = q.group(41)
        manifest, _ = q.plan(head, [verified(41, q.heads[41], "class-A", identical=True)])
        self.assertEqual(manifest["identity_strict_tus"], ["src/T.cpp", "src/U.cpp"])
        # Under enforce mode, even an unshared Class A PR with a report-mode receipt (same generation) is refused.
        same_gen_report = {"object_drift_mode": "report", "object_drift_generation": ENFORCE["object_drift_generation"]}
        refused_report, _ = q.plan(head, [verified(41, q.heads[41], "class-A", rollout=same_gen_report, identical=True)],
                                   rollout=ENFORCE, sub="unshared-report-mode")
        self.assertEqual(refused_report["status"], "refused")
        self.assertIn("#41", refused_report["reason"])
        q2 = self.queue()
        q2.pr(42, {"src/T.cpp": '#include "T.h"\nint t() { return T_VALUE; }\n// tidy\n'})
        head = q2.group(42)
        manifest, _ = q2.plan(head, [owner_batch(42, q2.heads[42])])
        self.assertEqual((manifest["trusted_attested_tus"], manifest["identity_strict_tus"]), (["src/T.cpp"], []))
        # A batch without its live boat-ok label, measured as ordinary (no owner approval), or by a non-maintainer
        # is not attested; the claim is noted under report.
        measured_ordinary = constituent(42, q2.heads[42], cleanup="attested-drift", batch=True, boat_ok=True,
                                        role="OWNER", receipt_doc=receipt(42, q2.heads[42]))
        for name, item in (("boat-ok removed", dict(owner_batch(42, q2.heads[42]), boat_ok_label=False)),
                           ("measured ordinary", measured_ordinary),
                           ("contributor", dict(owner_batch(42, q2.heads[42]), author_association="CONTRIBUTOR"))):
            with self.subTest(case=name):
                manifest, _ = q2.plan(head, [item], sub=f"x{len(list(q2.root.iterdir()))}")
                self.assertEqual(manifest["trusted_attested_tus"], [])
                self.assertIn("#42", manifest["attestation_proof"]["notes"][0])

    def attested_and_public(self, order, rollout=REPORT):
        q = self.queue()
        q.pr(7, {"src/T.cpp": '#include "T.h"\nint t() { return T_VALUE; }\n// tidy\n'})   # owner batch on T
        q.pr(8, {"include/T.h": "#define T_VALUE 2\n"})                                     # public change on T, U
        head = q.group(*order)
        claims = [owner_batch(7, q.heads[7], rollout=rollout), constituent(8, q.heads[8])]
        return q.plan(head, [c for c in claims if c["pr"] in order], rollout=rollout)[0]

    def test_attested_plus_public_both_orders(self):
        for order in ((7, 8), (8, 7)):
            with self.subTest(order=order):
                manifest = self.attested_and_public(order)
                self.assertEqual(manifest["trusted_attested_tus"], [])
                self.assertEqual(manifest["status"], "planned")
                # The batch's unexplained drift on the shared unit is then ordinary drift: refused under enforce.
                tables = {"src/T.cpp": record(ordinary=["C|.text|?t#1"], strict=["C|.text|?t#1"]),
                          "src/U.cpp": record(ordinary=[], strict=[])}
                result = resolve(tables, gained=1, cleanup="merge-group", policy="merge-group",
                                 trusted_attested_tus=manifest["trusted_attested_tus"])
                self.assertEqual(result["per_unit"], {"src/T.cpp": ["object-drift"]})
        alone = self.attested_and_public((7,))
        self.assertEqual(alone["trusted_attested_tus"], ["src/T.cpp"])
        tables = {"src/T.cpp": record(ordinary=["C|.text|?t#1"], strict=["C|.text|?t#1"])}
        self.assertEqual(resolve(tables, gained=0, cleanup="merge-group", policy="merge-group",
                                 trusted_attested_tus=alone["trusted_attested_tus"])["violations"], 0)
        public = self.attested_and_public((8,))
        self.assertEqual((public["trusted_attested_tus"], public["attestation_proof"]["notes"]), ([], []))

    def ac_and_gain(self, order, ac):
        q = self.queue()
        q.pr(41, {"src/T.cpp": '#include "T.h"\nint t() { return T_VALUE; }\n// renamed local\n',
                  "src/A.cpp": "int a() { return 1; } // renamed\n"})                        # Class A on T and A
        q.pr(42, {"include/T.h": "#define T_VALUE 3\n"})                                      # GAIN on T and U
        head = q.group(*order)
        return q.plan(head, [ac(q.heads[41]), constituent(42, q.heads[42])], rollout=ENFORCE)[0]

    def test_mixed_identity_and_gain_shared_unit_both_orders(self):
        good = lambda head: verified(41, head, "class-A", rollout=ENFORCE, identical=True)  # noqa: E731
        for order in ((41, 42), (42, 41)):
            with self.subTest(order=order):
                manifest = self.ac_and_gain(order, good)
                self.assertEqual(manifest["status"], "planned", manifest.get("reason"))
                self.assertEqual(manifest["identity_strict_tus"], ["src/A.cpp"])
        refusals = {
            "not identical": lambda head: verified(41, head, "class-A", rollout=ENFORCE, identical=False),
            "prior report-mode pass": lambda head: verified(41, head, "class-A", rollout=REPORT, identical=True),
            "corrected class on an unchanged head": lambda head: dict(
                verified(41, head, "class-B", rollout=ENFORCE), cleanup_class="class-A"),
            "newer failing status": lambda head: dict(verified(41, head, "class-A", rollout=ENFORCE, identical=True),
                                                      status=dict(constituent(41, head)["status"], state="failure"),
                                                      receipt=None, receipt_sha256=None),
        }
        for name, ac in refusals.items():
            for order in ((41, 42), (42, 41)):
                with self.subTest(case=name, order=order):
                    manifest = self.ac_and_gain(order, ac)
                    self.assertEqual(manifest["status"], "refused")
                    self.assertIn("#41", manifest["reason"])

    def test_report_mode_notes_instead_of_refusing(self):
        q = self.queue()
        q.pr(41, {"src/T.cpp": '#include "T.h"\nint t() { return T_VALUE; }\n// renamed local\n'})
        q.pr(42, {"include/T.h": "#define T_VALUE 3\n"})
        head = q.group(41, 42)
        manifest, _ = q.plan(head, [verified(41, q.heads[41], "class-A"), constituent(42, q.heads[42])])
        self.assertEqual(manifest["status"], "planned")
        self.assertEqual(manifest["identity_strict_tus"], [])
        self.assertIn("enforce-mode identity receipt", manifest["attestation_proof"]["notes"][0])

    def test_class_b_units_keep_shared_units(self):
        q = self.queue()
        q.pr(41, {"src/T.cpp": '#include "T.h"\nint t() { return T_VALUE; }\n// cleanup\n'})   # Class B on T
        q.pr(42, {"include/T.h": "#define T_VALUE 4\n"})                                      # GAIN on T and U
        head = q.group(41, 42)
        manifest, _ = q.plan(head, [verified(41, q.heads[41], "class-B"), constituent(42, q.heads[42])])
        self.assertEqual(manifest["class_b_tus"], ["src/T.cpp"])
        # Another constituent's gain never relaxes the shared unit's strict PARTIAL obligation.
        tables = {"src/T.cpp": record(ordinary=[], strict=["C|.text|?t#1"]), "src/U.cpp": record(ordinary=[], strict=[])}
        result = resolve(tables, gained=5, cleanup="merge-group", policy="merge-group",
                         class_b_tus=manifest["class_b_tus"])
        self.assertEqual(result["per_unit"], {"src/T.cpp": ["object-drift"]})

    def test_unfetchable_special_head_fails_closed_and_ordinary_groups_stay_ordinary(self):
        q = self.queue()
        q.pr(41, {"src/A.cpp": "int a() { return 7; }\n"})
        q.pr(42, {"src/B.cpp": "int b() { return 8; }\n"})
        head = q.group(41, 42)
        git_out(q.remote, "update-ref", "-d", "refs/pull/41/head")
        manifest, _ = q.plan(head, [verified(41, q.heads[41], "class-B", rollout=ENFORCE),
                                    constituent(42, q.heads[42])], rollout=ENFORCE)
        self.assertEqual(manifest["status"], "refused")
        manifest, _ = q.plan(head, [constituent(41, q.heads[41]), constituent(42, q.heads[42])], rollout=ENFORCE,
                             sub="ordinary")
        self.assertEqual(manifest["status"], "planned")
        self.assertEqual([r["pr"] for r in manifest["attestation_proof"]["constituents"]], [42])
        self.assertEqual(manifest["attestation_proof"]["unattributed_commits"], 1)
        self.assertEqual((manifest["identity_strict_tus"], manifest["class_b_tus"]), ([], []))

    def test_noop_group_carries_the_proof(self):
        q = self.queue()
        q.pr(41, {"include/Unused.h": "int unused();\n"})
        head = q.group(41)
        manifest, _ = q.plan(head, [constituent(41, q.heads[41])])
        self.assertEqual(manifest["status"], "noop")
        self.assertEqual([r["pr"] for r in manifest["attestation_proof"]["constituents"]], [41])
        self.assertEqual(manifest["drift_policy"], "merge-group")


# ---------------------------------------------------------------- Item 3: the report's live recheck
def proof_row(number, head, *, cleanup="none", status_id=None, state="success", batch=False, boat_ok=False,
              role="CONTRIBUTOR", commit="1" * 40):
    return {"pr": number, "head": head, "commit": commit, "status_id": status_id or 7000 + number,
            "status_state": state, "receipt_sha256": None, "cleanup_class": cleanup, "drift_policy": None,
            "all_objects_identical": None, "trusted_batch": batch, "boat_ok_label": boat_ok,
            "author_association": role}


class ReportLiveRecheckTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.plans, self.verdicts = self.root / "plans", self.root / "verdicts"
        self.plans.mkdir()
        self.env = {"GITHUB_RUN_ID": RUN["id"], "GITHUB_RUN_ATTEMPT": RUN["attempt"],
                    "BFME_OBJECT_DRIFT_MODE": "report", "BFME_OBJECT_DRIFT_GENERATION": "1",
                    "GITHUB_STEP_SUMMARY": str(self.root / "summary.md")}
        self.pr_head = "9" * 40

    def tearDown(self):
        self._tmp.cleanup()

    def api(self, *, head=None, body="", labels=(), statuses=None):
        statuses = statuses if statuses is not None else [bot_status(7041, "success", "2026-12-15T10:00:00Z")]
        posted = []
        api = FakeApi({"pulls/41": batch_pr(number=41, head=head or self.pr_head, body=body, labels=labels,
                                            association="CONTRIBUTOR", same_repo=False),
                       f"commits/{self.pr_head}/statuses?per_page=100&page=1": statuses})
        api.status = lambda binding, state, text, context=None: posted.append((state, text))
        return api, posted

    def write_manifest(self, status, rows, **extra):
        proof = {"constituents": rows, "unattributed_commits": 0, "notes": []}
        common.write(self.plans / "manifest.json", {"status": status, "shards": [], "base": BASE, "head": HEAD,
                                                    "tree": TREE, "total_tus": 0, "run": RUN, **REPORT,
                                                    **GROUP_FIELDS, "attestation_proof": proof} | extra)

    def test_noop_rechecks_live_without_any_shard(self):
        self.write_manifest("noop", [proof_row(41, self.pr_head)])
        api, posted = self.api()
        self.assertEqual(mq_report.report_merge_group(self.plans, self.verdicts, env=self.env, api=api), 0)
        self.assertEqual(posted[-1][0], "success")
        self.assertIn("pulls/41", api.reads)
        changes = {
            "head moved": dict(head="8" * 40),
            "Cleanup class edited": dict(body="Cleanup: class-B"),
            "label added": dict(labels=("boat-ok",)),
            "newer failure": dict(statuses=[bot_status(7041, "success", "2026-12-15T10:00:00Z"),
                                            bot_status(7099, "failure", "2026-12-15T11:00:00Z")]),
            "newer success": dict(statuses=[bot_status(7099, "success", "2026-12-15T11:00:00Z")]),
            "status gone": dict(statuses=[]),
        }
        for name, options in changes.items():
            with self.subTest(case=name):
                api, posted = self.api(**options)
                self.assertEqual(mq_report.report_merge_group(self.plans, self.verdicts, env=self.env, api=api), 1)
                self.assertEqual(posted[-1][0], "failure")
                self.assertIn("pull request #41", posted[-1][1])
        unreadable = FakeApi({})
        unreadable.status = lambda binding, state, text, context=None: posted.append((state, text))
        self.assertEqual(mq_report.report_merge_group(self.plans, self.verdicts, env=self.env, api=unreadable), 1)

    def test_malformed_or_missing_proof_fails(self):
        for change in ({"attestation_proof": None}, {"drift_policy": "ordinary"}, {"class_b_tus": ["b", "a"]},
                       {"attestation_proof": {"constituents": [proof_row(41, self.pr_head)] * 2,
                                              "unattributed_commits": 0, "notes": []}}):
            with self.subTest(change=list(change)):
                self.write_manifest("noop", [], **change)
                api, posted = self.api()
                self.assertEqual(mq_report.report_merge_group(self.plans, self.verdicts, env=self.env, api=api), 1)
                self.assertEqual(posted[-1][0], "failure")

    def group(self, tables, *, mode="report", gained=0, shards=1, rows=(), **scopes):
        """A planned group whose receipts carry TABLES' head facts, split over SHARDS shards; (code, status)."""
        self.tearDown()
        self.setUp()
        self.env["BFME_OBJECT_DRIFT_MODE"], self.env["BFME_OBJECT_DRIFT_GENERATION"] = (
            ("enforce", "2") if mode == "enforce" else ("report", "1"))
        rollout = ENFORCE if mode == "enforce" else REPORT
        names = sorted(tables)
        parts = [names[i::shards] for i in range(shards)]
        plans = {str(i): f"{i:064x}" for i in range(shards)}
        witnesses = compact_extras.write_witnesses(self.plans, BASE, [])
        proof = {"constituents": list(rows), "unattributed_commits": 0, "notes": []}
        common.write(self.plans / "manifest.json", {
            "status": "planned", "shards": list(range(shards)), "base": BASE, "head": HEAD, "tree": TREE,
            "total_tus": len(names), "changed_count": 1, "shard_plans": plans, "select_any_witnesses": witnesses,
            "run": RUN, **rollout, **GROUP_FIELDS, "attestation_proof": proof,
            **{key: sorted(value) for key, value in scopes.items()}})
        facts = {"verified": True, "providers": [], "candidates": [], "rejected_extras": 0,
                 "independent_blockers": {"count": 0, "sha256": common.digest(b"[]")}, "has_non_extra_blockers": False}
        side = {"object_verified": True, "blockers": [], "select_any_facts": facts}
        for index, part in enumerate(parts):
            binding = {"repo": common.REPO_ID, "number": 1, "base": BASE, "head": HEAD, "tree": TREE,
                       "plan": plans[str(index)]}
            name = f"{RUN['id']}-{RUN['attempt']}-{index}"
            for kind, payload in (
                    ("verdict", {"version": 1, **binding, "run": RUN, **rollout, **mq_report.GROUP_POLICY,
                                 "report": {"kind": "ok", "judged": len(part), "messages": []},
                                 "counts": {"gained": gained if index == 0 else 0}, "functions": []}),
                    ("receipt", {"schema": 1, "run": RUN, "binding": binding, **rollout, "independent_rules": [],
                                 "tables": {"base": {tu: dict(side) for tu in part},
                                            "head": {tu: side | tables[tu] for tu in part}}})):
                folder = self.verdicts / f"bfme-mq-{kind}-{name}"
                folder.mkdir(parents=True)
                common.write(folder / f"{kind}.json", payload)
        api, posted = self.api()
        code = mq_report.report_merge_group(self.plans, self.verdicts, env=self.env, api=api)
        return code, posted[-1]

    def test_group_object_drift_is_partition_independent(self):
        tables = {f"src/U{i}.cpp": record(ordinary=[], strict=["C|.text|?f#1"] if i == 3 else []) for i in range(8)}
        for shards in (1, 2, 8):
            with self.subTest(shards=shards):
                self.assertEqual(self.group(tables, mode="enforce", gained=0, shards=shards)[0], 1)
                self.assertEqual(self.group(tables, mode="enforce", gained=2, shards=shards)[0], 0)
                code, (state, text) = self.group(tables, mode="enforce", gained=2, shards=shards,
                                                 class_b_tus=["src/U3.cpp"])
                self.assertEqual((code, state), (1, "failure"))
                self.assertIn("object-drift", text)
                # Report mode records it in the summary and passes.
                code, (state, _text) = self.group(tables, mode="report", gained=0, shards=shards)
                self.assertEqual((code, state), (0, "success"))
                self.assertIn("would be refused (report mode)",
                              (self.root / "summary.md").read_text(encoding="utf-8"))

    def test_group_success_still_needs_the_live_recheck(self):
        tables = {"src/A.cpp": record(identical=True)}
        code, (state, _text) = self.group(tables, mode="enforce", gained=1, rows=[proof_row(41, self.pr_head)])
        self.assertEqual((code, state), (0, "success"))
        code, (state, text) = self.group(tables, mode="enforce", gained=1,
                                         rows=[proof_row(41, self.pr_head, cleanup="class-A")])
        self.assertEqual((code, state), (1, "failure"))
        self.assertIn("Cleanup: class", text)
        # A shard verdict missing the merge-group drift policy fails closed.
        code, (state, text) = self.group(tables, mode="enforce", gained=1)
        self.assertEqual(code, 0)
        vpath = self.verdicts / f"bfme-mq-verdict-{RUN['id']}-{RUN['attempt']}-0" / "verdict.json"
        tampered = common.read(vpath)
        tampered["drift_policy"] = "ordinary"
        common.write(vpath, tampered)
        api, posted = self.api()
        self.assertEqual(mq_report.report_merge_group(self.plans, self.verdicts, env=self.env, api=api), 1)
        self.assertIn("verdict binding mismatch", posted[-1][1])


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.mq = (ROOT / ".github/workflows/merge-queue-boat.yml").read_text(encoding="utf-8")

    def job(self, name):
        tail = self.mq.split(f"\n  {name}:\n", 1)[1]
        for other in ("plan", "boat", "report"):
            if other != name and f"\n  {other}:\n" in tail:
                tail = tail.split(f"\n  {other}:\n", 1)[0]
        return tail

    def permissions(self, name):
        found = set()
        for line in self.job(name).split("\n    permissions:\n", 1)[1].splitlines():
            if not line.startswith("      "):
                break
            found.add(line.strip())
        return found

    def test_job_permissions(self):
        self.assertEqual(self.permissions("report"), {"contents: read", "statuses: write", "pull-requests: read"})
        self.assertEqual(self.permissions("plan"),
                         {"contents: read", "actions: read", "pull-requests: read", "statuses: read"})
        self.assertEqual(self.permissions("boat"), {"contents: read"})

    def test_attestation_is_credentialed_then_the_planner_is_credential_free(self):
        plan = self.job("plan")
        attest = plan.split("- name: Attest merge group constituents", 1)[1].split("\n      - name:", 1)[0]
        self.assertIn("BFME_READ_TOKEN: '${{ github.token }}'", attest)
        self.assertIn("python3 -B ci/managed-check/merge_queue_attest.py \"$RUNNER_TEMP/bfme-mq-attestation.json\"",
                      attest)
        self.assertLess(plan.index("Verify protected check packages"), plan.index("Attest merge group constituents"))
        self.assertLess(plan.index("Attest merge group constituents"), plan.index("Build sharded Boat comparison plans"))
        line = next(line for line in plan.splitlines() if "env -i" in line and "merge_queue_plan.py" in line)
        self.assertIn('BFME_MQ_ATTESTATION="${BFME_MQ_ATTESTATION:-}"', line)
        self.assertNotIn("TOKEN", line)
        builder = plan.split("- name: Build sharded Boat comparison plans", 1)[1].split("\n      - name:", 1)[0]
        self.assertNotIn("TOKEN", builder)
        self.assertIn('test -z "${BFME_READ_TOKEN:-}${BFME_STATUS_TOKEN:-}${GITHUB_TOKEN:-}"', self.job("boat"))
        step = self.job("report").split("- name: Publish aggregate BFME II / Boat status", 1)[1]
        self.assertIn("BFME_STATUS_TOKEN: '${{ github.token }}'", step)

    def test_policy_receipt_travels_in_the_pr_report_artifact(self):
        managed = (ROOT / ".github/workflows/managed-pr.yml").read_text(encoding="utf-8")
        upload = managed.split("- name: Retain readable summary for the owner", 1)[1].split("\n      - name:", 1)[0]
        self.assertIn("name: bfme-report-${{ github.run_attempt }}", upload)
        self.assertIn("path: '${{ runner.temp }}/bfme-report'", upload)
        source = (CHECK / "github_io.py").read_text(encoding="utf-8")
        self.assertIn("write(out / POLICY_RECEIPT, receipt)", source)
        self.assertIn('out = Path(os.environ["MANAGED_PUBLIC_REPORT"])', source)
        self.assertEqual(mq_attest.POLICY_RECEIPT, "policy-receipt.json")


class SealTests(unittest.TestCase):
    def test_bundle_lists_the_new_modules_and_verifies(self):
        entries = {}
        for line in (CHECK / "bundle.sha256").read_text(encoding="utf-8").splitlines():
            digest, _, name = line.partition("  ")
            entries[name] = digest
        for name in ("merge_queue_attest.py", "compact_extras.py", "fork_admission.py", "merge_queue_plan.py"):
            self.assertIn(name, entries)
        for name, digest in entries.items():
            self.assertEqual(common.digest((CHECK / name).read_bytes()), digest, name)
        self.assertEqual(common.PIN["checker"], "8adf605152d61e594e11df173a6ffae091a083217268dd549faefc58e1fed942")

    def test_attest_module_imports_stay_sparse_safe(self):
        import ast
        tree = ast.parse((CHECK / "merge_queue_attest.py").read_text(encoding="utf-8"))
        top = set()
        for node in tree.body:
            if isinstance(node, ast.Import):
                top.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                top.add(node.module.split(".")[0])
        self.assertEqual({n for n in top if n not in sys.stdlib_module_names},
                         {"common", "fork_admission", "github_status"})


# ------------------------------------------------------------------- Item 4: local precheck parity
class PrecheckParityTests(unittest.TestCase):
    def setUp(self):
        if str(LOCAL) not in sys.path:
            sys.path.insert(0, str(LOCAL))
        import precheck
        self.precheck = precheck

    def objects(self, tmp, tu, base, head):
        import coff_identity
        work = Path(tmp)
        for side, data in (("base", base), ("head", head)):
            (work / side / "obj").mkdir(parents=True, exist_ok=True)
            (work / side / "obj" / coff_identity.object_name(tu)).write_bytes(data)
        return work

    def test_cleanup_class_matches_the_hosted_resolution(self):
        tu = "src/Unit.cpp"
        before = [row(0x1000, "PARTIAL", 98.0, F), row(0x2000, "MATCH", symbol=G)]
        cases = (("class-B", 98.0, EDITED_OBJ, True), ("class-B", 98.1, EDITED_OBJ, False),
                 ("class-A", 98.1, EDITED_OBJ, True), ("class-A", 98.0, BASE_OBJ, False),
                 ("class-C", 98.0, EDITED_OBJ, True), ("none", 98.0, RIDE_ALONG_OBJ, True),
                 ("attested-drift", 98.0, RIDE_ALONG_OBJ, False), ("promote", 98.1, EDITED_OBJ, False))
        for cleanup, head_pct, head_obj, refused in cases:
            after = [row(0x1000, "PARTIAL", head_pct, F), row(0x2000, "MATCH", symbol=G)]
            with self.subTest(cleanup=cleanup, head=head_pct), tempfile.TemporaryDirectory() as tmp:
                work = self.objects(tmp, tu, BASE_OBJ, head_obj)
                local = self.precheck.evaluate_local_drift({tu: outcome(before)}, {tu: outcome(after)}, work,
                                                           cleanup_class=cleanup, gained=1, ledger=before)
                self.assertEqual(local["rules"] == ["object-drift"], refused, local)
                hosted_policy, hosted_class = self.precheck.LOCAL_POLICIES[cleanup]
                hosted = resolve({tu: paired(98.0, head_pct, head_obj=head_obj, edited=False)}, gained=1,
                                 cleanup=hosted_class, policy=hosted_policy)
                self.assertEqual(local["findings"], hosted["findings"])
        # Zero gain makes even an ordinary change strict, as hosted.
        after = [row(0x1000, "PARTIAL", 98.0, F), row(0x2000, "MATCH", symbol=G)]
        with tempfile.TemporaryDirectory() as tmp:
            work = self.objects(tmp, tu, BASE_OBJ, EDITED_OBJ)
            self.assertEqual(self.precheck.evaluate_local_drift({tu: outcome(before)}, {tu: outcome(after)}, work,
                                                                cleanup_class="none", gained=0, ledger=lambda: before)
                             ["rules"], ["object-drift"])

    def test_class_verdict_adds_partial_regression(self):
        tu = "src/Unit.cpp"
        before = [row(0x1000, "PARTIAL", 98.0, F)]
        with tempfile.TemporaryDirectory() as tmp:
            work = self.objects(tmp, tu, BASE_OBJ, BASE_OBJ)
            for head_pct, rules in ((97.9, []), (97.8, ["partial-regression"])):
                after = [row(0x1000, "PARTIAL", head_pct, F)]
                checked = self.precheck.class_verdict({tu: outcome(before)}, {tu: outcome(after)}, work,
                                                      cleanup_class="class-B", gained=0)
                self.assertEqual(checked["rules"], rules)
            missing = self.precheck.class_verdict({tu: outcome(before)}, {tu: outcome([row(0x1000, "MISSING")])},
                                                  work, cleanup_class="class-A", gained=0)
            self.assertIn("partial-regression", missing["rules"])

    def test_tu_scope_handles_edited_items_dicts_and_local_parity_on_edited_partial(self):
        # P0-1: compare.tu_scope must accept edited_items() 7-key dicts without ValueError.
        tu = "src/Unit.cpp"
        edit_records = [
            {"path": tu, "function": "f", "address": 0x1000, "owner": tu,
             "before_body": True, "after_body": True, "line": 10},
            {"path": "src/Other.cpp", "function": "h", "address": 0x3000, "owner": "src/Other.cpp",
             "before_body": True, "after_body": True, "line": 5},
            {"path": tu, "function": "unmapped", "address": None, "owner": tu,
             "before_body": True, "after_body": True, "line": 20},
        ]
        self.assertEqual(compare.tu_scope(edit_records, tu), frozenset({0x1000}))
        self.assertEqual(compare.edited_scope_pairs(edit_records),
                         frozenset({(tu, 0x1000), ("src/Other.cpp", 0x3000)}))
        # P1-4: local evaluate_local_drift with edited_scope matches hosted on edited PARTIAL.
        before = [row(0x1000, "PARTIAL", 98.0, F), row(0x2000, "MATCH", symbol=G)]
        after = [row(0x1000, "PARTIAL", 98.0, F), row(0x2000, "MATCH", symbol=G)]
        with tempfile.TemporaryDirectory() as tmp:
            work = self.objects(tmp, tu, BASE_OBJ, EDITED_OBJ)
            # Ordinary gain with edited PARTIAL passes locally AND hosted.
            loc_gain = self.precheck.evaluate_local_drift(
                {tu: outcome(before)}, {tu: outcome(after)}, work,
                cleanup_class="none", gained=1, ledger=before, edited_scope=edit_records)
            self.assertEqual(loc_gain["rules"], [])
            # Zero gain with edited PARTIAL refuses locally AND hosted.
            loc_zero = self.precheck.evaluate_local_drift(
                {tu: outcome(before)}, {tu: outcome(after)}, work,
                cleanup_class="none", gained=0, ledger=before, edited_scope=edit_records)
            self.assertEqual(loc_zero["rules"], ["object-drift"])
            # Class B with edited PARTIAL refuses locally AND hosted.
            loc_b = self.precheck.evaluate_local_drift(
                {tu: outcome(before)}, {tu: outcome(after)}, work,
                cleanup_class="class-B", gained=1, ledger=before, edited_scope=edit_records)
            self.assertEqual(loc_b["rules"], ["object-drift"])

    def test_local_partial_regressions_honors_sibling_repair_and_attested_drift_filters_junk(self):
        tu = "src/Unit.cpp"
        # Sibling re-pair: 0x1000 (f) and 0x2000 (g) swap symbols on head while 0x1000 drops >0.1%.
        old = {tu: outcome([row(0x1000, "PARTIAL", 80.0, F), row(0x2000, "PARTIAL", 70.0, G)])}
        new = {tu: outcome([row(0x1000, "PARTIAL", 70.0, G), row(0x2000, "PARTIAL", 80.0, F)])}
        findings, allowed = self.precheck.partial_regressions(old, new)
        self.assertEqual(findings, [])
        self.assertTrue(any(a.get("code") == "sibling-re-pair" for a in allowed))
        # --cleanup-class attested-drift filters <25% junk PARTIALs in judge_verdict.
        junk_old = {"results": [{"tu": tu, "rows": [row(0x1000, "PARTIAL", 20.0, F), row(0x2000, "MATCH", symbol=G)],
                                 "expected": [], "gates": []}]}
        junk_new = {"results": [{"tu": tu, "rows": [row(0x1000, "MISSING"), row(0x2000, "MATCH", symbol=G)],
                                 "expected": [], "gates": []}]}
        with tempfile.TemporaryDirectory() as tmp:
            work = self.objects(tmp, tu, BASE_OBJ, BASE_OBJ)
            verdict = self.precheck.judge_verdict(junk_old, junk_new, [tu], work=work,
                                                  cleanup_class="attested-drift")
            self.assertNotIn("partial-regression", verdict["rules"])
            self.assertNotIn("partial-loss", verdict["rules"])

    def test_merge_queue_transient_metadata_outage_fails_closed_under_enforce_and_notes_under_report(self):
        # P1-3 / P1-5: HTTP 503 on pulls/{n} or commits/{sha}/pulls records metadata_errors,
        # surfaces in report mode, refuses BOTH measured AND no-op groups in enforce mode, and recovers.
        statuses = [bot_status(1, "success", "2026-12-15T10:00:00Z")]
        responses, zips = attest_responses(41, "9" * 40, statuses=statuses)
        api_outage = FakeApi(responses, zips, errors={"pulls/41": ValueError("The GitHub API returned HTTP 503.")})
        with redirect_stdout(io.StringIO()):
            doc = mq_attest.attest(api_outage, BASE, "e" * 40, REPORT)
        self.assertEqual(doc["constituents"], [])
        self.assertTrue(any("503" in e for e in doc["metadata_errors"]), doc)
        # Planner: measured group AND no-op group both refuse under enforce, note under report, recover cleanly.
        with tempfile.TemporaryDirectory() as tmp:
            q = Queue(Path(tmp), FILES)
            pr_src = q.pr(41, {"src/A.cpp": "int a() { return 2; }\n"})
            head_src = q.group(41)
            rep_m, _ = q.plan(head_src, [], rollout=REPORT, sub="rep-m", metadata_errors=doc["metadata_errors"])
            self.assertEqual(rep_m["status"], "planned")
            self.assertTrue(any("503" in n for n in rep_m["attestation_proof"]["notes"]))
            enf_m, _ = q.plan(head_src, [], rollout=ENFORCE, sub="enf-m", metadata_errors=doc["metadata_errors"])
            self.assertEqual(enf_m["status"], "refused")
            # Recovery (empty metadata_errors) for measured group succeeds cleanly.
            rec_m, _ = q.plan(head_src, [constituent(41, pr_src)], rollout=ENFORCE, sub="rec-m")
            self.assertEqual(rec_m["status"], "planned")
            # No-op (0 affected TUs: unincluded header) also refuses under enforce on incomplete coverage, then recovers!
            pr_doc = q.pr(42, {"include/Unused.h": "// unused header\n"})
            head_doc = q.group(42)
            enf_noop, _ = q.plan(head_doc, [], rollout=ENFORCE, sub="enf-noop", metadata_errors=doc["metadata_errors"])
            self.assertEqual(enf_noop["status"], "refused")
            rec_noop, _ = q.plan(head_doc, [constituent(42, pr_doc)], rollout=ENFORCE, sub="rec-noop")
            self.assertEqual(rec_noop["status"], "noop")

    def test_narrow_and_sharded_compare_handoff_with_nonempty_edited_items(self):
        # P0-1 acceptance: exercise the exact compare.py:1685-1702 handoff (edited_items 7-key dicts ->
        # tu_scope -> paired_fields -> make_report -> group_receipt) for BOTH narrow and sharded in report & enforce.
        tu = "src/Unit.cpp"
        before = [row(0x1000, "PARTIAL", 98.0, F), row(0x2000, "MATCH", symbol=G)]
        after = [row(0x1000, "PARTIAL", 98.0, F), row(0x2000, "MATCH", symbol=G)]
        judge = fake_judge(tu=tu, rows=before)
        class _Owners:
            functions = {0x1000: (tu, F, 16), 0x2000: (tu, G, 16)}
            metadata = {0x1000: {"name": F, "size": 16}, 0x2000: {"name": G, "size": 16}}
            def path(self, a): return tu if a in self.functions else None
            def __call__(self, a): return self.metadata.get(int(a, 16), {})
        owners = _Owners()
        scope = [{"path": tu, "function": "f", "address": 0x1000, "owner": tu,
                  "before_body": True, "after_body": True, "line": 3}]
        for sharded in (False, True):
            for rollout in (REPORT, ENFORCE):
                for scope_form, test_scope in (
                    ("dicts", scope),
                    ("tuple-list-hex", [(tu, "0x1000")]),
                    ("tuple-frozenset-int", frozenset({(tu, 0x1000)})),
                ):
                    with self.subTest(sharded=sharded, mode=rollout["object_drift_mode"], form=scope_form), \
                            tempfile.TemporaryDirectory() as tmp:
                        a, b = Path(tmp) / "base.obj", Path(tmp) / "head.obj"
                        a.write_bytes(BASE_OBJ)
                        b.write_bytes(EDITED_OBJ)
                        old_map = {tu: {**outcome(before), "blockers": []}}
                        new_map = {tu: {**outcome(after), "blockers": []}}
                        old_map[tu]["select_any_facts"] = compare.select_any_facts(old_map[tu])
                        new_map[tu]["select_any_facts"] = compare.select_any_facts(new_map[tu])
                        per_tu_scope = compare.tu_scope(test_scope, tu)
                        self.assertEqual(per_tu_scope, frozenset({0x1000}))
                        fields = compare.paired_fields(judge, tu, old_map[tu], new_map[tu], a, b,
                                                       edited_scope=per_tu_scope)
                        new_map[tu].update(fields)
                        compact_extras.check_side_record(old_map[tu], "parent")
                        compact_extras.check_side_record(new_map[tu], "candidate")
                        plan = {"repo": common.REPO, "number": 0, "base": BASE, "head": HEAD, "tree": TREE,
                                "changed_paths": [tu], "request_paths": [tu],
                                "drift_policy": "merge-group" if sharded else "ordinary",
                                "cleanup_class": "merge-group" if sharded else "none",
                                "identity_strict_tus": [], "trusted_attested_tus": [], "class_b_tus": [],
                                "sharded": sharded, **rollout}
                        if sharded:
                            plan["shard_index"] = 0
                        details = {}
                        import tarfile
                        _tbuf = io.BytesIO()
                        with tarfile.open(fileobj=_tbuf, mode="w"):
                            pass
                        _empty_tar = _tbuf.getvalue()
                        fake_git = SimpleNamespace(
                            run=lambda *args, **kw: SimpleNamespace(
                                returncode=0, stdout=_empty_tar if args and args[0] == "archive" else b""),
                            tree=lambda rev, path: (),
                            paths=lambda rev: (),
                        )
                        with patch.object(compare, "craft_counts", return_value={}), \
                                patch("header_definitions.global_class_defs", return_value={}):
                            report, counts, _ = compare.make_report(
                                fake_git, judge, plan, HEAD, old_map, new_map, lambda _p: b,
                                details=details, owners=owners, scope=test_scope)
                        self.assertEqual(len(report["edited"]), 1)
                        self.assertEqual(report["edited"][0]["rva"], "0x00001000")
                        self.assertIn("object-drift" if (not sharded and rollout is ENFORCE) else "",
                                      details["rules"] if (not sharded and rollout is ENFORCE) else {""})
                        if sharded:
                            rec = compare.group_receipt(
                                plan, PLAN, rollout, RUN, old_map, new_map, details["rules"])
                            self.assertIn(tu, rec["tables"]["head"])
                            self.assertTrue(rec["tables"]["head"][tu]["partial_conditional_rows"][0]["in_edited_scope"])

    def test_receipt_lookup_outage_fails_closed_for_measured_and_noop_groups(self):
        # Astra P1-1: HTTP 503 on actions/runs/{id}, artifacts list, or artifact download must record metadata_errors
        # so enforce refuses BOTH measured and no-op groups instead of erasing evidence of a prior class!
        statuses = [bot_status(1, "success", "2026-12-15T10:00:00Z")]
        class_a_receipt = receipt(41, "9" * 40, policy="class-A", cleanup="class-A", identical=True)
        # Live PR body had `Cleanup: class-A` removed (now ordinary), while prior receipt was Class A!
        responses, zips = attest_responses(41, "9" * 40, statuses=statuses, doc=class_a_receipt, body="")

        class ZipFailApi(FakeApi):
            def artifact_zip(self, ident, checksum):
                raise ValueError("The signed artifact storage returned HTTP 503.")

        outages = [
            ("run 503", FakeApi(responses, zips, errors={"actions/runs/5000": ValueError("The GitHub API returned HTTP 503.")})),
            ("artifacts 503", FakeApi(responses, zips, errors={
                "actions/runs/5000/artifacts?name=bfme-report-2&per_page=5": ValueError("The GitHub API returned HTTP 503.")})),
            ("zip 503", ZipFailApi(responses, zips)),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            q = Queue(Path(tmp), FILES)
            pr_src = q.pr(41, {"src/A.cpp": "int a() { return 2; }\n"})
            head_src = q.group(41)
            for label, api_bad in outages:
                with self.subTest(outage=label, kind="measured"), redirect_stdout(io.StringIO()):
                    doc = mq_attest.attest(api_bad, BASE, "e" * 40, ENFORCE)
                self.assertTrue(any("503" in e for e in doc["metadata_errors"]), (label, doc))
                self.assertIsNone(doc["constituents"][0]["receipt"])
                c_bad = constituent(41, pr_src, receipt_doc=None)
                enf_m, _ = q.plan(head_src, [c_bad], rollout=ENFORCE, sub=f"enf-m-{label}",
                                  metadata_errors=doc["metadata_errors"])
                self.assertEqual(enf_m["status"], "refused", label)
                rep_m, _ = q.plan(head_src, [c_bad], rollout=REPORT, sub=f"rep-m-{label}",
                                  metadata_errors=doc["metadata_errors"])
                self.assertTrue(any("503" in n for n in rep_m["attestation_proof"]["notes"]), label)
            pr_noop = q.pr(42, {"include/Unused.h": "// unused\n"})
            head_noop = q.group(42)
            for label, api_bad in outages:
                with self.subTest(outage=label, kind="noop"), redirect_stdout(io.StringIO()):
                    doc = mq_attest.attest(api_bad, BASE, "e" * 40, ENFORCE)
                c_noop = constituent(42, pr_noop, receipt_doc=None)
                enf_n, _ = q.plan(head_noop, [c_noop], rollout=ENFORCE, sub=f"enf-n-{label}",
                                  metadata_errors=doc["metadata_errors"])
                self.assertEqual(enf_n["status"], "refused", label)
            # Recovery (readable receipt) refuses on class mismatch as intended!
            with redirect_stdout(io.StringIO()):
                doc_ok = mq_attest.attest(FakeApi(responses, zips), BASE, "e" * 40, ENFORCE)
            self.assertEqual(doc_ok["metadata_errors"], [])
            self.assertIsNotNone(doc_ok["constituents"][0]["receipt"])
            # Pre-PR-7c ordinary PR with genuinely absent artifact list produces NO metadata_errors!
            no_art = copy.deepcopy(responses)
            no_art["actions/runs/5000/artifacts?name=bfme-report-2&per_page=5"] = {"artifacts": []}
            with redirect_stdout(io.StringIO()):
                doc_ord = mq_attest.attest(FakeApi(no_art, {}), BASE, "e" * 40, ENFORCE)
            self.assertEqual(doc_ord["metadata_errors"], [])
            self.assertIsNone(doc_ord["constituents"][0]["receipt"])

    def test_cleanup_class_preview_refuses_incomplete_one_sided_partial_row(self):
        # Astra P1-4: explicit --cleanup-class must validate complete row union (strict=True) before any junk exception.
        tu = "src/Unit.cpp"
        old_doc = {"results": [{"tu": tu, "rows": [row(0x1ABC, "PARTIAL", 24.9, F), row(0x2000, "MATCH", symbol=G)],
                                "expected": [], "gates": []}]}
        incomplete_new = {"results": [{"tu": tu, "rows": [row(0x2000, "MATCH", symbol=G)],
                                       "expected": [], "gates": []}]}
        complete_missing_new = {"results": [{"tu": tu, "rows": [row(0x1ABC, "MISSING"), row(0x2000, "MATCH", symbol=G)],
                                             "expected": [], "gates": []}]}
        with tempfile.TemporaryDirectory() as tmp:
            work = self.objects(tmp, tu, BASE_OBJ, BASE_OBJ)
            bad = self.precheck.judge_verdict(old_doc, incomplete_new, [tu], work=work, cleanup_class="attested-drift")
            self.assertIn("partial-regression", bad["rules"], bad)
            good = self.precheck.judge_verdict(old_doc, complete_missing_new, [tu], work=work,
                                               cleanup_class="attested-drift")
            self.assertEqual(good["rules"], [], good)

    def test_local_edited_scope_and_local_head_headers_on_real_git_repo(self):
        # P1-4 / P1-5: local_edited_scope and local_head_headers run cleanly against a real git repo.
        tu = "src/Unit.cpp"
        map_doc = {"objects": [{"object_id": "O1", "tu": tu}],
                   "rows": [{"rva": "0x00001000", "size": 16, "role": "owned", "object": "O1",
                             "name": F, "accepted_names": [F]}]}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work, _remote, base = make_repo(root, {
                "config/map.json": json.dumps(map_doc),
                "include/D.h": "struct Base { virtual void v(); };\nstruct Derived : Base {};\n",
                tu: '// FUNCTION: BFME2 0x00001000\nint f(int x) {\n    return x + 1;\n}\n',
            })
            (work / tu).write_text('// FUNCTION: BFME2 0x00001000\nint f(int x) {\n    return x + 7;\n}\n',
                                   encoding="utf-8")
            subprocess.run(["git", "-C", str(work), "commit", "-q", "-am", "edit f"], env=GIT_ENV, check=True)
            head = subprocess.run(["git", "-C", str(work), "rev-parse", "HEAD"],
                                  capture_output=True, text=True, check=True).stdout.strip()
            found = self.precheck.local_edited_scope(work, base, head)
            self.assertEqual(compare.tu_scope(found, tu), frozenset({0x1000}))
            obj_dir = work / "tmp_obj"
            obj_dir.mkdir()
            obj = obj_dir / "src_Unit.cpp.obj"
            obj.write_bytes(EDITED_OBJ)
            obj.with_suffix(".obj.includes.json").write_text(json.dumps(["include/D.h"]), encoding="utf-8")
            hdrs = self.precheck.local_head_headers(work, head, obj, None, compare)
            self.assertIn("include/D.h", hdrs)
            self.assertIn("struct Derived : Base", hdrs["include/D.h"])
            # Empty includes list returns {} (not None) so vtable inheritance fails closed.
            obj.with_suffix(".obj.includes.json").write_text("[]", encoding="utf-8")
            self.assertEqual(self.precheck.local_head_headers(work, head, obj, None, compare), {})


if __name__ == "__main__":
    unittest.main()
