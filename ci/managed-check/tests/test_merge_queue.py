"""Unit tests for Native GitHub Merge Queue Boat planning and reporting."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ci/managed-check"))
sys.path.insert(1, str(ROOT / "ci/managed-nt2"))

import common  # noqa: E402
import intake  # noqa: E402
import merge_queue_plan as mq_plan  # noqa: E402
import merge_queue_report as mq_report  # noqa: E402
from gitrepo import Git  # noqa: E402

QUEUE_REF = "refs/heads/gh-readonly-queue/main/pr-42-0123456789abcdef"
GIT_ENV = {
    "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
    "LC_ALL": "C",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_AUTHOR_NAME": "Test",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.invalid",
    "GIT_COMMITTER_EMAIL": "test@example.invalid",
    "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z",
    "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
}


def run_git(cwd, *args):
    return subprocess.run(
        ["git", "-C", str(cwd), "-c", f"core.hooksPath={os.devnull}", *args],
        env=GIT_ENV, capture_output=True, check=True, text=True,
    ).stdout.strip()


def make_repo(root, files):
    work = root / "work"
    work.mkdir()
    run_git(work, "init", "-q", "-b", "main")
    for rel, content in files.items():
        dest = work / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            dest.write_bytes(content)
        else:
            dest.write_text(content, encoding="utf-8", newline="\n")
    run_git(work, "add", ".")
    run_git(work, "commit", "-q", "-m", "base")
    base_sha = run_git(work, "rev-parse", "HEAD")

    remote = root / "remote.git"
    run_git(root, "clone", "-q", "--bare", str(work), str(remote))
    return work, remote, base_sha


def commit_queue(work, remote, edits, *, deletes=(), queue_ref=QUEUE_REF):
    for rel, content in edits.items():
        dest = work / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            dest.write_bytes(content)
        else:
            dest.write_text(content, encoding="utf-8", newline="\n")
        run_git(work, "add", rel)
    for rel in deletes:
        run_git(work, "rm", "-q", rel)
    run_git(work, "commit", "-q", "--allow-empty", "-m", "queue batch")
    head_sha = run_git(work, "rev-parse", "HEAD")
    run_git(remote, "fetch", "-q", str(work), f"{head_sha}:{queue_ref}")
    return head_sha


def attestation_doc(base_sha, head_sha, constituents=(), rollout=None, metadata_errors=()):
    """merge_queue_attest.py's source-free constituent attestation for one group."""
    return {"schema": 1, "base": base_sha, "head": head_sha, **(rollout or ROLLOUT),
            "constituents": sorted(constituents, key=lambda item: item["pr"]),
            "metadata_errors": list(metadata_errors)}


def mq_env(tmp, base_sha, head_sha, *, head_ref=QUEUE_REF, event_name="merge_group", base_ref="refs/heads/main",
           main_sha=None, constituents=(), rollout=None, metadata_errors=()):
    event_path = tmp / "event.json"
    event_path.write_text(json.dumps({
        "action": "checks_requested",
        "merge_group": {
            "base_sha": base_sha,
            "base_ref": base_ref,
            "head_sha": head_sha,
            "head_ref": head_ref,
        },
    }), encoding="utf-8")
    rollout = rollout or ROLLOUT
    # The credentialed attestation step's output (BFME_MQ_ATTESTATION), bound to the planner's base and head.
    attestation = tmp / "attestation.json"
    attestation.write_bytes(common.encoded(attestation_doc(
        main_sha or base_sha, head_sha, constituents, rollout, metadata_errors=metadata_errors)))
    env = {
        "GITHUB_EVENT_NAME": event_name,
        "GITHUB_EVENT_PATH": str(event_path),
        "GITHUB_OUTPUT": str(tmp / "outputs.txt"),
        "GITHUB_STEP_SUMMARY": str(tmp / "summary.md"),
        "GITHUB_RUN_ID": "123456",
        "GITHUB_RUN_ATTEMPT": "1",
        "BFME_OBJECT_DRIFT_MODE": rollout["object_drift_mode"],
        "BFME_OBJECT_DRIFT_GENERATION": str(rollout["object_drift_generation"]),
        "BFME_MQ_ATTESTATION": str(attestation),
    }
    if main_sha is not None:
        env["BFME_MQ_MAIN_SHA"] = main_sha
    return env


RUN = {"id": "123456", "attempt": "1"}
ROLLOUT = {"object_drift_mode": "report", "object_drift_generation": 1}
# What every passable merge-queue manifest binds beside its shards: the group drift policy, its three unit sets and
# the attestation proof the report rechecks live (empty: no attributed constituent).
GROUP_FIELDS = {"drift_policy": "merge-group", "cleanup_class": "merge-group", "identity_strict_tus": [],
                "trusted_attested_tus": [], "class_b_tus": [],
                "attestation_proof": {"constituents": [], "unattributed_commits": 0, "notes": []}}


def select_any_facts(verified=True):
    return {"verified": verified, "providers": [], "candidates": [], "rejected_extras": 0,
            "independent_blockers": {"count": 0 if verified else 1, "sha256": common.digest(b"[]")},
            "has_non_extra_blockers": not verified}


def group_receipt(binding, tus, rules=()):
    """A minimal valid mandatory shard receipt for TUS (no select-any extras, nothing refused unless RULES)."""
    base = {tu: {"object_verified": True, "blockers": [], "select_any_facts": select_any_facts()} for tu in tus}
    head = {tu: dict(base[tu], objects_identical=False, unexplained_drift_units_ordinary=None,
                     unexplained_drift_units_strict=None, partial_conditional_rows=None, partial_regressed=[],
                     emitted_complete_rows=[]) for tu in tus}
    return {"schema": 1, "run": RUN, "binding": binding, **ROLLOUT, "tables": {"base": base, "head": head},
            "independent_rules": sorted(rules)}


def write_artifact(root, kind, shard, name, value):
    folder = Path(root) / f"bfme-mq-{kind}-{RUN['id']}-{RUN['attempt']}-{shard}"
    folder.mkdir(parents=True, exist_ok=True)
    common.write(folder / name, value)


def read_outputs(path):
    if not Path(path).is_file():
        return {}
    return dict(line.split("=", 1) for line in Path(path).read_text(encoding="utf-8").splitlines() if "=" in line)


class FakeGitHub:
    def __init__(self, responses=None):
        self.calls = []
        self.responses = dict(responses or {})
        self.reads = []

    def status(self, binding, state, text, *, context=common.CONTEXT):
        self.calls.append((binding["head"], state, text, context))

    def call(self, path):
        self.reads.append(path)
        if path not in self.responses:
            raise ValueError(f"The GitHub API returned HTTP 404. ({path})")
        return self.responses[path]


class MergeQueuePlanTests(unittest.TestCase):
    def test_chunks_10_affected_tus_into_two_valid_compare_shards(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base_files = {"include/Common.h": "int common_val();\n"}
            for i in range(10):
                base_files[f"src/Unit{i}.cpp"] = f'#include "Common.h"\nint f{i}() {{ return {i}; }}\n'
                base_files[f"expected/Unit{i}.cpp.json"] = "{}\n"
            work, remote, base_sha = make_repo(root, base_files)
            head_sha = commit_queue(work, remote, {"include/Common.h": "int common_val(); // updated\n"})

            # Check out base_sha in a separate shallow clone to mirror Job 1 checkout!
            checkout = root / "checkout"
            run_git(root, "clone", "-q", "--depth=1", f"file://{remote.as_posix()}", str(checkout))
            self.assertEqual(run_git(checkout, "rev-parse", "HEAD"), base_sha)

            out = root / "plans"
            env = mq_env(root, base_sha, head_sha)
            manifest = mq_plan.plan_merge_group(out, env=env, repo_dir=checkout, remote=str(remote))

            self.assertEqual(manifest["status"], "planned")
            self.assertEqual(manifest["shards"], [0, 1])
            self.assertEqual(manifest["total_tus"], 10)
            self.assertEqual(manifest["changed_count"], 1)
            outputs = read_outputs(env["GITHUB_OUTPUT"])
            self.assertEqual(outputs["shards"], "[0,1]")
            self.assertEqual(outputs["has_shards"], "yes")

            # Verify every shard matches compare.py + common.validate_binding + intake.reconstruct verbatim!
            rebuilt_git = Git(root / "verify.git", initialize=True)
            (rebuilt_git.path / "objects/info/alternates").write_text((remote / "objects").resolve().as_posix() + "\n",
                                                                      newline="\n")
            all_tus = []
            for idx, expected_count in ((0, 8), (1, 2)):
                shard_dir = out / f"shard-{idx}"
                plan = common.validate_binding(common.read(shard_dir / "plan.json"))
                decision = common.read(shard_dir / "decision.json")
                plan_hash = common.digest((shard_dir / "plan.json").read_bytes())
                self.assertEqual(decision["plan"], plan_hash)
                self.assertEqual(manifest["shard_plans"][str(idx)], plan_hash)
                self.assertEqual(len(plan["request_paths"]), expected_count)
                self.assertEqual(decision["kind"], "compile")
                for key in ("repo", "base", "head", "tree", "number"):
                    self.assertEqual(decision[key], plan[key])
                tip = intake.reconstruct(rebuilt_git, plan)
                self.assertEqual(rebuilt_git.value("rev-parse", f"{tip}^{{tree}}"), plan["tree"])
                all_tus.extend(plan["request_paths"])
            self.assertEqual(sorted(all_tus), [f"src/Unit{i}.cpp" for i in range(10)])

    def test_balanced_mq_shard_size_env_splits_11_tus_evenly(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base_files = {"include/Common.h": "int common_val();\n"}
            for i in range(11):
                base_files[f"src/Unit{i:02d}.cpp"] = f'#include "Common.h"\nint f{i}() {{ return {i}; }}\n'
                base_files[f"expected/Unit{i:02d}.cpp.json"] = "{}\n"
            work, remote, base_sha = make_repo(root, base_files)
            head_sha = commit_queue(work, remote, {"include/Common.h": "int common_val(); // updated\n"})
            checkout = root / "checkout"
            run_git(root, "clone", "-q", "--depth=1", f"file://{remote.as_posix()}", str(checkout))
            out = root / "plans"
            env = mq_env(root, base_sha, head_sha)
            env["BFME_MQ_SHARD_SIZE"] = "4"
            manifest = mq_plan.plan_merge_group(out, env=env, repo_dir=checkout, remote=str(remote))
            self.assertEqual(manifest["shards"], [0, 1, 2])
            counts = [len(common.read(out / f"shard-{i}/plan.json")["request_paths"]) for i in range(3)]
            self.assertEqual(counts, [4, 4, 3])

    def test_workflow_default_shard_size_is_the_largest_balanced_size(self):
        workflow = (ROOT / ".github/workflows/merge-queue-boat.yml").read_text(encoding="utf-8")
        self.assertIn(f"BFME_MQ_SHARD_SIZE: \"${{{{ vars.BFME_MQ_SHARD_SIZE || '{mq_plan.SHARD_SIZE}' }}}}\"",
                      workflow)
        # The default still takes the weight-balanced path, never the fixed-chunk fallback.
        paths = [f"src/Unit{i:02d}.cpp" for i in range(11)]
        with mock.patch("base_cache.blob_info", side_effect=OSError):
            chunks = mq_plan.shard_chunks(None, "0" * 40, paths, str(mq_plan.SHARD_SIZE))
        sizes = [len(chunk) for chunk in chunks]
        self.assertEqual(sizes, [6, 5])

    def test_noop_when_header_affects_zero_tus(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, remote, base_sha = make_repo(root, {
                "include/Unused.h": "int unused_decl();\n",
                "src/Other.cpp": "int other() { return 0; }\n",
                "expected/Other.cpp.json": "{}\n",
            })
            head_sha = commit_queue(work, remote, {"include/Unused.h": "int unused_decl(); // doc\n"})
            out = root / "plans"
            env = mq_env(root, base_sha, head_sha)
            manifest = mq_plan.plan_merge_group(out, env=env, repo_dir=remote, remote=str(remote))
            self.assertEqual(manifest["status"], "noop")
            self.assertEqual(manifest["shards"], [])
            self.assertEqual(manifest["total_tus"], 0)
            outputs = read_outputs(env["GITHUB_OUTPUT"])
            self.assertEqual(outputs["has_shards"], "no")
            self.assertEqual(outputs["shards"], "[]")

    def test_plans_wide_merge_group_between_193_and_512_tus(self):
        for n_tus, expected_shards in ((200, 25), (512, 64)):
            with self.subTest(n_tus=n_tus), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                base_files = {"include/Big.h": "int big();\n"}
                for i in range(n_tus):
                    base_files[f"src/U{i:03d}.cpp"] = f'#include "Big.h"\nint u{i}() {{ return 0; }}\n'
                    base_files[f"expected/U{i:03d}.cpp.json"] = "{}\n"
                work, remote, base_sha = make_repo(root, base_files)
                head_sha = commit_queue(work, remote, {"include/Big.h": "int big(); // change\n"})
                out = root / "plans"
                env = mq_env(root, base_sha, head_sha)
                env["BFME_MQ_SHARD_SIZE"] = "4"
                manifest = mq_plan.plan_merge_group(out, env=env, repo_dir=remote, remote=str(remote))
                self.assertEqual(manifest["status"], "planned")
                self.assertEqual(manifest["total_tus"], n_tus)
                self.assertEqual(len(manifest["shards"]), expected_shards)
                self.assertLessEqual(len(manifest["shards"]), 64)
                seen = []
                for idx in manifest["shards"]:
                    plan = common.read(out / f"shard-{idx}/plan.json")
                    self.assertLessEqual(len(plan["request_paths"]), mq_plan.SHARD_SIZE)
                    seen.extend(plan["request_paths"])
                self.assertEqual(sorted(seen), [f"src/U{i:03d}.cpp" for i in range(n_tus)])

    def test_missing_ledgers_on_unchanged_includers_refuse_in_path_order(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, remote, base = make_repo(root, {
                "include/X.h": "int x;\n",
                "src/B.cpp": '#include "X.h"\n',
                "src/A.cpp": '#include "X.h"\n',
            })
            head = commit_queue(work, remote, {"include/X.h": "int y;\n"})
            env = mq_env(root, base, head)
            manifest = mq_plan.plan_merge_group(root / "plans", env=env, repo_dir=remote, remote=str(remote))
            self.assertEqual(manifest["status"], "refused")
            self.assertIn("Missing expected ledger expected/A.cpp.json", manifest["reason"])
            self.assertEqual(read_outputs(env["GITHUB_OUTPUT"])["has_shards"], "no")

    def test_refuses_too_many_affected_tus(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base_files = {"include/Big.h": "int big();\n"}
            for i in range(intake.MAX_AFFECTED + 1):
                base_files[f"src/U{i:03d}.cpp"] = f'#include "Big.h"\nint u{i}() {{ return 0; }}\n'
                base_files[f"expected/U{i:03d}.cpp.json"] = "{}\n"
            work, remote, base_sha = make_repo(root, base_files)
            head_sha = commit_queue(work, remote, {"include/Big.h": "int big(); // change\n"})
            out = root / "plans"
            env = mq_env(root, base_sha, head_sha)
            manifest = mq_plan.plan_merge_group(out, env=env, repo_dir=remote, remote=str(remote))
            self.assertEqual(manifest["status"], "refused")
            self.assertIn(f">{intake.MAX_AFFECTED}", manifest["reason"])
            self.assertEqual(read_outputs(env["GITHUB_OUTPUT"])["has_shards"], "no")

    def test_g1_defense_in_depth_refusals(self):
        cases = [
            ("tools_dir", {"src/Code/Tools/exp.cpp": "int e() { return 1; }\n"}, (), "Disallowed path"),
            ("outside_root", {"README.md": "hi\n"}, (), "Disallowed path"),
            ("pragma_optimize", {"src/A.cpp": '#pragma optimize("", off)\nint a() { return 1; }\n'}, (), "Compiler source policy"),
            ("missing_expected", {"src/New.cpp": "int n() { return 1; }\n"}, (), "Missing expected ledger"),
            ("deleted_tu", {}, ("src/A.cpp",), "Affected TU missing on head"),
            ("empty_diff", {}, (), "no changed files"),
        ]
        for name, edits, deletes, fragment in cases:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                work, remote, base_sha = make_repo(root, {
                    "include/Stub.h": "int stub();\n",
                    "src/A.cpp": "int a() { return 0; }\n",
                    "expected/A.cpp.json": "{}\n",
                })
                head_sha = commit_queue(work, remote, edits, deletes=deletes)
                out = root / "plans"
                env = mq_env(root, base_sha, head_sha)
                manifest = mq_plan.plan_merge_group(out, env=env, repo_dir=remote, remote=str(remote))
                self.assertEqual(manifest["status"], "refused")
                self.assertIn(fragment, manifest["reason"])
                self.assertEqual(read_outputs(env["GITHUB_OUTPUT"])["has_shards"], "no")

    def test_refuses_over_60_changed_files(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base_files = {}
            edits = {}
            for i in range(61):
                base_files[f"src/F{i:02d}.cpp"] = f"int f{i}() {{ return 0; }}\n"
                base_files[f"expected/F{i:02d}.cpp.json"] = "{}\n"
                edits[f"src/F{i:02d}.cpp"] = f"int f{i}() {{ return 1; }}\n"
            work, remote, base_sha = make_repo(root, base_files)
            head_sha = commit_queue(work, remote, edits)
            out = root / "plans"
            env = mq_env(root, base_sha, head_sha)
            manifest = mq_plan.plan_merge_group(out, env=env, repo_dir=remote, remote=str(remote))
            self.assertEqual(manifest["status"], "refused")
            self.assertIn("60", manifest["reason"])

    def test_refuses_non_ancestor_head(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, remote, base_sha = make_repo(root, {
                "src/A.cpp": "int a() { return 0; }\n",
                "expected/A.cpp.json": "{}\n",
            })
            tree = run_git(remote, "rev-parse", f"{base_sha}^{{tree}}")
            orphan = subprocess.run(
                ["git", "-C", str(remote), "commit-tree", tree, "-m", "orphan"],
                env=GIT_ENV, capture_output=True, check=True, text=True,
            ).stdout.strip()
            run_git(remote, "update-ref", QUEUE_REF, orphan)
            env = mq_env(root, base_sha, orphan)
            manifest = mq_plan.plan_merge_group(root / "plans", env=env, repo_dir=remote, remote=str(remote))
            self.assertEqual(manifest["status"], "refused")
            self.assertIn("ancestor", manifest["reason"])

    def test_parse_event_rejects_invalid_inputs(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            good_base, good_head = "a" * 40, "b" * 40
            for kwargs in (
                {"event_name": "pull_request_target"},
                {"head_ref": "refs/heads/main"},
                {"head_ref": "refs/heads/gh-readonly-queue/main/a..b"},
                {"base_ref": "refs/heads/other"},
            ):
                env = mq_env(tmp, good_base, good_head, **kwargs)
                with self.assertRaises(ValueError):
                    mq_plan.parse_event(env)
            bad_main = mq_env(tmp, good_base, good_head) | {"BFME_MQ_MAIN_SHA": "not-a-sha"}
            with self.assertRaises(ValueError):
                mq_plan.parse_event(bad_main)

    def test_stacked_merge_group_uses_main_sha_as_base(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, remote, main_sha = make_repo(root, {
                "include/Stub.h": "int stub();\n",
                "src/A.cpp": "int a() { return 0; }\n",
                "expected/A.cpp.json": "{}\n",
                "src/B.cpp": "int b() { return 0; }\n",
                "expected/B.cpp.json": "{}\n",
            })
            # Entry #1 (q1) edits A.cpp on top of main; Entry #2 (head) stacks B.cpp on top of q1.
            q1_sha = commit_queue(work, remote, {"src/A.cpp": "int a() { return 1; }\n"},
                                  queue_ref="refs/heads/gh-readonly-queue/main/pr-41-0123456789abcdef")
            head_sha = commit_queue(work, remote, {"src/B.cpp": "int b() { return 1; }\n"})

            # Mirror Job 1 shallow checkout of live main_sha.
            checkout = root / "checkout"
            run_git(root, "clone", "-q", "--depth=1", f"file://{remote.as_posix()}", str(checkout))
            self.assertEqual(run_git(checkout, "rev-parse", "HEAD"), main_sha)

            out = root / "plans"
            # Event's merge_group.base_sha is q1_sha, while BFME_MQ_MAIN_SHA is main_sha.
            env = mq_env(root, q1_sha, head_sha, main_sha=main_sha)
            manifest = mq_plan.plan_merge_group(out, env=env, repo_dir=checkout, remote=str(remote))

            self.assertEqual(manifest["status"], "planned")
            self.assertEqual(manifest["base"], main_sha)
            self.assertEqual(manifest["head"], head_sha)
            self.assertEqual(manifest["shards"], [0])
            self.assertEqual(manifest["total_tus"], 2)
            self.assertEqual(manifest["changed_count"], 2)

            plan = common.validate_binding(common.read(out / "shard-0/plan.json"))
            self.assertEqual(plan["base"], main_sha)
            self.assertEqual(sorted(plan["request_paths"]), ["src/A.cpp", "src/B.cpp"])

            # Verify merge_queue_report accepts manifest.base == BFME_MQ_MAIN_SHA != group.base_sha.
            verdicts = root / "verdicts"
            write_artifact(verdicts, "verdict", 0, "verdict.json", {
                "version": 1,
                "repo": common.REPO_ID,
                "number": 1,
                "base": main_sha,
                "head": head_sha,
                "tree": manifest["tree"],
                "plan": manifest["shard_plans"]["0"],
                "report": {"kind": "ok", "judged": 2, "messages": []},
                "counts": {"gained": 2, "lost_credit": 0},
                "functions": [],
                "run": RUN, **ROLLOUT, **mq_report.GROUP_POLICY,
            })
            binding = {"repo": common.REPO_ID, "number": 1, "base": main_sha, "head": head_sha,
                       "tree": manifest["tree"], "plan": manifest["shard_plans"]["0"]}
            write_artifact(verdicts, "receipt", 0, "receipt.json", group_receipt(binding, plan["request_paths"]))
            api = FakeGitHub()
            rc = mq_report.report_merge_group(out, verdicts, env=env, api=api)
            self.assertEqual(rc, 0)
            self.assertEqual(api.calls[0][0], head_sha)
            self.assertEqual(api.calls[0][1], "success")
            self.assertIn(main_sha[:12], api.calls[0][2])


class MergeQueueReportTests(unittest.TestCase):
    BASE = "1" * 40
    HEAD = "2" * 40
    TREE = "3" * 40
    PLAN0 = "a" * 64
    PLAN1 = "b" * 64

    def _verdict(self, plan_hash, kind="ok", *, base=None, head=None, tree=None, messages=()):
        return {
            "version": 1,
            "repo": common.REPO_ID,
            "number": 1,
            "base": base or self.BASE,
            "head": head or self.HEAD,
            "tree": tree or self.TREE,
            "plan": plan_hash,
            "report": {"kind": kind, "judged": 4, "messages": list(messages)},
            "counts": {"gained": 2, "lost_credit": 0},
            "functions": [],
            "run": RUN, **ROLLOUT, **mq_report.GROUP_POLICY,
        }

    def _receipt(self, plan_hash, shard, rules=()):
        binding = {"repo": common.REPO_ID, "number": 1, "base": self.BASE, "head": self.HEAD, "tree": self.TREE,
                   "plan": plan_hash}
        return group_receipt(binding, [f"src/S{shard}U{i}.cpp" for i in range(4)], rules)

    def _planned(self, plans):
        import compact_extras
        plans.mkdir(exist_ok=True)
        witnesses = compact_extras.write_witnesses(plans, self.BASE, [])
        common.write(plans / "manifest.json", {
            "status": "planned", "shards": [0, 1], "base": self.BASE, "head": self.HEAD,
            "tree": self.TREE, "total_tus": 8, "changed_count": 2,
            "shard_plans": {"0": self.PLAN0, "1": self.PLAN1}, "select_any_witnesses": witnesses,
            "run": RUN, **ROLLOUT, **GROUP_FIELDS,
        })

    def test_missing_manifest_reports_planner_failure(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            api = FakeGitHub()
            env = mq_env(tmp, self.BASE, self.HEAD)
            rc = mq_report.report_merge_group(tmp / "plans", tmp / "verdicts", env=env, api=api)
            self.assertEqual(rc, 1)
            self.assertEqual(api.calls, [(self.HEAD, "failure",
                                          "Merge queue planner failed before producing a plan", common.CONTEXT)])

    def test_noop_manifest_reports_success(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            plans = tmp / "plans"
            plans.mkdir()
            common.write(plans / "manifest.json", {
                "status": "noop", "shards": [], "base": self.BASE, "head": self.HEAD,
                "tree": self.TREE, "total_tus": 0, "run": RUN, **ROLLOUT, **GROUP_FIELDS,
            })
            api = FakeGitHub()
            env = mq_env(tmp, self.BASE, self.HEAD)
            rc = mq_report.report_merge_group(plans, tmp / "verdicts", env=env, api=api)
            self.assertEqual(rc, 0)
            self.assertEqual(api.calls[0][1], "success")
            self.assertIn(self.BASE[:12], api.calls[0][2])

    def test_refused_manifest_reports_failure(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            plans = tmp / "plans"
            plans.mkdir()
            common.write(plans / "manifest.json", {
                "status": "refused", "reason": "Disallowed path: README.md",
                "shards": [], "base": self.BASE, "head": self.HEAD, "tree": self.TREE, "total_tus": 0,
                "run": RUN, **ROLLOUT,
            })
            api = FakeGitHub()
            env = mq_env(tmp, self.BASE, self.HEAD)
            rc = mq_report.report_merge_group(plans, tmp / "verdicts", env=env, api=api)
            self.assertEqual(rc, 1)
            self.assertEqual(api.calls[0][1], "failure")
            self.assertIn("Disallowed path: README.md", api.calls[0][2])

    def test_planned_all_pass_uses_attempt_qualified_artifacts(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            plans, verdicts = tmp / "plans", tmp / "verdicts"
            self._planned(plans)
            for shard, plan in ((0, self.PLAN0), (1, self.PLAN1)):
                write_artifact(verdicts, "verdict", shard, "verdict.json", self._verdict(plan, "ok"))
                write_artifact(verdicts, "receipt", shard, "receipt.json", self._receipt(plan, shard))

            api = FakeGitHub()
            env = mq_env(tmp, self.BASE, self.HEAD)
            rc = mq_report.report_merge_group(plans, verdicts, env=env, api=api)
            self.assertEqual(rc, 0)
            self.assertEqual(api.calls[0][1], "success")
            self.assertIn("8 TUs across 2 shard(s)", api.calls[0][2])
            summary = Path(env["GITHUB_STEP_SUMMARY"]).read_text(encoding="utf-8")
            self.assertIn("| 0 | Pass |", summary)
            self.assertIn("| 1 | Pass |", summary)
            # Unqualified (attemptless) artifact folders are never read.
            for shard in (0, 1):
                for kind in ("verdict", "receipt"):
                    qualified = verdicts / f"bfme-mq-{kind}-123456-1-{shard}"
                    qualified.rename(verdicts / f"bfme-mq-{kind}-{shard}")
            api = FakeGitHub()
            self.assertEqual(mq_report.report_merge_group(plans, verdicts, env=env, api=api), 1)
            self.assertIn("missing verdict", api.calls[0][2])

    def test_planned_regression_missing_or_mismatch_fails(self):
        for case, shard1_verdict, expected_text in (
            ("regression", self._verdict(self.PLAN1, "regression", messages=["src/Foo.cpp: compile error"]), "src/Foo.cpp: compile error"),
            ("missing", None, "Shard 1: missing verdict"),
            ("tampered_plan", self._verdict("f" * 64, "ok"), "Shard 1: verdict binding mismatch"),
            ("tampered_head", self._verdict(self.PLAN1, "ok", head="9" * 40), "Shard 1: verdict binding mismatch"),
        ):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as td:
                tmp = Path(td)
                plans, verdicts = tmp / "plans", tmp / "verdicts"
                self._planned(plans)
                write_artifact(verdicts, "verdict", 0, "verdict.json", self._verdict(self.PLAN0, "ok"))
                write_artifact(verdicts, "receipt", 0, "receipt.json", self._receipt(self.PLAN0, 0))
                if shard1_verdict is not None:
                    write_artifact(verdicts, "verdict", 1, "verdict.json", shard1_verdict)
                    rules = ("compile",) if case == "regression" else ()
                    write_artifact(verdicts, "receipt", 1, "receipt.json", self._receipt(self.PLAN1, 1, rules))
                api = FakeGitHub()
                env = mq_env(tmp, self.BASE, self.HEAD)
                rc = mq_report.report_merge_group(plans, verdicts, env=env, api=api)
                self.assertEqual(rc, 1)
                self.assertEqual(api.calls[0][1], "failure")
                self.assertLessEqual(len(api.calls[0][2]), 140)
                self.assertIn(expected_text, api.calls[0][2])


class WorkflowSafetyTests(unittest.TestCase):
    def test_merge_queue_boat_workflow_invariants(self):
        wf = (ROOT / ".github/workflows/merge-queue-boat.yml").read_text(encoding="utf-8")
        for required in (
            "merge_group:",
            "vars.BFME_MERGE_QUEUE_ENABLED == 'yes'",
            "actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683",
            "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02",
            "actions/download-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093",
            "actions/cache/restore@0057852bfaa89a56745cba8c7296529d2fc39830",
            "ci/managed-check/compare.py",
            "ci/managed-check/merge_queue_plan.py",
            "ci/managed-check/merge_queue_report.py",
            "boat-small/from=bfme2-compiler-v1",
            "tools/judge/bin/demangle",
        ):
            self.assertIn(required, wf)

    def test_header_trusted_receipt_runner_selection_and_inline_virtual_ratchet(self):
        import common, header_trusted_action as hta
        sys.path.insert(0, str(ROOT / "ci/managed-check/inline_virtual"))
        import inline_virtual_shadow as shadow, inline_virtual_receipt as receipt

        self.assertEqual(common.active_runner({}), common.DEFAULT_RUNNER_LABEL)
        with self.assertRaises(ValueError):
            common.active_runner({"BFME_PR_RUNNER": "unknown-runner"})

        run = {"id": "10", "attempt": "1"}
        decision = {"number": 5, "base": "a" * 40, "head": "b" * 40, "tree": "c" * 40, "plan": "d" * 64}
        rec = hta.receipt_binding(decision, run) | {"base_tree": "e" * 40, "observations": {}}
        self.assertEqual(hta.verified_receipt(rec, decision, run), rec)
        with self.assertRaises(ValueError):
            hta.verified_receipt(rec | {"head": "f" * 40}, decision, run)

        eff = shadow.decode(b"\x33\xc0\xc3")
        self.assertEqual((eff.kind, eff.value, eff.pop), ("eax", 0, 0))
        self.assertEqual(shadow.compare(eff, shadow.decode(b"\xb8\x01\x00\x00\x00\xc3"), "?f@A@@UAEHXZ"), "mismatch")
        base_r = {"pin": "a" * 40, "required_tus": 1, "authenticated_tus": 1,
                  "requested_owners": ["A"], "findings": [], "coverage_holes": [],
                  "comparable": [("??_7A@@6B@", 0x1000, 0, 0x2000)]}
        finding = {"table": "??_7A@@6B@", "owner": "A", "table_rva": 0x1000, "slot": 0,
                   "retail_target": 0x2000, "symbol": "?f@A@@UAEHXZ",
                   "ours": {"kind": "eax", "value": 0, "pop": 0, "write": None},
                   "reference": {"kind": "eax", "value": 1, "pop": 0, "write": None}}
        finding["fingerprint"] = shadow.fingerprint(finding)
        head_r = dict(base_r, pin="b" * 40, findings=[finding])
        ev = receipt.evaluate(head_r, base_r, expected_head="b" * 40, expected_parent="a" * 40, scope_complete=True)
        self.assertEqual(ev["status"], "fail")

    def test_pool_compare_normalizes_crlf_source_markers(self):
        import pool_compare
        seen = []
        class StubJudge:
            def effective_source(self, tu, text): seen.append(text); return text
            def compile_settings(self, src): return (["/O2"], {}, [])
            def compiler_base(self, src): return ["/c"]
            def compilation_contract(self, flags, env, base): return "a" * 64
        tp = pool_compare.TrustedPaths({}, {})
        src_lf = b"// cl: /O2\nint f() { return 0; }\n"
        p_lf = tp.plan(StubJudge(), "src/a.cpp", src_lf, "b" * 64)
        p_crlf = tp.plan(StubJudge(), "src/a.cpp", src_lf.replace(b"\n", b"\r\n"), "b" * 64)
        self.assertEqual(seen[0], seen[1])
        self.assertEqual(p_lf, p_crlf)


if __name__ == "__main__":
    unittest.main()
