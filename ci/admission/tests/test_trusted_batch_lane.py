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
        # The claim re-verifies the decision's rollout against this run's repository rollout.
        "BFME_OBJECT_DRIFT_MODE": "report",
        "BFME_OBJECT_DRIFT_GENERATION": "1",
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
            "automatic_kind": "trusted-batch", "object_drift_mode": "report", "object_drift_generation": 1,
            "drift_policy": "ordinary", "cleanup_class": "none",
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

    def reserve(self, number):
        pr = batch_pr(number=number)
        book = LedgerApi(True, [pr], {number: [f"src/f{i}.cpp" for i in range(12)]})
        book.run_id = ADMISSION_RUN
        with redirect_stdout(io.StringIO()):
            admit.handle(book, number, CONFIG, MAIN, None, CLOCK, source_proof=lambda *_: None, trusted_batch=True)
        binding = {"number": number, "head": HEAD, "base": MAIN, "event_association": "OWNER"}
        decision = {
            "version": 1, "repo": admit.REPO_ID, "number": number, "base": MAIN, "head": HEAD,
            "tree": TREE, "kind": "wide", "plan": "5" * 64, "automatic_author": 424242,
            "automatic_kind": "trusted-batch", "object_drift_mode": "report", "object_drift_generation": 1,
            "drift_policy": "ordinary", "cleanup_class": "none",
        }
        return pr, book, binding, decision

    def test_decision_needs_all_four_policy_fields(self):
        _pr, _book, binding, decision = self.reserve(420)
        self.assertTrue(fork_admission.decision_matches(decision, binding))
        for name in ("drift_policy", "cleanup_class", "object_drift_mode", "object_drift_generation"):
            missing = dict(decision)
            del missing[name]
            with self.subTest(missing=name):
                self.assertFalse(fork_admission.decision_matches(missing, binding))
        for bad in ({"drift_policy": "unknown"}, {"cleanup_class": "class-Z"}, {"object_drift_mode": "off"},
                    {"object_drift_generation": 0}, {"drift_policy": "merge-group", "cleanup_class": "merge-group"}):
            with self.subTest(bad=bad):
                self.assertFalse(fork_admission.decision_matches(dict(decision, **bad), binding))

    def test_claim_rechecks_policy_rollout_and_the_live_trailer(self):
        original = admit.ledger.days
        admit.ledger.days = lambda clock=None: original(CLOCK)
        try:
            plain, class_b = "", "Cleanup: class-B"
            attested = {"drift_policy": "attested", "cleanup_class": "attested-drift"}
            # (first live body, latest live body, decision change, env change)
            cases = {
                # A bot dispatch never carries the owner's label event: attested drift is never claimable.
                "attested decision": (plain, plain, attested, {}),
                # The measured rollout must be this run's (missing, mixed or stale is refused).
                "stale generation": (plain, plain, {}, {"BFME_OBJECT_DRIFT_GENERATION": "2"}),
                "mixed mode": (plain, plain, {}, {"BFME_OBJECT_DRIFT_MODE": "enforce"}),
                "missing rollout": (plain, plain, {}, {"BFME_OBJECT_DRIFT_MODE": None}),
                # The live pull request still carries the measured `Cleanup:` class, on both reads.
                "trailer added before the claim": (class_b, class_b, {}, {}),
                "trailer removed after the claim": (class_b, plain, {"cleanup_class": "class-B"}, {}),
                "trailer edited between reads": (plain, class_b, {}, {}),
            }
            for index, (name, (first, latest, change, env_change)) in enumerate(cases.items()):
                with self.subTest(case=name):
                    pr, book, binding, decision = self.reserve(430 + index)
                    env = receiver_env()
                    for key, value in env_change.items():
                        if value is None:
                            env.pop(key)
                        else:
                            env[key] = value
                    receiver = Receiver(dict(pr, body=first), latest_pr=dict(pr, body=latest))
                    self.assertFalse(fork_admission.claim_compiler(
                        receiver, book, admit.ledger, binding, dict(decision, **change), env))
            # The unchanged class-B pull request claims once with its class-B decision.
            pr, book, binding, decision = self.reserve(450)
            self.assertTrue(fork_admission.claim_compiler(
                Receiver(dict(pr, body="Cleanup: class-B")), book, admit.ledger, binding,
                dict(decision, cleanup_class="class-B"), receiver_env()))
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


TRUSTED_ROLES_JSON = '["OWNER","MEMBER","COLLABORATOR"]'


class ExpressionError(ValueError):
    pass


def _tokens(text):
    import re
    spec = re.compile(r"\s*(?:(?P<str>'(?:[^']|'')*')|(?P<num>\d+)|(?P<op>==|!=|&&|\|\||!|\(|\)|,)"
                      r"|(?P<name>[A-Za-z_][A-Za-z0-9_\-]*(?:\.[A-Za-z_][A-Za-z0-9_\-]*)*))")
    pos, out = 0, []
    text = text.strip()
    while pos < len(text):
        match = spec.match(text, pos)
        if not match or match.end() == pos:
            raise ExpressionError(f"cannot parse {text[pos:pos + 40]!r}")
        pos = match.end()
        kind = match.lastgroup
        value = match.group(kind)
        if kind == "str":
            value = value[1:-1].replace("''", "'")
        elif kind == "num":
            value = int(value)
        out.append((kind, value))
    return out


def evaluate_expression(text, context):
    """Evaluate the GitHub Actions expression subset the source-rule `if:` conditions use.

    Literals, property paths, ==, !=, !, &&, ||, parentheses, contains() and fromJSON(). Missing
    properties are null; comparisons between different types coerce to numbers, strings compare
    case-insensitively, exactly as GitHub documents."""
    import json
    import math
    tokens = _tokens(text)
    index = 0

    def peek():
        return tokens[index] if index < len(tokens) else (None, None)

    def take(expected=None):
        nonlocal index
        token = peek()
        if expected is not None and token[1] != expected:
            raise ExpressionError(f"expected {expected!r}, found {token[1]!r}")
        index += 1
        return token

    def number(value):
        if value is None:
            return 0
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, (int, float)):
            return value
        if isinstance(value, str):
            try:
                return float(value) if value.strip() else 0
            except ValueError:
                return math.nan
        return math.nan

    def equal(left, right):
        if type(left) is type(right):
            return left.casefold() == right.casefold() if isinstance(left, str) else left == right
        return number(left) == number(right)

    def truthy(value):
        return value not in (None, False, 0, "") and not (isinstance(value, float) and math.isnan(value))

    def primary():
        kind, value = take()
        if value == "(":
            inner = disjunction()
            take(")")
            return inner
        if value == "!":
            return not truthy(primary())
        if kind in ("str", "num"):
            return value
        if kind == "name":
            if value in ("true", "false"):
                return value == "true"
            if value == "null":
                return None
            if peek()[1] == "(":
                take("(")
                args = []
                if peek()[1] != ")":
                    args.append(disjunction())
                    while peek()[1] == ",":
                        take(",")
                        args.append(disjunction())
                take(")")
                if value == "fromJSON":
                    return json.loads(args[0])
                if value == "contains":
                    haystack, needle = args
                    if isinstance(haystack, list):
                        return any(equal(item, needle) for item in haystack)
                    return str(needle).casefold() in str(haystack).casefold()
                raise ExpressionError(f"unsupported function {value}")
            node = context
            for part in value.split("."):
                node = node.get(part) if isinstance(node, dict) else None
            return node
        raise ExpressionError(f"unexpected token {value!r}")

    def comparison():
        left = primary()
        while peek()[1] in ("==", "!="):
            operator = take()[1]
            right = primary()
            left = equal(left, right) if operator == "==" else not equal(left, right)
        return left

    def conjunction():
        left = comparison()
        while peek()[1] == "&&":
            take("&&")
            right = comparison()
            left = right if truthy(left) else left
        return left

    def disjunction():
        left = conjunction()
        while peek()[1] == "||":
            take("||")
            right = conjunction()
            left = left if truthy(left) else right
        return left

    result = disjunction()
    if index != len(tokens):
        raise ExpressionError(f"trailing tokens in {text!r}")
    return truthy(result)


def _block_if(text, start, stop):
    """The folded `if: >-` expression between the `start` marker and the next `stop` marker."""
    body = text.split(start, 1)[1].split(stop, 1)[0]
    lines = body.split("if: >-\n", 1)[1].splitlines()
    return " ".join(line.strip() for line in lines)


class TrustedBatchWorkflowTests(unittest.TestCase):
    def test_expression_evaluator_follows_github_semantics(self):
        ctx = {"github": {"repository_id": "1464323350", "event": {"pull_request": {"head": {"repo": {"id": 7}}}}},
               "vars": {"X": "yes"}}
        self.assertTrue(evaluate_expression("github.repository_id == '1464323350'", ctx))
        self.assertTrue(evaluate_expression("github.event.pull_request.head.repo.id != 1464323350", ctx))
        self.assertTrue(evaluate_expression("vars.X == 'YES' && !(vars.Y == 'yes')", ctx))
        self.assertTrue(evaluate_expression("github.event.changes.base.ref.from == null", ctx))
        self.assertTrue(evaluate_expression("github.event.missing != ''", ctx) is False)
        self.assertTrue(evaluate_expression(f"contains(fromJSON('{TRUSTED_ROLES_JSON}'), 'member')", ctx))
        self.assertFalse(evaluate_expression(f"contains(fromJSON('{TRUSTED_ROLES_JSON}'), 'CONTRIBUTOR')", ctx))
        self.assertTrue(evaluate_expression("(vars.X == 'no' || vars.X == 'yes') && true", ctx))

    def test_rules_workflow_leaves_every_label_event_to_managed_pr(self):
        rules = (ROOT / ".github/workflows/rules.yml").read_text(encoding="utf-8")
        on_block = rules.split("\npermissions:")[0]
        self.assertIn("types: [opened, reopened, synchronize, ready_for_review, labeled, unlabeled, edited]", on_block)

        # A label event never runs the source rules here, so it gets its own concurrency group and can never
        # cancel a real source-rules run for the same pull request.
        concurrency = rules.split("\nconcurrency:\n")[1].split("\njobs:\n")[0]
        label_iso = "format('label-{0}', github.run_id)"
        self.assertIn(label_iso, concurrency)
        self.assertIn("github.event.action == 'labeled' || github.event.action == 'unlabeled'", concurrency)
        self.assertNotIn("trusted-batch", concurrency)
        self.assertLess(concurrency.index(label_iso), concurrency.index("github.event.pull_request.number"))

        job_if = rules.split("  source-rules:\n")[1].split("\n    runs-on:")[0]
        self.assertIn("github.event.action != 'labeled' && github.event.action != 'unlabeled'", job_if)
        self.assertNotIn("trusted-batch", job_if)

    def test_admission_workflow_filters_labeled_events_to_trusted_batch(self):
        admission = (ROOT / ".github/workflows/admission.yml").read_text(encoding="utf-8")
        job_if = admission.split("  admit:\n")[1].split("\n    runs-on:")[0]
        self.assertIn("github.event_name != 'pull_request_target' || github.event.action != 'labeled'", job_if)
        self.assertIn("github.event.label.name == 'trusted-batch'", job_if)
        self.assertIn("vars.BFME_TRUSTED_BATCH_LANE == 'yes'", job_if)
        self.assertIn("github.event.pull_request.head.repo.id == 1464323350", job_if)

    def test_source_rules_publication_is_mutually_exclusive_between_rules_and_managed_pr(self):
        """Evaluate the real `if:` conditions of both workflows over every event and configuration."""
        rules = (ROOT / ".github/workflows/rules.yml").read_text(encoding="utf-8")
        managed = (ROOT / ".github/workflows/managed-pr.yml").read_text(encoding="utf-8")
        rules_if = _block_if(rules, "  source-rules:\n", "\n    runs-on:")
        intake_if = _block_if(managed, "  intake:\n", "\n    name:")
        auth_if = _block_if(managed, "      - name: Confirm the current change and repository visibility\n",
                            "\n        shell:")
        evaluate_if = _block_if(managed, "      - name: Evaluate the source rules without credentials\n",
                                "\n        id:")

        # rules.yml must never re-enable duplicate PR runs based on BFME_PR_COMPACT.
        self.assertNotIn("BFME_PR_COMPACT", rules_if)
        # managed-pr.yml authorize excludes only auto-admission external forks. It owns trusted-batch label
        # events: `gh pr create --label` fires `opened` before the label exists, and the opened and labeled runs
        # share one cancel-in-progress group, so the surviving run must read the live label itself.
        self.assertNotIn("trusted-batch", auth_if)
        self.assertIn("steps.authorize.outcome == 'success'", evaluate_if)
        concurrency = managed.split("\nconcurrency:\n")[1].split("\njobs:\n")[0]
        self.assertIn("github.event.label.name != 'trusted-batch'", concurrency)
        self.assertIn("github.event.label.name == 'trusted-batch'", intake_if)

        rules_dispatch = {"bfme-source-refresh", "bfme-source-recheck"}
        managed_dispatch = {"bfme-remeasure"}
        pr_actions = {"opened", "reopened", "synchronize", "ready_for_review", "labeled", "unlabeled", "edited"}
        cases = [("merge_group", "checks_requested", "", False)]
        cases += [("repository_dispatch", action, "", False) for action in sorted(rules_dispatch | managed_dispatch)]
        for action in sorted(pr_actions - {"labeled", "unlabeled", "edited"}):
            cases.append(("pull_request_target", action, "", False))
        for action in ("labeled", "unlabeled"):
            for label in ("trusted-batch", "boat-ok", "unrelated"):
                cases.append(("pull_request_target", action, label, False))
        cases += [("pull_request_target", "edited", "", False), ("pull_request_target", "edited", "", True)]

        checked = 0
        for auto_adm in ("yes", ""):
            for lane in ("yes", ""):
                for queue in ("yes", ""):
                    for head_same in (False, True):
                        for assoc in ("OWNER", "MEMBER", "COLLABORATOR", "CONTRIBUTOR", "NONE"):
                            for event, action, label, base_edit in cases:
                                pr = {"number": 410, "author_association": assoc, "draft": False,
                                      "head": {"repo": {"id": admit.REPO_ID if head_same else 999999}},
                                      "base": {"ref": "main", "repo": {"id": admit.REPO_ID}}}
                                payload = {"action": action}
                                if event == "pull_request_target":
                                    payload["pull_request"] = pr
                                    if label:
                                        payload["label"] = {"name": label}
                                    if action == "edited":
                                        payload["changes"] = {"base": {"ref": {"from": "old"}}} if base_edit else {}
                                if event == "merge_group":
                                    payload["merge_group"] = {"base_ref": "refs/heads/main"}
                                ctx = {"github": {"repository_id": str(admit.REPO_ID),
                                                  "repository": "Open-BFME/BFME2-Rebuild",
                                                  "ref": "refs/heads/main" if event != "merge_group"
                                                  else "refs/heads/gh-readonly-queue/main/pr-410",
                                                  "event_name": event, "event": payload, "actor_id": "41898282"},
                                       "vars": {"BFME_AUTO_ADMISSION": auto_adm, "BFME_TRUSTED_BATCH_LANE": lane,
                                                "BFME_MERGE_QUEUE_ENABLED": queue}}
                                in_rules = event != "repository_dispatch" or action in rules_dispatch
                                in_managed = event == "pull_request_target" or (
                                    event == "repository_dispatch" and action in managed_dispatch)
                                r = in_rules and evaluate_expression(rules_if, ctx)
                                m = (in_managed and evaluate_expression(intake_if, ctx)
                                     and evaluate_expression(auth_if, ctx))
                                key = (event, action, label, base_edit, head_same, assoc, auto_adm, lane, queue)
                                checked += 1
                                self.assertFalse(r and m, f"Two source-rule publishers for {key}")
                                if event == "pull_request_target" and action in pr_actions - {"labeled", "unlabeled",
                                                                                              "edited"}:
                                    self.assertTrue(r or m, f"No source-rule publisher for {key}")
                                if event == "pull_request_target" and label == "trusted-batch":
                                    # Any (un)label of trusted-batch re-checks the live label in managed-pr.yml.
                                    self.assertTrue(m and not r, f"Trusted-batch label owner for {key}")
                                if event == "pull_request_target" and label == "unrelated":
                                    self.assertFalse(r or m, f"An unrelated label re-ran the source rules: {key}")
                                if action == "edited":
                                    self.assertEqual(r or m, base_edit, f"Edited routing for {key}")
                                if event == "merge_group":
                                    self.assertEqual((r, m), (queue == "yes", False), f"Queue routing for {key}")
        self.assertEqual(checked, 2 * 2 * 2 * 2 * 5 * len(cases))


if __name__ == "__main__":
    unittest.main()
