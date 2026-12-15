"""Offline tests for tools/local_check/verify_full_tree_split.py (no compiler needed).

Run: python -m unittest discover -s tools/local_check -p "test_verify_full_tree_split.py" -v
"""
import copy
import json
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify_full_tree_split as harness  # noqa: E402

compare, _state_snapshot = harness.ci_modules()
import emission_policy  # noqa: E402
from common import PIN  # noqa: E402

OWNER = "O00100000"
SYMBOL = "??0Provided@@QAE@XZ"
JUDGE = types.SimpleNamespace(resolve_batch_extras=emission_policy.resolve_batch_extras)


def row(rva, status="MATCH", proof="proven"):
    return {"rva": rva, "status": status, "pct": 100.0 if status == "MATCH" else 50.0,
            "credited": status == "MATCH", "proof": proof}


def outcome(tu, rows, *, providers=(), rejected=(), gates=(), error=None):
    rejected = [copy.deepcopy(extra) for extra in rejected]
    blockers = [emission_policy.extra_blocker(rejected)] if rejected else []
    verified = not blockers and not error
    return {"tu": tu, "rows": rows, "expected": [{"rva": r["rva"], "status": r["status"]} for r in rows],
            "verification_blockers": blockers, "rejected_extras": rejected, "accepted_extras": [],
            "select_any_providers": [dict(p) for p in providers], "unexpected_symbols": [r["symbol"] for r in rejected],
            "object_verified": verified, "source_completeness": {"object_verified": verified},
            "gates": list(gates), "error": error}


PROVIDER = {"owner": OWNER, "rva": "0x00100010", "symbol": SYMBOL, "link_index": 2}
CANDIDATE_EXTRA = {"symbol": SYMBOL, "why": "duplicate of a selectable COMDAT",
                   "select_any_candidate": {"owner": OWNER, "rva": "0x00100010", "symbol": SYMBOL, "link_index": 7}}
NEW_EXTRA = {"symbol": "?helper@@YAXXZ", "why": "no retail identity"}
ROSTER = ["src/a/Provider.cpp", "src/b/Consumer.cpp", "src/c/Other.cpp"]


def side(*, provider=True, consumer_extra=(), other_proof="proven"):
    """One complete side: Provider.cpp owns the select-any copy, Consumer.cpp emits a later duplicate of it."""
    return {
        ROSTER[0]: outcome(ROSTER[0], [row("0x00100010")], providers=[PROVIDER] if provider else ()),
        ROSTER[1]: outcome(ROSTER[1], [row("0x00200010"), row("0x00200040")],
                           rejected=[CANDIDATE_EXTRA, *consumer_extra]),
        ROSTER[2]: outcome(ROSTER[2], [row("0x00300010", proof=other_proof), row("0x00300050")]),
    }


def batches(table, groups):
    """Split a complete side into batches the way a batch-of-N compile would see it."""
    return [(number, {tu: copy.deepcopy(table[tu]) for tu in group}) for number, group in enumerate(groups)]


def finish(table_batches, directory, baseline=None):
    table = harness.complete_side(table_batches, ROSTER)
    harness.resolve_side(JUDGE, table)
    return harness.attach_side(JUDGE, directory, table, baseline)


class FullSideResolution(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for name in ("base", "head"):
            (self.root / name / "obj").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def sides(self, head, *, base_groups=(ROSTER,), head_groups=(ROSTER,)):
        base = finish(batches(side(), base_groups), self.root / "base")
        new = finish(batches(head, head_groups), self.root / "head", baseline=base)
        return harness.compare_sides(base, new, ROSTER)

    def test_split_batches_keep_the_provider(self):
        # The provider and its duplicate in different batches: resolved over the whole side, nothing is lost.
        result = self.sides(side(), head_groups=([ROSTER[0]], ROSTER[1:]))
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["verified"], {"base": 3, "head": 3})

    def test_batch_local_resolution_would_lose_the_provider(self):
        # What the harness avoids: resolving inside each batch drops the split provider.
        local = [copy.deepcopy(item) for item in batches(side(), ([ROSTER[0]], ROSTER[1:]))]
        for _, results in local:
            emission_policy.resolve_batch_extras(results)
        self.assertFalse(local[1][1][ROSTER[1]]["object_verified"])

    def test_split_batch_provider_loss_is_caught(self):
        # (a) The head really loses the provider; split batches must not hide it.
        result = self.sides(side(provider=False), head_groups=([ROSTER[0]], ROSTER[1:]))
        self.assertFalse(result["ok"])
        self.assertEqual(result["counts"]["lost_verified"], 1)
        self.assertIn("verified", result["rules"])
        self.assertIn("unexpected-code", result["rules"])

    def test_newly_rejected_extra_is_caught(self):
        # (b) A new extra with no retail identity on the head.
        result = self.sides(side(consumer_extra=[NEW_EXTRA]))
        self.assertFalse(result["ok"])
        self.assertIn("unexpected-code", result["rules"])
        self.assertEqual(result["counts"]["lost_verified"], 1)
        self.assertTrue(any("?helper@@YAXXZ" in hint for hint in result["hints"]), result["hints"])

    def test_lost_proven_row_is_caught(self):
        # (c) A row stays MATCH but loses its proof.
        result = self.sides(side(other_proof="unproven"))
        self.assertFalse(result["ok"])
        self.assertEqual(result["counts"]["lost_proof"], 1)
        self.assertEqual(result["counts"]["lost_credit"], 0)
        self.assertIn("reference-proof", result["rules"])

    def test_lost_credit_and_new_error_are_caught(self):
        head = side()
        head[ROSTER[2]]["rows"][1] = row("0x00300050", "PARTIAL")
        head[ROSTER[2]]["expected"][1]["status"] = "PARTIAL"
        head[ROSTER[0]]["error"] = "C2065: undeclared identifier"
        result = self.sides(head)
        self.assertFalse(result["ok"])
        self.assertEqual(result["counts"]["lost_credit"], 1)
        self.assertEqual(result["counts"]["new_compiler_errors"], 1)
        self.assertEqual(result["head_errors"], [ROSTER[0]])

    def test_clean_full_side_match_passes(self):
        # (d) Identical complete sides, written and read back through side.json/table.json.
        base = finish(batches(side(), (ROSTER[:2], ROSTER[2:])), self.root / "base")
        head = finish(batches(side(), ([ROSTER[0]], ROSTER[1:])), self.root / "head", baseline=base)
        trees = dict.fromkeys(harness.CHECKER_TREES, "0" * 40)
        for name, sha, table, baseline_sha in (("base", "1" * 40, base, None), ("head", "2" * 40, head, "1" * 40)):
            harness.write_json(self.root / name / "table.json", table)
            harness.write_json(self.root / name / "side.json", {
                "side": name, "sha": sha, "checker": PIN["checker"], "checker_trees": trees, "roster": ROSTER,
                "roster_sha256": harness.roster_digest(ROSTER), "baseline_sha": baseline_sha})
        result = harness.verify(self.root / "base", self.root / "head", expect=len(ROSTER))
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["failures"], [])
        self.assertEqual(result["units"], 3)
        self.assertEqual(result["counts"]["gained"], 0)
        cli = subprocess.run(
            [sys.executable, "-B", str(Path(harness.__file__).resolve()), "verify",
             "--base-dir", str(self.root / "base"), "--head-dir", str(self.root / "head"),
             "--expect-units", str(len(ROSTER))],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertTrue(json.loads(cli.stdout)["ok"])

    def test_verify_refuses_another_checker(self):
        trees = dict.fromkeys(harness.CHECKER_TREES, "0" * 40)
        for name, checker in (("base", PIN["checker"]), ("head", "f" * 64)):
            harness.write_json(self.root / name / "table.json", side())
            harness.write_json(self.root / name / "side.json", {
                "side": name, "sha": "1" * 40, "checker": checker, "checker_trees": trees, "roster": ROSTER,
                "roster_sha256": harness.roster_digest(ROSTER), "baseline_sha": "1" * 40})
        with self.assertRaises(harness.HarnessError):
            harness.verify(self.root / "base", self.root / "head", expect=len(ROSTER))


class Rosters(unittest.TestCase):
    def test_missing_unit_is_refused(self):
        with self.assertRaises(harness.HarnessError):
            harness.complete_side(batches(side(), (ROSTER[:2],)), ROSTER)

    def test_unit_in_two_batches_is_refused(self):
        with self.assertRaises(harness.HarnessError):
            harness.complete_side(batches(side(), (ROSTER, ROSTER[2:])), ROSTER)

    def test_different_keys_are_refused(self):
        base = side()
        head = {tu: base[tu] for tu in reversed(ROSTER)}
        with self.assertRaises(harness.HarnessError):
            harness.compare_sides(base, head, ROSTER)

    def test_pins_on_this_checkout(self):
        try:
            sha = subprocess.run(["git", "-C", str(harness.REPO_ROOT), "rev-parse", "HEAD"], check=True,
                                 capture_output=True).stdout.decode().strip()
            pinned = harness.pins(harness.REPO_ROOT, sha, sha, expect=None)
        except (subprocess.CalledProcessError, FileNotFoundError, OSError) as error:
            self.skipTest(f"no usable checkout or checker inputs here: {error}")
        self.assertEqual(pinned["base"], sha)
        self.assertEqual(pinned["checker"], PIN["checker"])
        self.assertEqual(pinned["units"], len(pinned["roster"]))
        self.assertTrue(all(not path.endswith((".cpp", ".c")) for path in pinned["nightly_only"]),
                        "a nightly-only unit has a lower-case extension")
        json.dumps(pinned)

    def test_compiler_error_on_both_sides_is_refused(self):
        broken = {"src/Unit.cpp": outcome("src/Unit.cpp", [], error="C2065: undeclared")}
        result = harness.compare_sides(broken, broken, ["src/Unit.cpp"])
        self.assertFalse(result["ok"])
        self.assertEqual(result["base_errors"], ["src/Unit.cpp"])
        self.assertEqual(result["head_errors"], ["src/Unit.cpp"])
        self.assertIn("base_compiler_errors=1", result["failures"])
        self.assertIn("head_compiler_errors=1", result["failures"])

    def test_compiler_error_on_base_side_only_is_refused(self):
        base = {"src/Unit.cpp": outcome("src/Unit.cpp", [], error="C2065: undeclared")}
        head = {"src/Unit.cpp": outcome("src/Unit.cpp", [row("0x00401000")])}
        result = harness.compare_sides(base, head, ["src/Unit.cpp"])
        self.assertFalse(result["ok"])
        self.assertEqual(result["base_errors"], ["src/Unit.cpp"])
        self.assertEqual(result["head_errors"], [])
        self.assertIn("base_compiler_errors=1", result["failures"])


if __name__ == "__main__":
    unittest.main()
