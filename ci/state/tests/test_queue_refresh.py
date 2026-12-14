"""Exercise the protected push and workflow_dispatch paths without GitHub or a runner."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ci/managed-state"))
sys.path.insert(0, str(ROOT / "ci/managed-check"))

import state_origin as origin
from common import REPO, REPO_ID

HEAD = "a" * 40
PREVIOUS = "b" * 40
LATEST = "c" * 40
QUEUE = {"login": "github-merge-queue[bot]", "id": 118344674, "type": "Bot"}
ACTIONS = {"login": "github-actions[bot]", "id": 41898282, "type": "Bot"}
PROJECT = {"id": REPO_ID, "full_name": REPO}
MAIN = "refs/heads/main"
WORKFLOW = ".github/workflows/state.yml"
SOURCE = "123456789"
REQUEST = {"ref": "main", "inputs": {"incremental_only": "true", "seed": "false", "queue_run": SOURCE}}


def actor_env(user):
    return dict(GITHUB_ACTOR=user["login"], GITHUB_ACTOR_ID=str(user["id"]),
                GITHUB_TRIGGERING_ACTOR=user["login"])


class GitHub:
    token = "unused"

    def __init__(self):
        self.main = HEAD
        self.actions = []
        self.api = mock.Mock()
        self.api.open.return_value = mock.MagicMock()
        self.api.open.return_value.__enter__.return_value.status = 204
        self.push = dict(id=int(SOURCE), run_attempt=1, path=WORKFLOW, event="push",
                         repository=PROJECT, head_sha=HEAD, head_branch="main", actor=QUEUE,
                         triggering_actor=QUEUE, status="in_progress", conclusion=None)
        self.compare = dict(status="ahead", ahead_by=2, behind_by=0,
                            base_commit={"sha": HEAD}, merge_base_commit={"sha": HEAD})

    def call(self, path):
        self.actions.append(path)
        if path == "git/ref/heads/main":
            return {"object": {"sha": self.main}}
        if path == "actions/runs/" + SOURCE:
            return self.push
        if path == f"compare/{HEAD}...{LATEST}?per_page=1":
            return self.compare
        raise AssertionError(path)


class QueueHandoff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.event = Path(tmp.name) / "event.json"
        self.output = Path(tmp.name) / "output"
        self.api = GitHub()
        self.env = dict(GITHUB_SHA=HEAD, GITHUB_REPOSITORY=REPO, GITHUB_REPOSITORY_ID=str(REPO_ID),
                        GITHUB_REF=MAIN, GITHUB_EVENT_NAME="push", GITHUB_RUN_ID=SOURCE,
                        GITHUB_RUN_ATTEMPT="1", GITHUB_WORKFLOW_REF=f"{REPO}/{WORKFLOW}@{MAIN}",
                        GITHUB_WORKFLOW_SHA=HEAD, GITHUB_OUTPUT=str(self.output),
                        GITHUB_EVENT_PATH=str(self.event), BFME_STATE_SEED="false",
                        BFME_STATE_INCREMENTAL_ONLY="false", BFME_STATE_QUEUE_RUN="", **actor_env(QUEUE))
        self.payload = dict(ref=MAIN, before=PREVIOUS, after=HEAD, repository=PROJECT,
                            sender=QUEUE, created=False, deleted=False, forced=False)
        for name, value in (("GitHub", self.api), ("report_only_push", False), ("select_run", None),
                            ("predecessors", [PREVIOUS]), ("active_seeds", []), ("cancel_run", None)):
            patch = mock.patch.object(origin, name, return_value=value)
            self.addCleanup(patch.stop)
            setattr(self, name, patch.start())

    def invoke(self, phase="admit", **settings):
        self.output.write_text("")
        self.event.write_text(json.dumps(self.payload))
        with mock.patch.dict(os.environ, self.env | settings, clear=True):
            origin.run(phase)
        return self.output.read_text()

    def receive(self):
        self.env.update(GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_RUN_ID="88888888",
                        BFME_STATE_QUEUE_RUN=SOURCE, BFME_STATE_INCREMENTAL_ONLY="true", **actor_env(ACTIONS))

    def test_push_only_requests_bounded_main(self):
        self.payload.update(inputs={"seed": "true"}, head_commit={"message": "other branch"})
        self.assertEqual(self.invoke(), "active=no\n")
        self.api.api.open.assert_called_once()
        request = self.api.api.open.call_args.args[0]
        self.assertEqual(request.full_url, f"https://api.github.com/repos/{REPO}/actions/workflows/state.yml/dispatches")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(json.loads(request.data), REQUEST)
        self.assertEqual(self.api.actions, ["git/ref/heads/main"])
        self.cancel_run.assert_not_called()
        self.select_run.assert_not_called()

    def test_queue_push_never_measures(self):
        with self.assertRaises(origin.Held):
            self.invoke("check")
        self.api.api.open.assert_not_called()

    def test_no_dispatch_if_moved_or_reporting(self):
        self.api.main = LATEST
        self.assertEqual(self.invoke(), "active=no\n")
        self.api.main = HEAD
        self.report_only_push.return_value = True
        self.assertEqual(self.invoke(), "active=no\n")
        self.api.api.open.assert_not_called()

    def test_refuse_an_unaccepted_dispatch(self):
        self.api.api.open.return_value.__enter__.return_value.status = 403
        with self.assertRaises(origin.Held):
            self.invoke()
        self.assertEqual(self.output.read_text(), "")

    def test_reject_wrong_push_payload(self):
        original = deepcopy(self.payload)
        for key, value in (("sender", None), ("sender", QUEUE | {"id": 1}),
                           ("sender", QUEUE | {"login": "someone"}), ("sender", QUEUE | {"type": "User"}),
                           ("ref", "refs/heads/topic"), ("after", PREVIOUS), ("before", HEAD),
                           ("before", "0" * 40), ("before", "invalid"), ("repository", PROJECT | {"id": 42}),
                           ("repository", PROJECT | {"full_name": "some/fork"}), ("created", True),
                           ("deleted", True), ("forced", True), ("forced", 0), ("forced", None)):
            self.payload = original | {key: value}
            with self.subTest(key=key, value=value), self.assertRaises(origin.Held):
                self.invoke()
        self.api.api.open.assert_not_called()

    def test_verify_environment_at_both_ends(self):
        for role in ("push", "receive"):
            if role == "receive":
                self.receive()
            for key, value in (("GITHUB_WORKFLOW_REF", "other/repo/main"), ("GITHUB_RUN_ATTEMPT", "2"),
                               ("GITHUB_TRIGGERING_ACTOR", "a-person"), ("GITHUB_ACTOR", "a-person"),
                               ("GITHUB_ACTOR_ID", "1"), ("GITHUB_REPOSITORY_ID", "1"),
                               ("GITHUB_WORKFLOW_SHA", PREVIOUS), ("GITHUB_REF", "refs/heads/topic"),
                               ("GITHUB_REPOSITORY", "some/fork")):
                with self.subTest(key=key, role=role), self.assertRaises(origin.Held):
                    self.invoke(**{key: value})
        self.api.api.open.assert_not_called()

    def test_receiver_enters_normal_admission_once(self):
        self.receive()
        self.assertEqual(self.invoke(), "active=yes\n")
        self.assertEqual(self.api.actions, ["actions/runs/" + SOURCE, "git/ref/heads/main"])
        self.select_run.assert_called_once_with(self.api, HEAD)
        self.active_seeds.assert_called_once()
        self.api.push.update(status="completed", conclusion="success")
        self.assertEqual(self.invoke("check"), "")
        self.api.api.open.assert_not_called()

    def test_defer_to_any_live_seed_without_cancelling(self):
        self.receive()
        self.active_seeds.return_value = [{"id": 112, "head_sha": PREVIOUS}]
        self.assertEqual(self.invoke(), "active=no\n")
        self.cancel_run.assert_not_called()
        self.api.api.open.assert_not_called()

    def test_skip_if_ready_or_superseded(self):
        self.receive()
        self.select_run.return_value = (145, 1)
        with mock.patch.object(origin, "select_artifact", return_value={"id": 4}):
            self.assertEqual(self.invoke(), "active=no\n")
        self.select_run.return_value = None
        self.api.main = LATEST
        self.assertEqual(self.invoke(), "active=no\n")
        self.api.main = HEAD
        self.api.push["head_sha"] = PREVIOUS
        self.assertEqual(self.invoke(), "active=no\n")
        self.api.api.open.assert_not_called()

    def test_reject_non_queue_run_and_reruns(self):
        self.receive()
        original = deepcopy(self.api.push)
        for key, value in (("id", 123), ("event", "workflow_dispatch"), ("actor", ACTIONS),
                           ("triggering_actor", ACTIONS), ("run_attempt", 2), ("path", "other.yml"),
                           ("repository", {"id": 1}), ("head_branch", "dev"), ("status", "queued"),
                           ("conclusion", "failure")):
            self.api.push = original | {key: value}
            with self.subTest(key=key), self.assertRaises(origin.Held):
                self.invoke()
        self.select_run.assert_not_called()
        self.api.api.open.assert_not_called()

    def test_bad_route_cannot_reach_planning(self):
        self.receive()
        for key, value in (("BFME_STATE_QUEUE_RUN", ""), ("BFME_STATE_QUEUE_RUN", "12/34"),
                           ("BFME_STATE_QUEUE_RUN", "0"), ("BFME_STATE_QUEUE_RUN", "1\n"),
                           ("BFME_STATE_SEED", "true"), ("BFME_STATE_INCREMENTAL_ONLY", "false"),
                           ("GITHUB_EVENT_NAME", "repository_dispatch")):
            with self.subTest(key=key), self.assertRaises(origin.Held):
                self.invoke(**{key: value})
        self.assertEqual(self.api.actions, [])
        self.api.api.open.assert_not_called()

    def test_admitted_request_can_finish_only_on_the_same_main_line(self):
        self.receive()
        self.api.main = LATEST
        self.assertEqual(self.invoke("check"), "")
        original = deepcopy(self.api.compare)
        for key, value in (("status", "diverged"), ("ahead_by", 129), ("ahead_by", True),
                           ("ahead_by", 0), ("behind_by", 1), ("merge_base_commit", {"sha": "bad"}),
                           ("base_commit", None)):
            self.api.compare = original | {key: value}
            with self.subTest(key=key), self.assertRaises(origin.Held):
                self.invoke("check")
        self.api.api.open.assert_not_called()

    def test_existing_non_queue_paths_are_unbound_to_the_queue(self):
        human = actor_env({"login": "maintainer", "id": 123})
        self.payload["sender"] = {"login": "maintainer", "id": 123}
        self.assertEqual(self.invoke(**human), "active=yes\n")
        self.assertEqual(self.invoke(GITHUB_EVENT_NAME="workflow_dispatch",
                                     BFME_STATE_INCREMENTAL_ONLY="true", **human), "active=yes\n")
        self.api.main = LATEST
        with self.assertRaises(origin.Held):
            self.invoke("check", GITHUB_EVENT_NAME="workflow_dispatch",
                        BFME_STATE_INCREMENTAL_ONLY="true", **human)
        self.api.api.open.assert_not_called()

    def test_workflow_guards_for_seed(self):
        workflow = (ROOT / WORKFLOW).read_text()
        self.assertIn("BFME_STATE_QUEUE_RUN: '${{ inputs.queue_run }}'", workflow)
        guard = workflow.split("Start one seed run", 1)[1].split("env:", 1)[0]
        self.assertIn("env.BFME_STATE_INCREMENTAL_ONLY != 'true' && env.BFME_STATE_QUEUE_RUN == ''", guard)

    def test_no_recursive_queue_request(self):
        self.receive()
        with self.assertRaises(origin.Held):
            self.invoke("after-seed")
        self.api.api.open.assert_not_called()

    def test_queue_push_sparse_checkout_can_import_state_origin(self):
        import shutil
        import subprocess

        workflow = (ROOT / WORKFLOW).read_text(encoding="utf-8")
        marker = "Check out state tools for merge queue push handoff"
        section = workflow.split(marker, 1)[1].split("sparse-checkout: |", 1)[1]
        paths = []
        for line in section.splitlines():
            if not line.strip():
                continue
            if not line.startswith("            "):
                break
            paths.append(line.strip())
        self.assertIn("tools/gates", paths)
        self.assertIn("tools/judge", paths)
        with tempfile.TemporaryDirectory() as tmp:
            sparse_root = Path(tmp)
            for rel in paths:
                shutil.copytree(ROOT / rel, sparse_root / rel,
                                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            probe = subprocess.run(
                [sys.executable, "-B", "-c",
                 "import sys; sys.path.insert(0, 'ci/managed-state'); import state_origin"],
                cwd=sparse_root, capture_output=True, text=True, check=False,
            )
            self.assertEqual(probe.returncode, 0, probe.stderr)


if __name__ == "__main__":
    unittest.main()
