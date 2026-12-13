"""Check the real protected pre-reservation gate and the controller/receiver seam."""
import copy
import io
from contextlib import redirect_stdout
from pathlib import Path
import sys
from unittest.mock import patch
import json
import unittest

from test_admit import BUDGET, CLOCK, CONFIG, HEAD, MAIN, TREE, LedgerApi, admit, dispatches, fork_pr
from source_approval import CONTEXTS, Unavailable, require_source

POLICY = "d" * 64
RUN = "314159"
FILE = "src/example.cpp"


class ProtectedProof(LedgerApi):
    def __init__(self, pr=None, files=None):
        super().__init__(True, [pr or fork_pr()], {21: files if files is not None else [FILE]})
        target = f"https://github.com/{admit.REPO}/actions/runs/{RUN}"
        self.statuses[HEAD] = [
            {"context": context, "state": "success", "creator": {"id": 41898282}, "target_url": target,
             "description": f"Pass (main {MAIN[:12]})", "id": i}
            for i, context in enumerate(CONTEXTS, start=100)
        ]
        self.run = {"id": int(RUN), "run_attempt": 1, "path": ".github/workflows/managed-pr.yml",
                    "repository": {"id": admit.REPO_ID}, "head_sha": HEAD, "event": "pull_request_target",
                    "status": "completed", "conclusion": "success"}
        self.artifact = {"id": 8, "name": "bfme-source-receipt-1", "expired": False, "size_in_bytes": 211}
        self.receipt = {"repo": admit.REPO_ID, "number": 21, "base": MAIN, "head": HEAD, "tree": TREE,
                        "tools_commit": MAIN, "policy_sha256": POLICY, "run": RUN, "attempt": "1", "state": "pass"}

    def call(self, path):
        if path == f"actions/runs/{RUN}":
            return copy.deepcopy(self.run)
        if path == f"actions/runs/{RUN}/artifacts?per_page=100":
            return {"artifacts": [copy.deepcopy(self.artifact)]}
        return super().call(path)

    def proof(self, api, number, head, base, tree):
        return require_source(api, number, head, base, tree, POLICY, self.receive)

    def receive(self, artifact):
        if artifact != self.artifact["id"]:
            raise AssertionError("wrong artifact")
        return copy.deepcopy(self.receipt)


def handle(api, *, proof=None, **kwargs):
    return admit.handle(api, 21, CONFIG, MAIN, BUDGET, CLOCK,
                        source_proof=proof if proof is not None else api.proof, **kwargs)


class PriorSourceGate(unittest.TestCase):
    def test_exact_receipt_reserves_once(self):
        api = ProtectedProof()
        self.assertIn("admitted by rule", handle(api))
        reservation = admit.ledger.find(api, 21, HEAD, MAIN)
        self.assertEqual((reservation["kind"], reservation["tree"]), ("narrow", TREE))
        self.assertEqual(len(dispatches(api)), 1)

    def test_different_tree_policy_or_attempt_never_debits(self):
        for key, wrong in (("tree","b"*40), ("policy_sha256","a"*64), ("attempt","2")):
            with self.subTest(key=key):
                api = ProtectedProof()
                api.receipt[key] = wrong
                self.assertIn("nothing reserved", handle(api))
                self.assertEqual((api.store, dispatches(api)), ({},[]))

    def test_named_red_does_not_spin_and_never_debits(self):
        api = ProtectedProof()
        api.statuses[HEAD][0]["state"] = "failure"
        delays = []
        self.assertIn("source rules refused", handle(api, source_attempts=5, sleep=delays.append))
        self.assertEqual((api.store, dispatches(api), delays), ({},[],[]))


    def test_artifact_is_only_from_protected_expected_current_run(self):
        for field, different in (("path",".github/workflows/unrelated.yml"),("head_sha","a"*40),
                                 ("conclusion","failure"),("run_attempt",2)):
            with self.subTest(field=field):
                api = ProtectedProof()
                api.run[field] = different
                self.assertIn("nothing reserved", handle(api))
                self.assertEqual((api.store, dispatches(api)), ({},[]))


    def test_nonowner_trusted_narrow_spends_no_quota(self):
        for origin in ("member","same-repo"):
            with self.subTest(origin=origin):
                pr = fork_pr()
                if origin == "member":
                    pr["author_association"] = "MEMBER"
                else:
                    pr["head"]["repo"]["id"] = admit.REPO_ID
                api = ProtectedProof(pr)
                book = admit.ledger
                self.assertIn("admitted by rule", admit.handle(api, 21, CONFIG, MAIN, None, CLOCK,
                                                       source_proof=api.proof))
                ledger = json.loads(api.store["ledger.json"][0])
                self.assertEqual(ledger["days"], {})
                item = book.find(api, 21, HEAD, MAIN)
                self.assertEqual(item["kind"], "trusted-narrow")
                self.assertEqual(book.claim(api, 21, HEAD, MAIN, "900", "1", CLOCK, tree=TREE,
                                            kind="narrow", admitted_by=item["admitted_by"]), "kind-mismatch")
                self.assertEqual(book.claim(api, 21, HEAD, MAIN, "900", "1", CLOCK, tree=TREE,
                                            kind="trusted-narrow", admitted_by=item["admitted_by"]), "claimed")
                self.assertEqual(len(dispatches(api)), 1)


    def test_nine_source_paths_and_protected_workflow_cannot_debit(self):
        pr = fork_pr(labels=("boat-ok",))
        pr["author_association"] = "MEMBER"
        for files in ([f"src/{i}.cpp" for i in range(9)], [FILE,".github/workflows/rules.yml"]):
            with self.subTest(files=files):
                api = ProtectedProof(pr, files)
                handle(api, owner_origin=True)
                self.assertEqual((api.store, dispatches(api)), ({},[]))


NEWER = "e" * 40          # main after another pull request landed; GitHub's preview stays on MAIN


class MovedMain(unittest.TestCase):
    """After main moves, GitHub keeps every open pull request's merge preview on the old main. Admission takes the
    tree from the exact source receipt for the new main, or asks the source rules for one (bounded), never waits on
    a preview GitHub does not recompute."""

    def api(self):
        api = ProtectedProof()
        api.main = NEWER                       # preview_base stays MAIN: a stale preview
        api.receipt.update(base=NEWER, tools_commit=NEWER)
        for row in api.statuses[HEAD]:
            row["description"] = f"Pass (main {NEWER[:12]})"
        return api

    @staticmethod
    def tree(api, number, head, base):
        return admit.source_approval.receipt_for(api, number, head, base, POLICY, api.receive)["tree"]

    def decide(self, api, mode="retry", **kwargs):
        return admit.handle(api, 21, CONFIG, NEWER, BUDGET, CLOCK, sleep=lambda s: None, source_proof=api.proof,
                            refresh=mode != "event", find_tree=self.tree, **kwargs)

    def refreshes(self, api):
        return [item for item in dispatches(api) if item["event_type"] == admit.REFRESH_EVENT]

    def test_a_stale_preview_with_the_exact_receipt_reserves_on_the_new_main(self):
        api = self.api()
        self.assertEqual(admit.merge_preview(api, 21, HEAD, NEWER, sleep=lambda s: None), admit.STALE)
        self.assertIn("admitted by rule", self.decide(api))
        reservation = admit.ledger.find(api, 21, HEAD, NEWER)
        self.assertEqual((reservation["tree"], reservation["kind"]), (TREE, "narrow"))
        self.assertEqual(dispatches(api), [{"event_type": "bfme-remeasure",
                                            "client_payload": {"number": 21, "head": HEAD, "base": NEWER}}])
        self.assertEqual(api.statuses[HEAD][-1]["description"], admit.admitted_text(NEWER))

    def test_no_receipt_on_the_moved_main_requests_the_source_rules_once(self):
        api = self.api()
        for row in api.statuses[HEAD]:
            row["description"] = f"Pass (main {MAIN[:12]})"     # only the old main's source rules exist
        self.assertIn("source rules requested", self.decide(api))
        self.assertEqual(self.refreshes(api), [{"event_type": admit.REFRESH_EVENT,
                                                "client_payload": {"number": 21, "head": HEAD, "base": NEWER}}])
        self.assertEqual(api.statuses[HEAD][-1]["state"], "pending")
        self.assertEqual(api.statuses[HEAD][-1]["description"], admit.refresh_text(NEWER))
        self.assertEqual(api.store, {})


    def test_a_conflict_with_the_moved_main_is_named_and_reserves_nothing(self):
        api = self.api()
        api.statuses[HEAD].append({"context": admit.SOURCE_CONTEXT, "state": "error", "creator": {"id": 41898282},
                                   "description": f"{admit.SOURCE_CONFLICT} (main {NEWER[:12]})", "id": 999,
                                   "target_url": f"https://github.com/{admit.REPO}/actions/runs/{RUN}"})
        self.assertIn("conflicts with main", self.decide(api))
        self.assertEqual(api.statuses[HEAD][-1]["description"], admit.CONFLICT)
        self.assertEqual((dispatches(api), api.store), ([], {}))
        # a conflict recorded for another main says nothing about this one
        api = self.api()
        api.statuses[HEAD].append({"context": admit.SOURCE_CONTEXT, "state": "error", "creator": {"id": 41898282},
                                   "description": f"{admit.SOURCE_CONFLICT} (main {MAIN[:12]})", "id": 999})
        self.assertNotIn("conflicts with main", self.decide(api))


    def test_a_receipt_for_another_main_policy_or_pull_request_is_never_used(self):
        for key, wrong in (("base", MAIN), ("tools_commit", MAIN), ("policy_sha256", "a" * 64), ("number", 22),
                           ("head", "2" * 40), ("tree", "not-a-tree"), ("state", "fail")):
            with self.subTest(key=key):
                api = self.api()
                api.receipt[key] = wrong
                line = self.decide(api)
                self.assertIn("source rules requested", line)
                self.assertEqual(api.store, {})
                self.assertEqual([item["event_type"] for item in dispatches(api)], [admit.REFRESH_EVENT])


    def fresh(self):
        api = self.api()
        api.preview_base = NEWER                                   # GitHub did recompute the preview for the new main
        for row in api.statuses[HEAD]:
            row["description"] = f"Pass (main {MAIN[:12]})"        # but only the old main's source rules exist
        return api


    def api_without_preview(self):
        api = self.api()
        api.prs[21]["merge_commit_sha"] = None
        return api


    def no_receipt(self):
        api = self.api()
        for row in api.statuses[HEAD]:
            row["description"] = f"Pass (main {MAIN[:12]})"
        return api


if __name__ == "__main__":
    unittest.main(verbosity=2)
