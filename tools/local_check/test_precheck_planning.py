"""Check local planning against real Git trees and the serial source checks."""
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import precheck  # noqa: E402


class PlanningTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.repo = Path(scratch.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "core.autocrlf", "false")
        for name in ("a", "b", "c"):
            self.write("expected/" + name + ".cpp.json", b"{}")
        self.write("include/inner.h", b"int field;\n")
        self.write("include/outer.h", b'#include "inner.h"\n')
        self.write("src/a.cpp", b'#include "outer.h"\n')
        self.write("src/b.cpp", b"int b;\n")
        self.write("src/c.cpp", b"int c;\n")
        self.base = self.commit()
        self.intake, _, self.gitrepo, _, _ = precheck.ci_modules()

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", str(self.repo), "-c", "user.name=local", "-c", "user.email=test@example.org",
             *args], text=True).strip()

    def write(self, name, value):
        p = self.repo / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(value)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def test_uses_hosted_scope_and_batches_required_inputs(self):
        self.write("include/inner.h", b"int other;\n")
        self.write("src/b.cpp", b'#include "inner.h"\n')
        head = self.commit()
        with mock.patch.object(self.intake, "affected_revisions", wraps=self.intake.affected_revisions) as scope, \
                mock.patch.object(self.intake, "missing_inputs", wraps=self.intake.missing_inputs) as inputs:
            plan = precheck.plan_changes(self.repo, self.base, head)
        self.assertEqual(plan.affected, ["src/a.cpp", "src/b.cpp"])
        self.assertEqual(plan.refusals, [])
        self.assertEqual(scope.call_count, 1)
        self.assertEqual(inputs.call_count, 1)
        self.assertIs(scope.call_args.kwargs["present"], inputs.call_args.kwargs["present"])

    def test_archive_fallback_and_reader_removed_in_head(self):
        self.write(".gitattributes", b"src/c.cpp export-ignore\n")
        self.write("include/outer.h", b"int other;\n")
        self.write("include/inner.h", b"int new_field;\n")
        head = self.commit()
        with mock.patch.object(self.intake, "projection", wraps=self.intake.projection) as archive:
            plan = precheck.plan_changes(self.repo, self.base, head)
        self.assertEqual(archive.call_count, 2)
        self.assertEqual(plan.affected, ["src/a.cpp"])
        self.assertEqual(plan.refusals, [])

    def test_new_file_deletion_and_invalid_source_preserve_refusal_order(self):
        (self.repo / "src/a.cpp").unlink()
        self.write("src/b.cpp", b"int b;\x01\n")
        self.write("src/d.cpp", b"int d;\n")
        plan = precheck.plan_changes(self.repo, self.base, self.commit())
        self.assertEqual(plan.refusals, [("deletion", "src/a.cpp"), ("source-control-character", "src/b.cpp:1"),
                                         ("new_tu", "src/d.cpp"), ("new_tu", "src/a.cpp")])

    def test_missing_record_for_an_unchanged_reader_is_refused(self):
        (self.repo / "expected/a.cpp.json").unlink()
        base = self.commit()
        self.write("include/inner.h", b"int other;\n")
        self.assertEqual(precheck.plan_changes(self.repo, base, self.commit()).refusals, [("new_tu", "src/a.cpp")])

    def test_budget_and_unusual_changes_keep_serial_path(self):
        edit = [("M", "src/a.cpp")]
        with mock.patch.object(sys, "platform", "linux"), \
                mock.patch.object(os, "sched_getaffinity", return_value={0, 1}, create=True), \
                mock.patch.dict(os.environ, JUDGE_WORKERS="2", BFME_PRECHECK_SERIAL="0"):
            self.assertTrue(precheck.overlap_scans(edit))
            for changed in ([], edit * 61, [("M", "docs/doc.md")], [("A", "src/b.cpp")], [("D", "include/x.h")]):
                self.assertFalse(precheck.overlap_scans(changed))
            for budget in ("1", "0", "unknown"):
                os.environ["JUDGE_WORKERS"] = budget
                self.assertFalse(precheck.overlap_scans(edit))
            os.environ.update(JUDGE_WORKERS="2", BFME_PRECHECK_SERIAL="1")
            self.assertFalse(precheck.overlap_scans(edit))

    def inspect(self, head, gate, header, scope):
        with mock.patch.object(precheck, "run_gate", side_effect=gate), \
                mock.patch.object(precheck, "run_header_preview", side_effect=header), \
                mock.patch.object(precheck, "overlap_scans", return_value=True), \
                mock.patch.object(precheck, "_scope", side_effect=scope), \
                mock.patch("sys.stdout", new_callable=io.StringIO):
            return precheck.inspect_changes(self.repo, self.base, head, False, precheck.run_gate,
                                            precheck.run_header_preview, precheck.plan_changes)

    def test_overlap_matches_serial_and_header_runs_once(self):
        self.write("include/inner.h", b"int other;\n")
        head = self.commit()
        expected = precheck.plan_changes(self.repo, self.base, head)
        started, passed = threading.Event(), threading.Event()
        actual = precheck._scope

        def scope(*args):
            started.set()
            self.assertTrue(passed.wait(10))
            return actual(*args)

        def gate(*args):
            self.assertTrue(started.wait(10))
            passed.set()
            return "pass", ""

        header = mock.Mock(return_value=("pass", ""))
        self.assertEqual(self.inspect(head, gate, header, scope), expected)
        header.assert_called_once_with(self.repo, self.base, head)

    def test_failures_keep_precedence_and_never_start_the_compiler(self):
        self.write("include/inner.h", b"int other;\n")
        head = self.commit()
        header = mock.Mock(return_value=("fail", "bad header"))
        for result in ("fail", "pass"):
            with mock.patch.object(self.intake, "blob", side_effect=AssertionError("premature read")):
                self.assertIsNone(self.inspect(head, lambda *_: (result, ""), header, ValueError("plan failed")))
        header.assert_called_once()
        with self.assertRaisesRegex(ValueError, "plan failed"):
            self.inspect(head, lambda *_: ("pass", ""), lambda *_: ("pass", ""), ValueError("plan failed"))
