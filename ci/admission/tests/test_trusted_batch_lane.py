"""End-to-end tests for the fail-closed Trusted Owner/Fleet Final-Composition Batch Lane."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ci/admission/tests"))
sys.path.insert(0, str(ROOT / "ci/managed-check"))
sys.path.insert(0, str(ROOT / "tools/gates"))

from test_admit import BUDGET, CLOCK, CONFIG, HEAD, MAIN, TREE, LedgerApi, admit, fork_pr  # noqa: E402
import fork_admission  # noqa: E402
import github_io  # noqa: E402
import workflow as source_workflow  # noqa: E402

ADMISSION_RUN = "77"


def batch_pr(number=410, *, same_repo=True, association="OWNER", labels=("trusted-batch",), draft=False):
    pr = fork_pr(number=number)
    pr["draft"] = draft
    pr["author_association"] = association
    pr["head"]["repo"] = {"id": admit.REPO_ID if same_repo else 999999}
    pr["labels"] = [{"name": name} for name in labels]
    return pr


def receiver_env(run="910", attempt="1", *, batch_enabled=True):
    env = {
        "BFME_AUTO_ADMISSION": "yes",
        "BFME_PR_COMPACT": "yes",
        "BFME_ADMISSION_DAILY_TOTAL": "150",
        "BFME_ADMISSION_DAILY_PER_AUTHOR": "30",
        "GITHUB_EVENT_NAME": "repository_dispatch",
        "GITHUB_ACTOR_ID": "41898282",
        "BFME_TRIGGERING_ACTOR": "github-actions[bot]",
        "GITHUB_RUN_ATTEMPT": attempt,
        "GITHUB_RUN_ID": run,
    }
    if batch_enabled:
        env["BFME_TRUSTED_BATCH_LANE"] = "yes"
    return env


class Receiver:
    def __init__(self, pr, *, latest_pr=None, event="pull_request_target"):
        self.pr = pr
        self.latest_pr = pr if latest_pr is None else latest_pr
        self.event = event
        self.calls = 0

    def current(self, _binding):
        self.calls += 1
        return self.pr if self.calls == 1 else self.latest_pr

    def call(self, path):
        assert path == f"actions/runs/{ADMISSION_RUN}", path
        return {
            "id": int(ADMISSION_RUN),
            "run_attempt": 1,
            "repository": {"id": admit.REPO_ID},
            "path": ".github/workflows/admission.yml",
            "status": "in_progress",
            "conclusion": None,
            "event": self.event,
            "head_sha": HEAD,
            "head_branch": "main",
        }


class TrustedBatchAdmissionTests(unittest.TestCase):
    def test_eligibility_requires_same_repo_role_and_label(self):
        self.assertTrue(admit.trusted_batch_eligible(batch_pr()))
        self.assertTrue(admit.trusted_batch_eligible(batch_pr(association="MEMBER")))
        self.assertTrue(admit.trusted_batch_eligible(batch_pr(association="COLLABORATOR")))
        # External fork NEVER qualifies even with label and OWNER/CONTRIBUTOR association.
        self.assertFalse(admit.trusted_batch_eligible(batch_pr(same_repo=False, association="NONE")))
        self.assertFalse(admit.trusted_batch_eligible(batch_pr(same_repo=False, association="OWNER")))
        # Missing label or non-maintainer role NEVER qualifies.
        self.assertFalse(admit.trusted_batch_eligible(batch_pr(labels=())))
        self.assertFalse(admit.trusted_batch_eligible(batch_pr(labels=("boat-ok",))))
        self.assertFalse(admit.trusted_batch_eligible(batch_pr(association="CONTRIBUTOR")))

    def test_decide_admits_multi_tu_trusted_batch_and_keeps_public_fork_defenses_untouched(self):
        twelve_src = [f"src/file_{i}.cpp" for i in range(12)]
        mixed = [f"src/file_{i}.cpp" for i in range(10)] + ["include/Game/Foo.h"]

        # Disabled switch -> falls back to existing <=8 path hold.
        self.assertEqual(admit.decide(batch_pr(), twelve_src, CONFIG, trusted_batch=False)[0], "wait")

        # Enabled switch + eligible PR -> admits 12 src/ files and mixed src/+include/ batches.
        self.assertEqual(
            admit.decide(batch_pr(), twelve_src, CONFIG, trusted_batch=True),
            ("admit-trusted-batch", "success", admit.ADMITTED_TRUSTED_BATCH),
        )
        self.assertEqual(
            admit.decide(batch_pr(), mixed, CONFIG, trusted_batch=True),
            ("admit-trusted-batch", "success", admit.ADMITTED_TRUSTED_BATCH),
        )

        # Public fork PR EVEN WITH trusted-batch label keeps all existing defenses untouched!
        labeled_fork = batch_pr(same_repo=False, association="NONE")
        self.assertEqual(
            admit.decide(labeled_fork, twelve_src, CONFIG, trusted_batch=True),
            ("wait", "pending", "Held: source-only admission covers at most eight paths"),
        )
        self.assertEqual(admit.decide(labeled_fork, mixed, CONFIG, auto_headers=False, trusted_batch=True)[0], "wait")
        self.assertEqual(admit.decide(labeled_fork, mixed, CONFIG, auto_headers=True, trusted_batch=True)[0], "admit-wide")

        # Protected paths, >60 files, and drafts are ALWAYS refused even for trusted-batch.
        self.assertEqual(admit.decide(batch_pr(), [".github/workflows/state.yml"], CONFIG, trusted_batch=True)[0], "never")
        self.assertEqual(admit.decide(batch_pr(), ["ci/admission/admit.py"], CONFIG, trusted_batch=True)[0], "wait")
        self.assertEqual(admit.decide(batch_pr(), ["config/map.json"], CONFIG, trusted_batch=True)[0], "wait")
        self.assertEqual(
            admit.decide(batch_pr(), [f"src/f{i}.cpp" for i in range(61)], CONFIG, trusted_batch=True)[0], "wait"
        )
        self.assertEqual(admit.decide(batch_pr(draft=True), twelve_src, CONFIG, trusted_batch=True)[0], "draft")

    def test_trusted_batch_never_skips_via_ancestor_boat_pass(self):
        pr = batch_pr(number=411)
        files = [f"src/Code/f{i}.cpp" for i in range(10)]
        api = LedgerApi(True, [pr], {411: files})
        api.run_id = ADMISSION_RUN
        with mock.patch.object(admit, "prior_boat_pass", side_effect=AssertionError("trusted-batch must never skip")), \
             redirect_stdout(io.StringIO()):
            out = admit.handle(
                api, 411, CONFIG, MAIN, None, CLOCK,
                source_proof=lambda *_: None, refresh=True,
                allow_ancestor_skip=True, trusted_batch=True,
            )
        self.assertIn("admitted by rule", out)
        item = admit.ledger.find(api, 411, HEAD, MAIN, CLOCK)
        self.assertEqual(item["kind"], "trusted-batch")

    def test_receiver_seam_claims_trusted_batch_once_and_rejects_forgery_or_unlabel(self):
        pr = batch_pr(number=412)
        files = [f"src/f{i}.cpp" for i in range(12)]
        book = LedgerApi(True, [pr], {412: files})
        book.run_id = ADMISSION_RUN
        with redirect_stdout(io.StringIO()):
            out = admit.handle(
                book, 412, CONFIG, MAIN, None, CLOCK,
                source_proof=lambda *_: None, trusted_batch=True,
            )
        self.assertIn("admitted by rule", out)
        binding = {"number": 412, "head": HEAD, "base": MAIN, "event_association": "OWNER"}
        decision = {
            "version": 1, "repo": admit.REPO_ID, "number": 412, "base": MAIN, "head": HEAD,
            "tree": TREE, "kind": "wide", "plan": "5" * 64, "automatic_author": 424242,
            "automatic_kind": "trusted-batch",
        }

        # authority() grants automatic_batch_allowed ONLY to eligible PR when switch is enabled.
        self.assertTrue(fork_admission.authority(pr, binding, receiver_env()).get("automatic_batch_allowed"))
        self.assertNotIn("automatic_batch_allowed",
                         fork_admission.authority(pr, binding, receiver_env(batch_enabled=False)))
        labeled_fork = batch_pr(number=412, same_repo=False, association="NONE")
        self.assertNotIn("automatic_batch_allowed",
                         fork_admission.authority(labeled_fork, binding, receiver_env()))

        # trusted_batch_eligible enforces <=60 changed paths and <=512 affected TUs.
        self.assertTrue(fork_admission.trusted_batch_eligible(
            {"changed_paths": files, "request_paths": [f"src/t{i}.cpp" for i in range(512)]}
        ))
        self.assertFalse(fork_admission.trusted_batch_eligible(
            {"changed_paths": files, "request_paths": [f"src/t{i}.cpp" for i in range(513)]}
        ))

        # Disjoint ancestor publish is strictly disabled for trusted-batch (exact base SHA required).
        self.assertFalse(github_io._allow_disjoint_publish(
            {"kind": "compile", "automatic_kind": "trusted-batch"}, {"kind": "ok"}
        ))

        original = admit.ledger.days
        admit.ledger.days = lambda clock=None: original(CLOCK)
        try:
            # Disabled switch refuses claim.
            self.assertFalse(fork_admission.claim_compiler(
                Receiver(pr), book, admit.ledger, binding, decision, receiver_env(batch_enabled=False)
            ))
            # Forged external fork refuses claim.
            self.assertFalse(fork_admission.claim_compiler(
                Receiver(labeled_fork), book, admit.ledger, binding, decision, receiver_env()
            ))
            # Label removed between first and second live PR read fails closed.
            unlabeled = batch_pr(number=412, labels=())
            self.assertFalse(fork_admission.claim_compiler(
                Receiver(pr, latest_pr=unlabeled), book, admit.ledger, binding, decision, receiver_env()
            ))
            # Re-reserve cleanly on a fresh PR number and verify single-use claim succeeds once.
            pr2 = batch_pr(number=413)
            book2 = LedgerApi(True, [pr2], {413: files})
            book2.run_id = ADMISSION_RUN
            with redirect_stdout(io.StringIO()):
                admit.handle(book2, 413, CONFIG, MAIN, None, CLOCK, source_proof=lambda *_: None, trusted_batch=True)
            b2 = dict(binding, number=413)
            d2 = dict(decision, number=413)
            self.assertTrue(fork_admission.claim_compiler(
                Receiver(pr2), book2, admit.ledger, b2, d2, receiver_env()
            ))
            self.assertEqual(admit.ledger.find(book2, 413, HEAD, MAIN, CLOCK)["claimed_by"],
                             {"run": "910", "attempt": "1"})
            self.assertFalse(fork_admission.claim_compiler(
                Receiver(pr2), book2, admit.ledger, b2, d2, receiver_env(run="911")
            ))
        finally:
            admit.ledger.days = original


class TrustedBatchSourceRulesTests(unittest.TestCase):
    def test_workflow_trusted_batch_waives_only_g6_file_count_and_enforces_all_other_gates(self):
        binding = source_workflow.Binding(
            source_workflow.REPOSITORY, source_workflow.REPOSITORY_ID, 410, MAIN, HEAD, MAIN
        )
        env_on = {"BFME_TRUSTED_BATCH_LANE": "yes"}
        self.assertTrue(source_workflow.trusted_batch_pr(batch_pr(), binding, env_on))
        self.assertFalse(source_workflow.trusted_batch_pr(batch_pr(), binding, {}))
        self.assertFalse(source_workflow.trusted_batch_pr(batch_pr(same_repo=False), binding, env_on))
        self.assertFalse(source_workflow.trusted_batch_pr(batch_pr(labels=()), binding, env_on))

        def run_eval(g1_status, g3_status, g6_findings, *, trusted_batch):
            with tempfile.TemporaryDirectory() as tmp:
                scratch = Path(tmp)
                result_doc = {
                    "status": "fail",
                    "base_tree": "1" * 40,
                    "head_tree": "2" * 40,
                    "policy_sha256": "3" * 64,
                    "gates": [
                        {"id": "G1", "status": g1_status, "findings": [] if g1_status == "pass" else [{"rule": "G1", "path": "ci/x.py", "line": 1, "message": "bad path", "remedy": "remove path"}]},
                        {"id": "G2", "status": "pass", "findings": []},
                        {"id": "G3", "status": g3_status, "findings": [] if g3_status == "pass" else [{"rule": "G3", "path": "src/a.cpp", "line": 1, "message": "asm", "remedy": "remove asm"}]},
                        {"id": "G4", "status": "pass", "findings": []},
                        {"id": "G5", "status": "pass", "findings": []},
                        {"id": "G6", "status": "fail", "findings": g6_findings},
                        {"id": "G7", "status": "pass", "findings": []},
                        {"id": "G8", "status": "pass", "findings": []},
                    ],
                }
                def fake_run(argv, **_kw):
                    Path(argv[argv.index("--json") + 1]).write_text(json.dumps(result_doc), encoding="utf-8")
                    return mock.Mock(returncode=1)
                fake_repo = mock.Mock()
                fake_repo.repo = scratch / "objects.git"
                fake_repo.rev.return_value = "1" * 40
                with mock.patch.object(source_workflow, "Git", return_value=fake_repo), \
                     mock.patch.object(source_workflow, "verify_received"), \
                     mock.patch.object(source_workflow, "compose", return_value=("2" * 40, "verified-merge-ref")), \
                     mock.patch.object(source_workflow.subprocess, "run", side_effect=fake_run), \
                     mock.patch.object(source_workflow, "append_advisory", side_effect=lambda r, *_a: r):
                    receipt, _ = source_workflow.evaluate_bound(binding, scratch, trusted_batch=trusted_batch)
                return receipt

        scope_only = [{"rule": "G6", "path": "src/a.cpp", "line": 1,
                       "message": "12 source files contain real changes beyond Draft include/use updates (limit 3)",
                       "remedy": "split into smaller PRs"}]
        # Public/default path STILL fails G6.
        r_public = run_eval("pass", "pass", scope_only, trusted_batch=False)
        self.assertEqual(r_public["state"], "fail")
        self.assertEqual(r_public["states"]["G6"], "failure")

        # Trusted-batch with G1..G5, G7..G8 passing waives ONLY the G6 file-count message.
        r_batch = run_eval("pass", "pass", scope_only, trusted_batch=True)
        self.assertEqual(r_batch["state"], "pass")
        self.assertEqual(r_batch["states"]["G6"], "success")

        # G3 failure (or G1 failure, or non-count G6 finding) MUST STILL FAIL even in trusted-batch!
        r_g3 = run_eval("pass", "fail", scope_only, trusted_batch=True)
        self.assertEqual(r_g3["state"], "fail")
        self.assertEqual(r_g3["states"]["G3"], "failure")

        r_g1 = run_eval("fail", "pass", scope_only, trusted_batch=True)
        self.assertEqual(r_g1["state"], "fail")
        self.assertEqual(r_g1["states"]["G1"], "failure")
        self.assertEqual(r_g1["states"]["G6"], "failure")

        r_other_g6 = run_eval(
            "pass", "pass",
            scope_only + [{"rule": "G6", "path": "src/b.cpp", "line": 1, "message": "unrelated scope violation", "remedy": "fix scope"}],
            trusted_batch=True,
        )
        self.assertEqual(r_other_g6["state"], "fail")
        self.assertEqual(r_other_g6["states"]["G6"], "failure")

    def test_workflow_publish_revalidates_exact_base_and_live_label_for_trusted_batch(self):
        binding = source_workflow.Binding(
            source_workflow.REPOSITORY, source_workflow.REPOSITORY_ID, 410, MAIN, HEAD, MAIN
        )
        receipt = {
            "base": MAIN, "head": HEAD, "tools_commit": MAIN, "tree": TREE,
            "projection": "verified-merge-ref", "policy_sha256": "4" * 64,
            "state": "pass", "overall": "success",
            "states": dict.fromkeys(source_workflow.RULES, "success"),
        }
        seen_allow_disjoint = []

        class FakeGh:
            def __init__(self, pr):
                self._pr = pr
                self.statuses = []
            def current(self, *, allow_disjoint=False):
                seen_allow_disjoint.append(allow_disjoint)
                return self._pr
            def status(self, state, run, outcome):
                self.statuses.append((state, run, outcome))

        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "out.txt"
            summary_file = Path(tmp) / "sum.md"
            env = {
                "GH_TOKEN": "t" * 24,
                "GITHUB_RUN_ID": "999",
                "GITHUB_OUTPUT": str(out_file),
                "GITHUB_STEP_SUMMARY": str(summary_file),
                "RULE_STATUS": json.dumps(receipt),
                "SOURCE_TRUSTED_BATCH": "yes",
                "BFME_TRUSTED_BATCH_LANE": "yes",
            }
            # 1. Valid live trusted-batch PR -> allow_disjoint=False checked and status published!
            gh_ok = FakeGh(batch_pr())
            with mock.patch.object(source_workflow, "event", return_value=binding), \
                 mock.patch.object(source_workflow, "verified_tools"), \
                 mock.patch.object(source_workflow, "GitHub", return_value=gh_ok):
                rc = source_workflow.publish(dict(env))
            self.assertEqual(rc, 0)
            self.assertEqual(seen_allow_disjoint, [False])
            self.assertEqual(len(gh_ok.statuses), 1)

            # 2. Label removed before publish -> fails closed (no status published)!
            gh_removed = FakeGh(batch_pr(labels=()))
            with mock.patch.object(source_workflow, "event", return_value=binding), \
                 mock.patch.object(source_workflow, "verified_tools"), \
                 mock.patch.object(source_workflow, "GitHub", return_value=gh_removed):
                rc2 = source_workflow.publish(dict(env))
            self.assertEqual(rc2, 1)
            self.assertEqual(gh_removed.statuses, [])


class TrustedBatchWorkflowTests(unittest.TestCase):
    def test_rules_workflow_isolates_unrelated_labels_and_rechecks_unlabeled(self):
        rules = (ROOT / ".github/workflows/rules.yml").read_text(encoding="utf-8")
        on_block = rules.split("\npermissions:")[0]
        self.assertIn("types: [opened, reopened, synchronize, ready_for_review, labeled, unlabeled, edited]", on_block)

        concurrency = rules.split("\nconcurrency:\n")[1].split("\njobs:\n")[0]
        label_iso = "format('label-{0}', github.run_id)"
        self.assertIn(label_iso, concurrency)
        self.assertIn("vars.BFME_TRUSTED_BATCH_LANE != 'yes'", concurrency)
        self.assertIn("github.event.action == 'labeled' || github.event.action == 'unlabeled'", concurrency)
        self.assertIn("github.event.label.name != 'trusted-batch'", concurrency)
        self.assertLess(concurrency.index(label_iso), concurrency.index("github.event.pull_request.number"))

        job_if = rules.split("  source-rules:\n")[1].split("\n    runs-on:")[0]
        self.assertIn("github.event.action != 'labeled' && github.event.action != 'unlabeled'", job_if)
        self.assertIn("(github.event.action == 'labeled' || github.event.action == 'unlabeled')", job_if)
        self.assertEqual(job_if.count("github.event.label.name == 'trusted-batch'"), 2)

    def test_admission_workflow_filters_labeled_events_to_trusted_batch(self):
        admission = (ROOT / ".github/workflows/admission.yml").read_text(encoding="utf-8")
        job_if = admission.split("  admit:\n")[1].split("\n    runs-on:")[0]
        self.assertIn("github.event_name != 'pull_request_target' || github.event.action != 'labeled'", job_if)
        self.assertIn("github.event.label.name == 'trusted-batch'", job_if)
        self.assertIn("vars.BFME_TRUSTED_BATCH_LANE == 'yes'", job_if)
        self.assertIn("github.event.pull_request.head.repo.id == 1464323350", job_if)

    def test_source_rules_publication_is_mutually_exclusive_between_rules_and_managed_pr(self):
        rules = (ROOT / ".github/workflows/rules.yml").read_text(encoding="utf-8")
        managed = (ROOT / ".github/workflows/managed-pr.yml").read_text(encoding="utf-8")
        rules_if = rules.split("  source-rules:\n")[1].split("\n    runs-on:")[0]
        intake_if = managed.split("  intake:\n")[1].split("\n    name:")[0]
        auth_if = managed.split("      - name: Confirm the current change and repository visibility\n")[1].split("\n        shell:")[0]

        # rules.yml must never re-enable duplicate PR runs based on BFME_PR_COMPACT.
        self.assertNotIn("BFME_PR_COMPACT", rules_if)
        # managed-pr.yml authorize must exclude both auto-admission external forks and trusted-batch label events.
        self.assertIn("github.event.action != 'labeled' && github.event.action != 'unlabeled'", auth_if)
        self.assertIn("vars.BFME_TRUSTED_BATCH_LANE == 'yes'", auth_if)
        self.assertIn("github.event.label.name == 'trusted-batch'", auth_if)
        self.assertIn("github.event.pull_request.head.repo.id == 1464323350", auth_if)

        def eval_rules(event, action, label, head_same, assoc, auto_adm, trusted_batch):
            if event == "merge_group":
                return True
            if event == "repository_dispatch":
                return auto_adm and action in ("bfme-source-refresh", "bfme-source-recheck")
            if event != "pull_request_target":
                return False
            is_label = action in ("labeled", "unlabeled")
            is_maint = assoc in ("OWNER", "MEMBER", "COLLABORATOR")
            is_tb = trusted_batch and is_label and label == "trusted-batch" and head_same and is_maint
            is_ext = auto_adm and (not is_label) and (not head_same) and (not is_maint)
            return is_ext or is_tb

        def eval_managed_pr_source_rules(event, action, label, head_same, assoc, auto_adm, trusted_batch):
            if event == "repository_dispatch":
                return action == "bfme-remeasure"
            if event != "pull_request_target":
                return False
            is_label = action in ("labeled", "unlabeled")
            if is_label and label not in ("boat-ok", "trusted-batch"):
                return False
            is_maint = assoc in ("OWNER", "MEMBER", "COLLABORATOR")
            is_ext = auto_adm and (not is_label) and (not head_same) and (not is_maint)
            if is_ext:
                return False
            is_tb = trusted_batch and is_label and label == "trusted-batch" and head_same and is_maint
            if is_tb:
                return False
            return True

        for auto_adm in (False, True):
            for trusted_batch in (False, True):
                for head_same in (False, True):
                    for assoc in ("OWNER", "MEMBER", "COLLABORATOR", "CONTRIBUTOR", "NONE"):
                        for event, action, label in (
                            ("merge_group", "checks_requested", ""),
                            ("repository_dispatch", "bfme-source-refresh", ""),
                            ("repository_dispatch", "bfme-source-recheck", ""),
                            ("repository_dispatch", "bfme-remeasure", ""),
                            ("pull_request_target", "opened", ""),
                            ("pull_request_target", "synchronize", ""),
                            ("pull_request_target", "labeled", "trusted-batch"),
                            ("pull_request_target", "unlabeled", "trusted-batch"),
                            ("pull_request_target", "labeled", "boat-ok"),
                            ("pull_request_target", "labeled", "unrelated"),
                        ):
                            r = eval_rules(event, action, label, head_same, assoc, auto_adm, trusted_batch)
                            m = eval_managed_pr_source_rules(event, action, label, head_same, assoc, auto_adm, trusted_batch)
                            self.assertFalse(
                                r and m,
                                f"Overlap for {(event, action, label, head_same, assoc, auto_adm, trusted_batch)}",
                            )
                            if event == "pull_request_target" and action in ("opened", "synchronize"):
                                self.assertTrue(
                                    r ^ m,
                                    f"Missing publisher for {(event, action, head_same, assoc, auto_adm, trusted_batch)}",
                                )
        self.assertIn("github.event.label.name == 'trusted-batch'", intake_if)


if __name__ == "__main__":
    unittest.main()
