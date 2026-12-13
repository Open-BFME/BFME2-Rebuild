"""Scheduling and cache locality must preserve each admitted compiler pair."""
from contextlib import nullcontext
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ci/managed-check"))

import base_cache
import common
import managed_matrix
import merge_queue_plan as queue
import wide
import wide_recovery
from wide_plan import identity


def paths_for(n):
    return [f"src/Unit{i:03d}.cpp" for i in range(n)]


def wide_inputs(n):
    paths = paths_for(n)
    plan = {"version": 1, "base": "1" * 40, "head": "2" * 40, "tree": "3" * 40,
            **common.PIN, "policy": "4" * 64, "request_paths": paths}
    commands = {side: [{"tu": path, "flags": [], "env": {}, "contract": "a" * 64,
                        "source": identity([side, path])} for path in paths]
                for side in ("base", "head")}
    weights = dict.fromkeys(paths, 1)
    weights[paths[0]] = 100000
    return plan, commands, weights


class WideUtilizationTests(unittest.TestCase):
    def test_skew_no_longer_requires_an_extra_recovery_round(self):
        plan, commands, weights = wide_inputs(16)
        previous = managed_matrix.make(plan, commands, weights=weights, limit=2, max_tus_per_shard=32)
        current = wide.wide_matrix(plan, commands, weights, 2)
        self.assertEqual(len(wide_recovery.groups(previous)), 3)
        self.assertEqual(set(wide_recovery.groups(current)), {(0, 0), (1, 0)})
        self.assertEqual(current["instructions"], previous["instructions"])
        self.assertEqual(current["scope_sha256"], previous["scope_sha256"])
        with self.assertRaises(ValueError):
            managed_matrix.assignment(current, 0, expected=identity(previous))

    def test_do_not_split_two_full_groups_to_shorten_one_runner(self):
        plan, commands, weights = wide_inputs(34)
        for path in plan["request_paths"][:2]:
            weights[path] = 11
        # Byte balancing gives 8/8/18 pairs. A 16-pair cap gives 9/9/16,
        # which requires six checkpoints instead of five.
        capped = managed_matrix.make(plan, commands, limit=3, weights=weights, max_tus_per_shard=16)
        self.assertEqual(len(wide_recovery.groups(capped)), 6)
        doc = wide.wide_matrix(plan, commands, weights, 3)
        self.assertEqual(len(wide_recovery.groups(doc)), 5)

    def test_runner_limits_complete_pairs_and_checkpoint_bounds(self):
        for units, maximum, target in ((9, 16, 32), (40, 16, 32), (73, 16, 10),
                                       (129, 16, 8), (511, 32, 10), (512, 16, 32)):
            with self.subTest(units=units, maximum=maximum, target=target):
                plan, commands, weights = wide_inputs(units)
                runners = wide.choose_runner_count(units, max_runners=maximum, target_per_shard=target)
                doc = wide.wide_matrix(plan, commands, weights, runners)
                groups = wide_recovery.groups(doc)
                self.assertEqual({i for i, _ in groups}, set(range(runners)))
                self.assertEqual(1 + max(part for _, part in groups), (units + runners * 8 - 1) // (runners * 8))
                self.assertLessEqual(max(part for _, part in groups), 3)
                seen = []
                for rows in groups.values():
                    parents = [row["tu"] for row in rows if row["side"] == "parent"]
                    self.assertEqual(parents, [row["tu"] for row in rows if row["side"] == "candidate"])
                    self.assertTrue(1 <= len(parents) <= 8)
                    seen.extend(parents)
                self.assertEqual(sorted(seen), plan["request_paths"])
        with self.assertRaises(ValueError):
            wide.wide_matrix(*wide_inputs(33), runners=1)

    def test_archive_hints_follow_base_commands_only(self):
        plan, commands, weights = wide_inputs(16)

        def hints():
            return wide.base_cache_keys(wide.wide_matrix(plan, commands, weights, 2))

        original = hints()
        self.assertEqual(len(set(original)), 2)
        for key in original:
            self.assertRegex(key, common.HEX64)
        commands["head"][0]["source"] = "e" * 64
        plan.update(head="5" * 40, base="6" * 40, tree="7" * 40)
        self.assertEqual(hints(), original)
        for field in ("source", "contract"):
            with mock.patch.dict(commands["base"][0], {field: "f" * 64}):
                self.assertNotEqual(hints()[0], original[0])
                self.assertEqual(hints()[1], original[1])
        with mock.patch.dict(plan, {"profile_sha256": "b" * 64}):
            self.assertTrue(set(hints()).isdisjoint(original))

    def test_planner_exports_indexed_hints_outside_the_sealed_document(self):
        plan, commands, weights = wide_inputs(40)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "outputs"
            env = {"GITHUB_OUTPUT": str(output), "MANAGED_WIDE_SHARDS": "16",
                   "MANAGED_WIDE_TUS_PER_SHARD": "32"}
            with mock.patch.dict(os.environ, env), \
                 mock.patch.object(wide, "admission", return_value=(plan, "unused")), \
                 mock.patch.object(wide, "comparison_inputs", return_value=nullcontext(
                     (None, None, plan["head"], None, None))), \
                 mock.patch.object(wide, "native_commands", side_effect=[commands["base"], commands["head"]]), \
                 mock.patch.object(wide, "tu_weights", return_value=weights):
                wide.plan_matrix(root, root / "matrix")
            fields = dict(line.split("=", 1) for line in output.read_text().splitlines())
            doc = wide.load_matrix(root / "matrix", fields["matrix_sha"], plan)
            self.assertNotIn("base_cache_keys", doc)
            self.assertEqual(json.loads(fields["shards"]), [0, 1])
            self.assertEqual(json.loads(fields["base_cache_keys"]), wide.base_cache_keys(doc))
            self.assertEqual(json.loads(fields["groups"]),
                             [{"shard": i, "part": part} for i, part in wide_recovery.groups(doc)])
            parts = json.loads(fields["primary_parts"])
            self.assertEqual([(i, p) for i, assigned in enumerate(parts) for p in assigned],
                             list(wide_recovery.groups(doc)))
            self.assertEqual(list(map(len, parts)), [2, 3])

    def test_hosted_schedule_and_archive_restore_order(self):
        workflow = (ROOT / ".github/workflows/managed-pr.yml").read_text(encoding="utf-8")
        job = workflow.split("\n  wide-compare:\n", 1)[1].split("\n  wide-freeze:\n", 1)[0]
        self.assertIn("max-parallel: 32", job)
        self.assertIn("needs.wide-plan.outputs.base_cache_keys", job)
        self.assertIn("PLANNED_GROUPS:", job)
        self.assertNotIn('"$GROUPS"', job)
        for part in range(4):
            step = job.split(f"- name: Compile paired primary group {part}\n", 1)[1].split("- name:", 1)[0]
            self.assertIn(f"if: contains(fromJSON(needs.wide-plan.outputs.primary_parts)[matrix.index], {part})", step)
            self.assertIn(f"PART: '{part}'", step)
            self.assertIn("wide_recovery.py", step)
        slot = "bfme-base-obj-v1-s${{ matrix.index }}-"
        scope = slot + "${{ env.BASE_CACHE_SET }}-"
        base = scope + "${{ github.sha }}"
        keys = job.split("restore-keys: |", 1)[1].split("- name:", 1)[0]
        restore = [line.strip() for line in keys.splitlines() if line.strip()]
        self.assertEqual(restore, [base + "-", scope, slot + "${{ github.sha }}-", slot, "bfme-base-obj-v1-"])
        self.assertIn("key: " + base + "-${{ github.run_id }}-${{ github.run_attempt }}", job)
        self.assertIn("steps.wide_cache_check.outputs.save == 'yes'", job)
        self.assertIn('if [ -f "$RUNNER_TEMP/bfme-base-cache/.updated" ]', job)
        self.assertEqual(workflow.count("uses: actions/cache/save@"), 3)


class MergeQueueUtilizationTests(unittest.TestCase):
    def test_clustered_heavy_units_spread_with_one_base_query(self):
        paths = paths_for(11)
        weights = dict(zip(paths, [100] * 3 + [1] * 8))
        git = mock.Mock()
        git.run.return_value.returncode = 0
        git.run.return_value.stdout = b"".join(
            f"{'a' * 40} blob {weights[p]}\n".encode() for p in paths)
        base = "b" * 40
        chunks = queue.shard_chunks(git, base, paths, "4")
        git.run.assert_called_once_with("cat-file", "--batch-check", check=False,
                                        data="".join(f"{base}:{p}\n" for p in paths).encode())
        self.assertEqual([len(chunk) for chunk in chunks], [4, 4, 3])
        self.assertEqual(sorted(p for chunk in chunks for p in chunk), paths)
        self.assertTrue(all(chunk == sorted(chunk) for chunk in chunks))
        self.assertEqual(max(sum(weights[p] for p in chunk) for chunk in chunks), 103)
        self.assertEqual(queue.shard_chunks(git, base, paths, "4"), chunks)

    def test_preserves_concurrency_and_compile_caps_across_waves(self):
        for n, target, expected in ((17, "1", 16), (64, "4", 16), (65, "4", 16),
                                    (128, "4", 16), (129, "4", 17), (200, "4", 25), (512, "4", 64)):
            with self.subTest(n=n, target=target):
                paths = paths_for(n)
                info = {path: ("a" * 40, n - i) for i, path in enumerate(paths)}
                with mock.patch.object(base_cache, "blob_info", return_value=info):
                    chunks = queue.shard_chunks(None, "b" * 40, paths, target)
                self.assertEqual(len(chunks), expected)
                self.assertEqual(sorted(p for chunk in chunks for p in chunk), paths)
                self.assertTrue(all(1 <= len(chunk) <= 8 for chunk in chunks))
                self.assertLessEqual(max(map(len, chunks)) - min(map(len, chunks)), 1)

    def test_equal_or_incomplete_hints_keep_existing_assignments(self):
        paths = paths_for(10)
        for info in ({p: ("a" * 40, 1) for p in paths}, {paths[0]: ("a" * 40, 100)}):
            with mock.patch.object(base_cache, "blob_info", return_value=info):
                self.assertEqual(queue.shard_chunks(None, None, paths, "4"),
                                 [paths[:4], paths[4:7], paths[7:]])
        with mock.patch.object(base_cache, "blob_info", side_effect=OSError):
            self.assertEqual(queue.shard_chunks(None, None, paths, "4"),
                             [paths[:4], paths[4:7], paths[7:]])
        with mock.patch.object(base_cache, "blob_info") as lookup:
            for invalid in (None, "", "0", "9", "unconfigured"):
                self.assertEqual(queue.shard_chunks(None, None, paths, invalid), [paths[:8], paths[8:]])
            self.assertEqual(queue.shard_chunks(None, None, paths[:3], "4"), [paths[:3]])
            self.assertEqual(queue.shard_chunks(None, None, paths, "1"), [[p] for p in paths])
            lookup.assert_not_called()


if __name__ == "__main__":
    unittest.main()
