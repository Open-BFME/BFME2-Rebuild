"""Tests for state carry, state.yml concurrency, artifact-first ancestor lookup, and seed lifecycle."""
from pathlib import Path
import sys
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "ci/managed-state"))
sys.path.insert(0, str(ROOT / "ci/managed-check"))

import state_delta  # noqa: E402
import state_fetch  # noqa: E402
import state_origin  # noqa: E402


class StateCarryAndOriginTest(unittest.TestCase):
    def test_report_dirs_and_state_workflow_concurrency(self):
        self.assertIn("ci/queue/", state_delta.REPORT_DIRS)
        self.assertTrue("ci/queue/enqueue.py".startswith(state_delta.REPORT_DIRS))
        text = (ROOT / ".github/workflows/state.yml").read_text(encoding="utf-8")
        concurrency = text.split("\nconcurrency:\n", 1)[1].split("\nenv:\n", 1)[0]
        self.assertIn("(inputs.seed == true || github.event.inputs.seed == 'true') && 'bfme-protected-main-seed'", concurrency)
        self.assertIn("'bfme-protected-main-state'", concurrency)
        self.assertIn("github.event_name == 'push' && github.actor_id == '118344674' && 'bfme-protected-queue-handoff'", concurrency)
        self.assertIn("cancel-in-progress: false", concurrency)

    def test_artifact_first_fallback_finds_artifact_past_run_window(self):
        from common import REPO_ID
        target_sha = "b" * 40

        class FakeApi:
            def call(self, path):
                if path.startswith("actions/workflows/state.yml/runs?"):
                    return {"workflow_runs": []}
                if "actions/artifacts?" in path:
                    return {"artifacts": [{
                        "id": 9001, "name": "bfme-exact-main-state-1", "expired": False,
                        "size_in_bytes": 12345, "digest": "sha256:" + "d" * 64,
                        "workflow_run": {"id": 55555, "head_branch": "main", "repository_id": REPO_ID},
                    }]}
                if path == "actions/runs/55555":
                    return {
                        "id": 55555, "run_attempt": 1, "path": ".github/workflows/state.yml",
                        "head_sha": target_sha, "head_branch": "main", "status": "completed",
                        "event": "workflow_dispatch", "conclusion": "success",
                        "repository": {"id": REPO_ID},
                    }
                raise AssertionError(f"unexpected call: {path}")

        res = state_fetch.select_ancestor_artifact(FakeApi(), ["a" * 40, target_sha])
        self.assertEqual(res, (9001, 12345, "d" * 64))

    def test_artifact_first_fallback_rejects_foreign_repo_and_wrong_attempt(self):
        from common import REPO_ID
        target_sha = "b" * 40

        class FakeApi:
            def call(self, path):
                if path.startswith("actions/workflows/state.yml/runs?"):
                    return {"workflow_runs": []}
                if "actions/artifacts?" in path:
                    return {"artifacts": [
                        {"id": 1, "name": "bfme-exact-main-state-1", "expired": False,
                         "size_in_bytes": 100, "digest": "sha256:" + "e" * 64,
                         "workflow_run": {"id": 111, "head_branch": "main", "repository_id": 999999}},
                        {"id": 2, "name": "bfme-exact-main-state-1", "expired": False,
                         "size_in_bytes": 100, "digest": "sha256:" + "f" * 64,
                         "workflow_run": {"id": 222, "head_branch": "main", "repository_id": REPO_ID}},
                    ]}
                if path == "actions/runs/111":
                    return {"id": 111, "run_attempt": 1, "path": ".github/workflows/state.yml",
                            "head_sha": target_sha, "head_branch": "main", "status": "completed",
                            "event": "push", "conclusion": "success", "repository": {"id": 999999}}
                if path == "actions/runs/222":
                    return {"id": 222, "run_attempt": 2, "path": ".github/workflows/state.yml",
                            "head_sha": target_sha, "head_branch": "main", "status": "completed",
                            "event": "push", "conclusion": "success", "repository": {"id": REPO_ID}}
                return {"workflow_runs": [], "artifacts": []}

        self.assertIsNone(state_fetch.select_ancestor_artifact(FakeApi(), [target_sha]))

    def test_eligible_cancels_obsolete_seed_and_defers_compatible_seed(self):
        from common import REPO_ID
        old_sha, new_sha = "1" * 40, "2" * 40
        seed_run = {
            "id": 777, "head_sha": old_sha, "head_branch": "main",
            "event": "workflow_dispatch", "path": ".github/workflows/state.yml",
            "status": "in_progress", "repository": {"id": REPO_ID},
            "display_title": "Seed protected main state " + old_sha,
        }

        class FakeApi:
            token = "tok"
            def call(self, path):
                if path == "git/ref/heads/main":
                    return {"object": {"sha": new_sha}}
                if path.startswith("actions/workflows/state.yml/runs?"):
                    return {"workflow_runs": [seed_run]}
                return {"workflow_runs": [], "artifacts": []}

        with mock.patch.object(state_origin, "select_run", return_value=None), \
             mock.patch.object(state_origin, "predecessors", return_value=[old_sha]), \
             mock.patch.object(state_origin, "source_changes", return_value={"src/a.cpp"}), \
             mock.patch.object(state_origin, "cancel_run") as cancel_mock:
            self.assertFalse(state_origin.eligible(FakeApi(), new_sha, False, "admit", root=Path(".")))
            cancel_mock.assert_not_called()

        with mock.patch.dict(state_origin.os.environ, {"BFME_STATE_INCREMENTAL_ONLY": "true"}), \
             mock.patch.object(state_origin, "select_run", return_value=None), \
             mock.patch.object(state_origin, "predecessors", return_value=[old_sha]), \
             mock.patch.object(state_origin, "source_changes", return_value=None), \
             mock.patch.object(state_origin, "cancel_run") as cancel_mock:
            self.assertFalse(state_origin.eligible(FakeApi(), new_sha, False, "admit", root=Path(".")))
            cancel_mock.assert_not_called()

        with mock.patch.object(state_origin, "select_run", return_value=None), \
             mock.patch.object(state_origin, "predecessors", return_value=[old_sha]), \
             mock.patch.object(state_origin, "source_changes", return_value=None), \
             mock.patch.object(state_origin, "cancel_run", return_value=True) as cancel_mock:
            self.assertTrue(state_origin.eligible(FakeApi(), new_sha, False, "admit", root=Path(".")))
            cancel_mock.assert_called_once_with(mock.ANY, 777)

    def test_after_seed_dispatches_only_when_main_moved(self):
        sha1, sha2 = "a" * 40, "b" * 40
        class FakeApi:
            def __init__(self, cur): self.cur = cur
            def call(self, path): return {"object": {"sha": self.cur}}
        with mock.patch.object(state_origin, "_dispatch_refresh") as disp:
            state_origin.after_seed(FakeApi(sha1), sha1)
            disp.assert_not_called()
            state_origin.after_seed(FakeApi(sha2), sha1)
            disp.assert_called_once()

    def test_prehashed_carry_matches_measured_gate_digests_for_every_phrase(self):
        import state_evidence
        import state_snapshot
        from reporting import GATES

        def gates(phrase, count):
            # The producer's ordinalized occurrence strings (tools/judge/source_constructs.gate_strings).
            return [f"{phrase}: 0123456789abcdef#{n}" for n in range(1, count + 1)]

        def measured(raw):
            return state_snapshot.compact({"binding": {}, "results": [
                {"tu": "src/a.cpp", "rows": [], "gates": raw, "object_verified": True}]}, {"src/a.cpp"})

        def carried(raw):
            native = state_evidence.native_record({"rows": [], "gates": raw, "object_verified": True})
            return state_snapshot.compact({"binding": {}, "results": [native | {"tu": "src/a.cpp"}]},
                                          {"src/a.cpp"}, prehashed=True)

        self.assertEqual(len(GATES), 17)
        for phrase in GATES:
            with self.subTest(phrase=phrase):
                one, two = gates(phrase, 1), gates(phrase, 2)
                self.assertEqual(measured(one), carried(one))
                self.assertEqual(measured(two), carried(two))
                before = measured(one)["src/a.cpp"]["gate_sha256"]
                after = measured(two)["src/a.cpp"]["gate_sha256"]
                self.assertEqual(len(after), len(before) + 1)
                self.assertTrue(set(before) < set(after))
                self.assertEqual(measured(two), measured(list(two)))
                fingerprint = state_evidence.native_record({"rows": [], "gates": one, "object_verified": True})[
                    "gates"][0]
                self.assertIn(phrase, fingerprint)

    def test_state_routes_refuse_more_than_512_gate_occurrences(self):
        import state_evidence
        import state_snapshot
        for count in (512, 513):
            raw = [f"shortcut: {i:016x}#1" for i in range(count)]
            outcome = {"rows": [], "gates": raw, "object_verified": True}
            calls = (lambda: state_evidence.native_record(outcome),
                     lambda: state_snapshot.compact({"binding": {}, "results": [outcome | {"tu": "src/a.cpp"}]},
                                                    {"src/a.cpp"}))
            for call in calls:
                with self.subTest(count=count):
                    if count == 512:
                        call()
                    else:
                        with self.assertRaisesRegex(ValueError, "512"):
                            call()

    def test_carried_rows_keep_partial_symbols_hashed(self):
        import hashlib
        import state_evidence
        import state_snapshot
        rows = [{"rva": "0x1000", "status": "PARTIAL", "pct": 87.2, "symbol": "?f@@YAXXZ", "size": 9},
                {"rva": "0x1010", "status": "MATCH", "symbol": "?g@@YAXXZ", "credited": True, "proof": "proven"}]
        native = state_evidence.native_record({"rows": rows, "gates": [], "object_verified": False})
        self.assertEqual(native["rows"][0], {"rva": "0x1000", "status": "PARTIAL", "pct": 87.2,
                                             "symbol_sha256": hashlib.sha256(b"?f@@YAXXZ").hexdigest()})
        self.assertNotIn("symbol_sha256", native["rows"][1])
        self.assertNotIn("?f@@YAXXZ", str(native))
        state_evidence.validate_native(native, {"status": "compiled"})
        status = state_snapshot.compact({"binding": {}, "results": [native | {"tu": "src/a.cpp"}]},
                                        {"src/a.cpp"}, prehashed=True)["src/a.cpp"]
        self.assertEqual(status["rows"], {"0x00001000": ["PARTIAL", 87.2], "0x00001010": ["MATCH", 100]})
        self.assertEqual(status["proven"], ["0x00001010"])

    def test_state_yml_not_report_only_and_workflow_invariants(self):
        sha1, sha2 = "a" * 40, "b" * 40
        event = {"ref": "refs/heads/main", "before": sha1, "after": sha2}
        with mock.patch.object(state_origin, "git", return_value=b".github/workflows/state.yml\0"):
            self.assertFalse(state_origin.report_only_push(Path("."), sha2, event))
        with mock.patch.object(state_origin, "git", return_value=b"docs/notes.md\0"):
            self.assertTrue(state_origin.report_only_push(Path("."), sha2, event))
        state_wf = (ROOT / ".github/workflows/state.yml").read_text(encoding="utf-8")
        self.assertIn("uses: ./.github/workflows/state-publish.yml", state_wf)
        self.assertIn("state_origin.py after-seed", state_wf)
        self.assertNotIn("recover_bootstrap", state_wf)
        pr_wf = (ROOT / ".github/workflows/managed-pr.yml").read_text(encoding="utf-8")
        self.assertIn("wide_cache_check", pr_wf)
        self.assertIn("(cd tools/judge && sha256sum -c --quiet bundle.sha256)", pr_wf)
        self.assertNotIn("cd ci/managed-nt2\n", pr_wf)


if __name__ == "__main__":
    unittest.main()
