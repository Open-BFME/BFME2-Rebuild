"""Offline focus diagnostics with synthetic Git and judge inputs (no compiler, Wine, Docker or network).

Run: python -m unittest discover -s tools/local_check -p "test_focus*.py" -v
"""
import ast
from contextlib import ExitStack, nullcontext, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import ANY, MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import focus
import focus_session

SHA, BASE, TU, HEADER = "a" * 40, "b" * 40, "src/example.cpp", "include/example.h"
SOURCE = b"// FUNCTION: BFME2 0x10\n"
BATCH_SOURCE = b"".join(b"// FUNCTION: BFME2 0x%X\nint f%X() { return 0; }\n" % (rva, rva)
                        for rva in (0x10, 0x20, 0x40, 0x50))
RETAIL = b"retail fixture"


def run_json(args):
    output = io.StringIO()
    with redirect_stdout(output):
        code = focus.main([*args, "--json"])
    return code, json.loads(output.getvalue())


class FocusTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(rva="0x10", role="owned", status="MATCH", proof="unproven", credited=True,
                        comparison_size=6, symbol="f", relocation_check={
                            "status": "UNVERIFIED_RELOCATION", "why": "callee unknown"})
        self.unit = dict(tu=TU, rows=[self.row], expected=[], verification_blockers=["callee unknown"],
                         owned_order_inversions=[{"previous": {"rva": "0x10"}, "current": {"rva": "0x20"}}],
                         accepted_extras=[], rejected_extras=[{"symbol": "g", "classification": "extra_rejected",
                                                               "why": "unpaired"}])
        self.doc = dict(summary={"sha": SHA, "tus": 1}, results=[self.unit])
        self.judge = Mock(return_value=self.doc)

    def run_focus(self, address="0x00000010", difference=None, *, selection=("--tu", TU), details=None, base=BASE,
                  retail=None):
        def git(repo, command, *args, **kwargs):
            if command == "rev-parse":
                return SHA if args[-1] == "HEAD^{commit}" else base
            self.assertEqual(command, "cat-file")
            return {f"{SHA}:{TU}": "// FUNCTION: BFME2 0x10",
                    f"{SHA}:expected/example.cpp.json": '{"rows": []}'}[args[-1]]

        details = details or {"compiled_size": 6, "first_difference": difference, "relocations": []}
        with patch.object(focus.precheck, "git", side_effect=git), \
                patch.object(focus, "judge_runner", return_value=self.judge) as runner, \
                patch.object(focus, "worktree_retail", side_effect=retail, return_value=RETAIL), \
                patch.object(focus, "body_details", return_value=details):
            result = run_json(["--rev", "HEAD", *selection, "--rva", address])
        self.runner = runner
        return result

    def test_one_pinned_unit_and_unproven_match(self):
        code, result = self.run_focus()
        self.assertEqual(code, 0)
        self.judge.assert_called_once_with(SHA, [TU], objects=ANY)
        self.assertFalse(self.judge.call_args.kwargs["objects"].exists())
        self.runner.assert_called_once_with(focus.precheck.REPO_ROOT, dirty=False)
        self.assertEqual((result["status"], result["proof"]), ("MATCH", "unproven"))
        self.assertEqual(result["relocation_check"]["why"], "callee unknown")
        self.assertEqual(result["proof_reason"], "callee unknown")
        self.assertEqual((result["exit_code"], result["outcome"], result["issues"]), (0, "diagnostic", []))
        self.assertFalse(result["dirty"])
        self.assertEqual(result["owned_order_inversions"], self.unit["owned_order_inversions"])
        self.assertEqual(result["rejected_extras"][0]["symbol"], "g")
        self.assertIn(f"precheck.py --base {BASE} --head {SHA}", result["next_command"])
        self.assertNotIn("evidence.py", result["next_command"])
        self.assertNotIn("advice", result)

    def test_judges_without_order_inversions_report_none_rather_than_zero(self):
        del self.unit["owned_order_inversions"]
        code, result = self.run_focus()
        self.assertEqual(code, 0)
        self.assertIsNone(result["owned_order_inversions"])
        output = io.StringIO()
        with redirect_stdout(output):
            focus.print_report(result)
        self.assertNotIn("Owned order inversions", output.getvalue())

    def test_owner_and_retail_digest_are_required_before_judging(self):
        code, result = self.run_focus(selection=())
        self.assertEqual((code, result["outcome"]), (2, "error"))
        self.assertIn("translation unit", result["error"])
        for tu in ("src/../escape.cpp", "include/example.h", "src/a.h", "src/con.cpp"):
            with self.subTest(tu=tu):
                self.assertEqual(self.run_focus(selection=("--tu", tu))[0], 2)
        code, result = self.run_focus(retail=ValueError("baseline/game.dat SHA-256 mismatch"))
        self.assertEqual((code, result["error"]), (2, "baseline/game.dat SHA-256 mismatch"))
        self.judge.assert_not_called()

    def test_worktree_retail_is_checked_against_the_recorded_digest(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            (repo / "baseline").mkdir()
            (repo / "baseline/game.dat").write_bytes(RETAIL)
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                focus.worktree_retail(repo)
            with patch.object(focus, "RETAIL_SHA256", hashlib.sha256(RETAIL).hexdigest()):
                self.assertEqual(focus.worktree_retail(repo), RETAIL)

    def test_partial_is_a_result_and_missing_optional_details_are_issues(self):
        self.row.update(status="PARTIAL", pct=72.3, credited=False, relocation_check={})
        diff = {"kind": "byte", "offset": 4}
        code, result = self.run_focus(difference=diff)
        self.assertEqual((code, result["status"], result["outcome"]), (0, "PARTIAL", "diagnostic"))
        self.assertIsNone(result["proof"])
        self.assertIn("PARTIAL", result["proof_reason"])
        code, result = self.run_focus(base="", details={"compiled_size": 6, "first_difference": diff,
                                                        "relocations": [], "decoder_issue": "no decoder"})
        self.assertEqual((code, result["status"], result["outcome"]), (0, "PARTIAL", "partial_diagnostic"))
        self.assertEqual([item["stage"] for item in result["issues"]], ["verification", "decoder"])
        self.assertEqual(result["first_difference"], diff)
        self.assertIsNone(result["instruction_difference"])
        self.assertIsNone(result["next_command"])

    def test_committed_proof_requires_both_signals_and_an_actual_pair_for_next_command(self):
        self.row["proof"] = "proven"
        self.assertEqual(self.run_focus()[1]["proof"], "unproven")
        self.row["relocation_check"] = {"status": "MATCH", "proofs": [{"kind": "code"}]}
        code, result = self.run_focus(base=SHA)
        self.assertEqual((code, result["proof"], result["credited"]), (0, "proven", True))
        self.assertEqual(result["issues"][0]["stage"], "verification")
        self.assertIsNone(result["next_command"])

    def test_missing_has_no_object_to_inspect(self):
        self.unit["rows"] = [dict(rva="0x10", role="owned", status="MISSING", credited=False,
                                  comparison_size=6, old="ledger_f")]
        code, result = self.run_focus()
        self.assertEqual((code, result["status"], result["expected_symbol"]), (0, "MISSING", "ledger_f"))
        self.assertIsNone(result["first_difference"])
        self.assertNotIn("compiled_size", result)

    def test_wrong_reference_keeps_the_reason_without_inventing_a_byte_difference(self):
        self.row.update(status="WRONG_REFERENCE", credited=False,
                        relocation_check={"status": "WRONG_RELOCATION", "why": "wrong named target"})
        code, result = self.run_focus()
        self.assertEqual((code, result["proof_reason"]), (0, "wrong named target"))
        self.assertIsNone(result["proof"])
        self.assertIsNone(result["instruction_difference"])
        self.assertIsNone(result["first_difference"])

    def test_mask_relocations_ignore_only_padding_and_locate_length_change(self):
        rules = focus.backends.load_judge_rules({}, names=("masked", "mask_like"))

        def diff(body):
            return focus.compare_body(body, [(1, 20, "callee")], b"abcdef", rules)["first_difference"]

        self.assertIsNone(diff(b"a1234f\xcc"))
        self.assertEqual(diff(b"a1234g"), {"kind": "byte", "offset": 5})
        self.assertEqual(diff(b"a1234"), {"kind": "length", "offset": 5})
        self.assertEqual(diff(b"a1234fg"), {"kind": "length", "offset": 6})

    def test_reject_unknown_target_before_judging(self):
        code, result = self.run_focus("0x20")
        self.assertEqual(code, 2)
        self.assertIn("neither annotated nor expected", result["error"])
        self.judge.assert_not_called()

    def test_reject_contradictory_export_without_retrying(self):
        code, result = self.run_focus(difference={"kind": "byte", "offset": 2})
        self.assertEqual(code, 2)
        self.assertIn("disagrees", result["error"])
        self.judge.assert_called_once()

    def test_reject_wrong_commit_or_ambiguous_result(self):
        for summary, results in [({"sha": BASE, "tus": 1}, [self.unit]),
                                 (self.doc["summary"], [self.unit, self.unit]),
                                 (self.doc["summary"], [dict(self.unit, rows=[self.row, self.row])])]:
            with self.assertRaises(ValueError):
                focus.select_row(dict(summary=summary, results=results), SHA, TU, 16)

    def test_compile_failure_has_no_byte_claim(self):
        self.unit["error"] = "compile failed"
        self.unit["rows"] = [dict(rva="0x10", role="owned", status="COMPILE_ERROR", credited=False,
                                  comparison_size=6)]
        code, result = self.run_focus()
        self.assertEqual((code, result["error"]), (1, "compile failed"))
        self.assertEqual((result["exit_code"], result["outcome"]), (1, "compile_error"))
        self.assertIsNone(result["first_difference"])
        self.assertNotIn("compiled_size", result)

    def test_unit_error_is_not_a_compiler_exit_without_a_compile_error_row(self):
        self.unit["error"] = "inconsistent result"
        code, result = self.run_focus()
        self.assertEqual((code, result["exit_code"], result["outcome"]), (2, 2, "error"))
        self.assertIn("inconsistent result", result["error"])

    def test_multiple_targets_only_in_a_resident_session(self):
        rows = [self.row, dict(self.row, rva="0x20")]
        with self.assertRaisesRegex(ValueError, "resident"):
            focus.diagnostic(None, SHA, TU, self.unit, rows, Mock(), dirty=False)
        with self.assertRaisesRegex(ValueError, "owned"):
            focus.diagnostic(None, SHA, TU, self.unit, [self.row, dict(self.row, role="comdat")], Mock(),
                             dirty=False, resident=True)

    def test_strict_request_documents(self):
        for raw in (b"\xff", b"[]", b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                focus.document(raw)
        self.assertEqual(focus.document(b'{"rva":"0x10"}'), {"rva": "0x10"})


class InstructionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = focus.backends.load_judge_rules({}, names=("masked", "mask_like"))

    def compare(self, retail, body, relocations=(), **row):
        details = focus.compare_body(body, relocations, retail, self.rules)
        focus.explain_difference(details, {"rva": "0x10", **row}, retail, body)
        return details

    def test_decode_from_entry_to_first_unmasked_operand_only(self):
        def decode(code, va):
            self.assertEqual(va, 0x400010)
            yield va, 5, "call", "a different address"
            yield va + 5, 3, "add", f"eax, {code[7]}"
            self.fail("decoded beyond the first difference")

        with patch.object(focus, "decoders", return_value=[("test", decode)]):
            details = self.compare(b"\xe8abcd\x83\xc0\x01\xc3", b"\xe8\0\0\0\0\x83\xc0\x02\xc3\xcc",
                                   [(1, 20, "callee")])
        self.assertEqual(details["first_difference"], {"kind": "byte", "offset": 7})
        self.assertEqual(details["instruction_difference"], {
            "kind": "operand", "decoder": "test",
            "retail": {"offset": 5, "text": "add eax, 1"},
            "compiled": {"offset": 5, "text": "add eax, 2"}})

    def test_no_decoding_of_equal_bytes_or_inline_table(self):
        with patch.object(focus, "decoders", side_effect=AssertionError("not code")):
            self.assertIsNone(self.compare(b"\xc3", b"\xc3\xcc")["first_difference"])
            diff = self.compare(b"\xc3abcd", b"\xc3efgh", code_size=1)
            self.assertEqual(diff["difference_region"], "inline data or padding")
            self.assertNotIn("instruction_difference", diff)

    def test_missing_decoder_and_gap_do_not_invent_an_instruction(self):
        for decoders in ([], [("gap", lambda data, va: [(va + 1, 1, "ret", "")])]):
            with patch.object(focus, "decoders", return_value=decoders):
                details = self.compare(b"\x90\xc3", b"\x90\xcc")
                self.assertIn("decoder_issue", details)
                self.assertEqual(details["first_difference"]["offset"], 1)
                self.assertNotIn("instruction_difference", details)

    def test_length_and_unlinked_operand(self):
        def decode(code, va):
            yield va, 1, "nop", ""
            yield va + 1, 5, "call", "placeholder"

        with patch.object(focus, "decoders", return_value=[("test", decode)]):
            details = self.compare(b"\x90", b"\x90\xe8\0\0\0\0", [(2, 20, "callee")])
        self.assertEqual(details["first_difference"]["kind"], "length")
        change = details["instruction_difference"]
        self.assertEqual(change["retail"]["text"], "<end>")
        self.assertEqual(change["compiled"]["text"], "call <relocation: callee>")


class StreamTests(unittest.TestCase):
    def test_idle_limit_is_opt_in_and_only_for_resident_clients(self):
        with patch.object(focus, "launch_session", return_value=0) as launch:
            self.assertEqual(focus.main(["--serve", "--rev", SHA, "--idle-seconds", "120"]), 0)
            self.assertEqual(launch.call_args.kwargs, {"idle": 120})
            self.assertEqual(run_json(["--rva", "0x10", "--idle-seconds", "120"])[0], 2)
            launch.assert_called_once()
        for v in ("0", "-10", str(2**31)):
            with self.subTest(v=v), self.assertRaises(focus.argparse.ArgumentTypeError):
                focus.idle_seconds(v)

    @unittest.skipUnless(os.name == "posix", "dedicated POSIX worker")
    def test_idle_deadline_excludes_checks_and_buffered_lines(self):
        original = focus_session.signal.getsignal(focus_session.signal.SIGALRM)
        answers = io.StringIO()

        def answer(*args, **kwargs):
            self.assertEqual(focus_session.signal.getsignal(focus_session.signal.SIGALRM), original)
            self.assertEqual(focus_session.signal.alarm(0), 0)
            return {"exit_code": 0}

        source = io.BufferedReader(io.BytesIO(b'{}\n' + b'x' * (2 * focus_session.MAX_LINE) + b'\n{}\n'))
        focus_session.stream(SHA, answer, source, answers, idle=5)
        self.assertEqual([json.loads(s)["exit_code"] for s in answers.getvalue().splitlines()], [0, 2, 0])
        self.assertEqual(focus_session.signal.alarm(0), 0)
        self.assertEqual(focus_session.signal.getsignal(focus_session.signal.SIGALRM), original)

    @unittest.skipUnless(os.name == "posix", "dedicated POSIX worker")
    def test_stalled_partial_request_unwinds_without_reply(self):
        original = focus_session.signal.getsignal(focus_session.signal.SIGALRM)
        reader, writer = os.pipe()
        output = io.StringIO()
        with os.fdopen(reader, "rb") as source, os.fdopen(writer, "wb") as client:
            client.write(b"{")
            client.flush()
            with self.assertRaises(focus_session.IdleExpired):
                focus_session.stream(SHA, Mock(), source, output, idle=1)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(focus_session.signal.getsignal(focus_session.signal.SIGALRM), original)
        self.assertEqual(focus_session.signal.alarm(0), 0)

    def test_full_pin_and_per_request_dirty_only(self):
        with patch.object(focus.subprocess, "run") as run, patch.object(focus.os, "execve") as execute:
            for args in ([], ["--rev", "HEAD"], ["--rev", SHA[:12]], ["--rev", SHA, "--dirty"],
                         ["--rev", SHA, "--tu", TU]):
                with self.subTest(args=args):
                    self.assertEqual(run_json(["--serve", *args])[0], 2)
            run.assert_not_called()
            execute.assert_not_called()

    @unittest.skipUnless(os.name == "posix", "host judge requires POSIX")
    def test_worker_is_isolated_and_inherits_path_unchanged(self):
        with patch.dict(os.environ, WINEPREFIX="/user", WINEPATH="custom", CL="/DTEST", PILOT_REMOTE="1",
                        BFME_JUDGE_FARM="remote"), \
                patch.object(focus.os, "execve", return_value=0) as run:
            self.assertEqual(focus.main(["--serve", "--rev", SHA]), 0)
            command, argv, env = run.call_args.args
            self.assertEqual(command, sys.executable)
            self.assertEqual(argv[-1], SHA)
            self.assertTrue(argv[2].endswith("focus_session.py"))
            self.assertFalse({"WINEPREFIX", "WINEPATH", "CL", "PILOT_REMOTE", "BFME_JUDGE_FARM"} & env.keys())
            self.assertEqual(env["PATH"], os.environ["PATH"])
            self.assertEqual(env["GIT_OPTIONAL_LOCKS"], "0")
            self.assertEqual(os.environ["WINEPREFIX"], "/user")

    def test_one_flushed_answer_per_line_after_invalid_or_oversize_requests(self):
        lines = [b"\xff", b"[]", b"{}", b'{"rva":"0x10","dirty":1}', b'{"dirty":true,"dirty":false}',
                 b'{"revision":"HEAD"}', b'{"flags":["/O2"]}', b'{"obj_dir":null}', b'{"tu":["src/x.cpp"]}',
                 b'{"rva":"0x10","compare_baseline":1}', b'{"rva":"0x10","replay":true}',
                 b'{"rva":"0x10","rvas":["0x10","0x20"]}', b'{"rvas":"0x10"}',
                 b"x" * (3 * focus_session.MAX_LINE), b'{"rva":"0x10","dirty":true}']
        answer = Mock(side_effect=[ValueError("missing target"), SystemExit("SDK unavailable"),
                                   {"outcome": "diagnostic", "exit_code": 0}])
        source = io.BytesIO(b"\n".join(lines + [b'{"rva":"0x10"}']))
        buf = io.StringIO()
        output = Mock(wraps=buf)
        focus_session.stream(SHA, answer, source, output)
        reports = list(map(json.loads, buf.getvalue().splitlines()))
        self.assertEqual([r["exit_code"] for r in reports], [2] * len(lines) + [0])
        self.assertEqual(output.flush.call_count, len(lines) + 1)
        self.assertEqual(answer.call_count, 3)
        self.assertTrue(reports[-2]["dirty"])
        self.assertEqual(reports[-2]["error"], "SDK unavailable")
        self.assertIn("compare_baseline must be a boolean", reports[9]["error"])
        self.assertIn("unknown focus request field", reports[10]["error"])
        self.assertTrue(all(r["hosted_verified"] is False and r["rev"] == SHA for r in reports[:-1]))
        self.assertIs(reports[-1]["hosted_verified"], False)


@unittest.skipUnless(os.name == "posix", "Wine worker requires POSIX")
class WineStartupTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.state = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.drive = self.state / "wine/dosdevices/z:"
        stack.enter_context(patch.dict(os.environ, WINEPREFIX="existing", PATH="/custom:/bin"))
        self.server = stack.enter_context(patch.object(focus_session.subprocess, "run"))
        self.launch = stack.enter_context(patch.object(focus_session.subprocess, "Popen"))
        self.boot = self.launch.return_value
        self.boot.args, self.boot.returncode = ("wineboot", "-i"), 0
        self.boot.poll.return_value = None

        def finish(timeout=None):
            self.boot.poll.return_value = self.boot.returncode
            return self.boot.returncode

        def map_drive(delay):
            self.drive.parent.mkdir()
            self.drive.symlink_to("/")

        self.boot.wait.side_effect = finish
        stack.enter_context(patch.object(focus_session.time, "sleep", side_effect=map_drive))

    def test_wine_boot_and_shutdown_are_scoped_to_new_prefix_even_on_error(self):
        with self.assertRaisesRegex(ValueError, "stop"), focus_session.private_wine(self.state) as ready:
            self.assertEqual(self.drive.resolve(strict=True), Path("/"))
            self.boot.wait.assert_not_called()
            ready()
            self.boot.wait.assert_called_once()
            raise ValueError("stop")
        self.boot.kill.assert_not_called()
        self.assertEqual(self.launch.call_args.args[0], ("wineboot", "-i"))
        self.assertEqual([call.args[0] for call in self.server.call_args_list],
                         [("wineserver", "-p60"), ("wineserver", "-k"), ("wineserver", "-w")])
        for call in [self.launch.call_args, *self.server.call_args_list]:
            self.assertEqual(call.kwargs["env"]["WINEPREFIX"], str(self.state / "wine"))
            self.assertEqual(call.kwargs["env"]["PATH"], os.environ["PATH"])
            for stream in ("stdin", "stdout", "stderr"):
                self.assertEqual(call.kwargs[stream], focus.subprocess.DEVNULL)
        self.assertEqual(os.environ["WINEPREFIX"], "existing")
        with self.assertRaises(FileExistsError), focus_session.private_wine(self.state):
            self.fail("reused an existing prefix")
        self.launch.assert_called_once()

    def test_missing_mapping_blocks_import_even_if_boot_succeeded(self):
        self.boot.poll.return_value = 0
        with self.assertRaisesRegex(focus.precheck.SetupError, "Z:"), focus_session.private_wine(self.state):
            self.fail("missing Wine drive")

    def test_mapping_is_rechecked_after_installation(self):
        with self.assertRaisesRegex(focus.precheck.SetupError, "Z:"), focus_session.private_wine(self.state) as ready:
            self.drive.unlink()
            self.drive.symlink_to(self.state)
            ready()

    def test_replaced_prefix_never_receives_server_commands(self):
        with self.assertRaisesRegex(focus.precheck.SetupError, "Z:"), focus_session.private_wine(self.state) as ready:
            prefix = self.state / "wine"
            prefix.rename(self.state / "old")
            prefix.symlink_to(self.state / "old")
            ready()
        self.server.assert_called_once()

    def test_late_boot_failure_is_an_error(self):
        self.boot.returncode = 7
        with self.assertRaises(focus.subprocess.CalledProcessError), focus_session.private_wine(self.state) as ready:
            ready()
        self.assertEqual(self.server.call_args.args[0], ("wineserver", "-w"))

    def test_timeout_waiting_for_mapping_reaps_boot(self):
        with patch.object(focus_session.time, "monotonic", side_effect=[0, 121]), \
                self.assertRaises(focus.subprocess.TimeoutExpired), focus_session.private_wine(self.state):
            self.fail("no mapping")
        self.boot.kill.assert_called_once()
        self.boot.wait.assert_called_once()

    def test_sigterm_during_projection_reaps_boot_before_stopping_server(self):
        def server(command, **kwargs):
            if command[1] == "-k":
                self.boot.kill.assert_called_once()
                self.boot.wait.assert_called_once()

        self.server.side_effect = server
        with patch.object(focus_session.signal, "signal"), self.assertRaises(KeyboardInterrupt), \
                focus_session.private_wine(self.state):
            focus_session.terminate(focus_session.signal.SIGTERM, None)
        self.assertEqual(self.server.call_args.args[0], ("wineserver", "-w"))


@unittest.skipUnless(sys.platform.startswith("linux"), "automatic RAM stage requires Linux")
class StageTests(unittest.TestCase):
    def setUp(self):
        self.stack = stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.ram = self.root / "ram"
        self.ram.mkdir()
        stack.enter_context(patch.dict(os.environ, TMPDIR=""))
        stack.enter_context(patch.object(focus_session, "SHM", self.ram))
        self.space = Mock(f_bavail=8, f_frsize=1 << 30, f_favail=300_000)
        self.stat = stack.enter_context(patch.object(os, "statvfs", return_value=self.space))

    def stage(self, stack):
        return focus_session.private_stage(stack, self.root / "repo", self.root / "git", self.root / "locks")

    def test_private_slots_last_until_cleanup_and_excess_sessions_use_disk(self):
        with ExitStack() as first:
            a, b, c = self.stage(first), self.stage(self.stack), self.stage(self.stack)
            self.assertEqual((a.parent, b.parent, c.parent), (self.ram, self.ram, Path("/tmp").resolve()))
            self.assertNotEqual(a, b)
            self.assertEqual(a.stat().st_mode & 0o077, 0)
        self.assertFalse(a.exists())
        self.assertEqual(self.stage(self.stack).parent, self.ram)

    def test_explicit_tmpdir_skips_auto_selection_and_stays_outside_git(self):
        os.environ["TMPDIR"] = str(self.root)
        self.assertEqual(self.stage(self.stack).parent, self.root)
        os.environ["TMPDIR"] = str(self.root / "repo")
        with self.assertRaisesRegex(ValueError, "outside Git"):
            self.stage(self.stack)
        self.stat.assert_not_called()

    def test_low_space_and_unavailable_ram_use_disk(self):
        self.space.f_bavail = 1
        self.assertEqual(self.stage(self.stack).parent, Path("/tmp").resolve())
        self.space.f_bavail, self.space.f_favail = 8, 5
        self.assertEqual(self.stage(self.stack).parent, Path("/tmp").resolve())
        self.stat.side_effect = OSError("unavailable")
        self.assertEqual(self.stage(self.stack).parent, Path("/tmp").resolve())


class GitFixture(unittest.TestCase):
    extra_files = {}
    source_blob = SOURCE

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve()
        self.source = self.repo / TU
        self.header = self.repo / HEADER
        for path in (self.source, self.header):
            path.parent.mkdir()
        self.source.write_bytes(self.source_blob)
        self.header.write_bytes(b"original\n")
        for name, blob in self.extra_files.items():
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / name).write_bytes(blob)
        git = focus.Git(self.repo)
        self.git = git.run
        self.git("init", "-q")
        self.git("config", "core.autocrlf", "false")
        self.git("add", "--", TU, HEADER, *self.extra_files)
        self.git("-c", "user.name=Focus", "-c", "user.email=focus@example.invalid", "commit", "-qm", "source")
        self.sha = self.git("rev-parse", "HEAD").decode().strip()
        self.args = ["--dirty", "--tu", TU, "--rva", "0x10"]
        self.stack = stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.dict(os.environ, git.env, clear=True))
        stack.enter_context(patch.object(focus.precheck, "REPO_ROOT", self.repo))
        self.runner = stack.enter_context(patch.object(focus, "judge_runner"))


class DirtyTests(GitFixture):
    def test_missing_retail_blob_is_not_replaced_by_a_loose_file(self):
        with tempfile.TemporaryDirectory() as folder:
            (self.repo / "baseline").mkdir()
            (self.repo / "baseline/game.dat").write_bytes(RETAIL)
            with patch.object(focus, "RETAIL_SHA256", hashlib.sha256(RETAIL).hexdigest()), \
                    self.assertRaises(focus.ObjectError):
                focus_session._stage_retail(self.repo, self.sha, Path(folder))
            self.assertFalse((Path(folder) / "game.dat").exists())

    def test_only_worktree_tu_overlays_head_without_mutating_checkout_or_claiming_proof(self):
        self.source.write_bytes(SOURCE + b"// staged\n")
        self.header.write_bytes(b"staged header\n")
        self.git("add", "--", TU, "include/example.h")
        self.header.write_bytes(b"edited header\n")
        self.source.write_bytes(SOURCE + b"// worktree\r\n")
        untracked = self.source.with_name("untracked.cpp")
        untracked.write_bytes(b"ignore me\n")

        def state():
            return (self.git("show-ref", "--head"), (self.repo / ".git/HEAD").read_bytes(),
                    (self.repo / ".git/index").read_bytes(), self.source.read_bytes(),
                    self.header.read_bytes(), untracked.read_bytes())

        def judge(tree, tus, *, objects):
            self.assertEqual(self.git("cat-file", "-t", tree), b"tree\n")
            self.assertEqual(self.git("diff-tree", "-r", "--name-only", "--no-commit-id", self.sha, tree),
                             TU.encode() + b"\n")
            self.assertEqual(self.git("cat-file", "blob", f"{tree}:{TU}"), self.source.read_bytes())
            self.assertEqual(self.git("cat-file", "blob", f"{tree}:include/example.h"), b"original\n")
            row = dict(rva="0x10", role="owned", status="MATCH", proof="proven", credited=True,
                       comparison_size=6, symbol="f",
                       relocation_check={"status": "MATCH", "proofs": [{"kind": "code"}]})
            unit = dict(tu=TU, cache_hit=False, rows=[row], expected=[], verification_blockers=[],
                        accepted_extras=[], rejected_extras=[])
            return dict(summary={"sha": tree, "tus": 1}, results=[unit])

        before = state()
        self.runner.return_value.side_effect = judge
        details = {"compiled_size": 6, "first_difference": None, "relocations": []}
        with patch.object(focus, "body_details", return_value=details), \
                patch.object(focus, "worktree_retail", return_value=RETAIL), \
                patch.object(focus, "verification") as verify:
            code, result = run_json(self.args)
        self.assertEqual(code, 0, result)
        self.assertEqual(state(), before)
        self.assertEqual((result["dirty"], result["rev"], result["status"]), (True, self.sha, "MATCH"))
        self.runner.assert_called_once_with(self.repo, dirty=True)
        self.runner.return_value.assert_called_once_with(result["snapshot_tree"], [TU], objects=ANY)
        self.assertFalse(result["credited"])
        self.assertIsNone(result["proof"])
        self.assertEqual(result["relocation_check"], {})
        self.assertIsNone(result["next_command"])
        verify.assert_not_called()
        output = io.StringIO()
        with redirect_stdout(output):
            focus.print_report(result)
        self.assertIn("Dirty single-TU diagnostic", output.getvalue())
        self.assertNotIn("precheck.py", output.getvalue())
        code, rejected = run_json(["--rev", result["snapshot_tree"], "--tu", TU, "--rva", "0x10"])
        self.assertEqual((code, rejected["outcome"]), (2, "error"))
        self.runner.return_value.assert_called_once()

    def test_reject_non_head_and_changed_annotations_or_binary_before_judging(self):
        with self.assertRaisesRegex(ValueError, "HEAD"):
            focus.dirty_tree(self.repo, BASE, TU, [], {})
        for data in (b"// FUNCTION: BFME2 0x20\n", SOURCE + b"\0", SOURCE + b"\xff"):
            with self.subTest(data=data):
                self.source.write_bytes(data)
                self.assertEqual(run_json(self.args)[0], 2)
        for path in ("src/../../escape.cpp", "include/example.h", "src/Code/Tools/exporter.cpp",
                     "src/new.cpp"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                focus.dirty_tree(self.repo, self.sha, path, [], {})
        self.runner.assert_not_called()

    def test_reject_symlink_to_even_another_valid_source(self):
        other = self.repo / "other.cpp"
        other.write_bytes(SOURCE)
        self.source.unlink()
        try:
            self.source.symlink_to(other)
        except (OSError, NotImplementedError):
            self.skipTest("creating symlinks unavailable")
        code, result = run_json(self.args)
        self.assertEqual(code, 2)
        self.assertIn("without links", result["error"])
        self.runner.assert_not_called()


class RunnerTests(unittest.TestCase):
    @staticmethod
    def image_present(run):
        def fake(argv, *args, **kwargs):
            return Mock(returncode=0) if argv[0] == "docker" else run(argv, *args, **kwargs)
        return fake

    def test_only_a_synthetic_snapshot_bypasses_the_result_cache_on_every_backend(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp).resolve() / "repo"
            repo.mkdir()
            focus.Git(repo).run("init", "-q")
            config = {"roots": {"vc71": str(repo.parent / "vc71"), "runner": str(repo.parent / "runner")}}
            with patch.dict(os.environ, BFME_JUDGE_STATE=str(repo.parent / "state")), \
                    patch.object(focus.precheck, "load_toolchain", return_value=config), \
                    patch.object(focus.precheck, "_has_local_demangler", return_value=True), \
                    patch.object(focus.subprocess, "run", side_effect=self.image_present(focus.subprocess.run)):
                for backend in ("host", "wsl", "docker"):
                    for dirty in (False, True):
                        with self.subTest(backend=backend, dirty=dirty), \
                                patch.object(focus.backends, "default_backend", return_value=backend):
                            runner = focus.judge_runner(repo, dirty=dirty)
                            runner.run = Mock(return_value=Mock(returncode=0))  # No wineboot for the host prefix.
                            self.assertIsInstance(runner, focus.precheck.JudgeRunner)
                            argv, _ = runner.command(SHA, [TU], repo.parent / "objects")
                            self.assertEqual(argv[-1] == "--no-cache", dirty)
                            self.assertEqual(argv.count("--no-cache"), int(dirty))
                            self.assertIn(TU, argv)
                            self.assertIn("--json", argv)


class SessionFixture(GitFixture):
    def setUp(self):
        super().setUp()
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.job = self.root / "private/job"
        self.job.mkdir(parents=True)
        self.out = self.root / "export"
        self.out.mkdir()
        self.blobs = {TU: self.source_blob, HEADER: b"original\n", **self.extra_files,
                      "src/other.cpp": b"// FUNCTION: BFME2 0x20\n",
                      "expected/example.cpp.json": b'{"rows":[{"rva":"0x30"}]}'}
        self.expected_header = self.blobs[HEADER]
        self.seen = []
        self.statuses = {}
        judge = self.judge = MagicMock()
        judge.BARE, judge.PILOT = self.repo / ".git", self.job.parent / "state"
        judge.PILOT.mkdir()
        judge.ANNOT = re.compile(r"// FUNCTION: BFME2 0x(\w+)")
        judge.masked = lambda body, relocs, size: body
        judge.mask_like = lambda retail, compiled, relocs, size: retail
        judge.read_body.return_value = (b"abc", [])
        judge.build.read_target_bytes.return_value = b"abc"
        judge.IMPORTED_CHECKER = judge.checker_hash.return_value = "checker"
        del judge.verify_demangler  # The pinned upstream judge has none.
        view = judge.GitInputs.return_value
        view.tree = {path: ("100644", "blob") for path in self.blobs}
        view.sha, view.read.side_effect = self.sha, self.blobs.__getitem__
        judge.export.side_effect = self.project
        judge.effective_source.side_effect = lambda tu, source: source
        judge.compile_settings.side_effect = lambda text: (re.findall(r"^// cl:.*", text, re.M), {}, [])
        judge.compiler_base.side_effect = lambda text: ["-c"]
        judge.compilation_contract.side_effect = lambda flags, env, base: ("d" if flags else "e") * 64
        judge.compiler_receipt_problems.return_value = []
        judge.object_rows.return_value = [dict(rva=hex(rva), role="owned") for rva in (0x10, 0x20, 0x40, 0x50)]
        judge.judge_tu.side_effect = self.evaluate
        self.verify = self.stack.enter_context(patch.object(focus.precheck.verify_toolchain, "verify"))
        self.verify.return_value.ok = True
        self.config = {"roots": {"vc71": str(self.root / "compiler")}}

    def project(self, sha, job):
        for path, blob in self.blobs.items():
            (job / path).parent.mkdir(parents=True, exist_ok=True)
            (job / path).write_bytes(blob)
        return sha

    def evaluate(self, job, tu, ledger):
        self.assertIs(ledger, self.judge.ledger.return_value)
        self.assertFalse(any((job / "obj").iterdir()))
        self.assertEqual((job / HEADER).read_bytes(), self.expected_header)
        data = (job / tu).read_bytes()
        self.seen.append(data)
        obj = job / "obj" / (tu.replace("/", "_") + ".obj")
        obj.write_bytes(b"synthetic " + data)
        (self.judge.PILOT / "replay_evidence.csv").write_text("diagnostic only")
        rows = [dict(rva="0x" + value, role="owned", comparison_size=3)
                for value in self.judge.ANNOT.findall(data.decode("utf-8", "replace"))]
        unit = dict(tu=tu, rows=rows, expected=[], verification_blockers=[], accepted_extras=[], rejected_extras=[])
        if data.endswith(b"exception"):
            raise RuntimeError("judge failed")
        if data.endswith(b"error"):
            for row in rows:
                row["status"] = "COMPILE_ERROR"
            unit["error"] = "compile failed"
            obj.unlink()
            return unit
        receipt = dict(source_sha256=hashlib.sha256(data).hexdigest(), compiler_contract="e" * 64,
                       object_sha256=hashlib.sha256(obj.read_bytes()).hexdigest(), headers={},
                       include_capture="msvc-showIncludes-v1")
        self.receipt = json.dumps(receipt, indent=2).encode()
        obj.with_suffix(".obj.compile.json").write_bytes(self.receipt)
        obj.with_suffix(".obj.includes.json").write_bytes(b"[ ]\n")
        for row in rows:
            status = self.statuses.get(int(row["rva"], 16), "MATCH")
            row.update(status=status, credited=status == "MATCH")
            if status != "MISSING":
                row.update(symbol="f" + row["rva"], relocation_check={"status": "MATCH", "proofs": ["hidden"]})
            if status == "MATCH":
                row["proof"] = "proven"
        if tu == TU:
            unit["expected"] = [dict(rows[0], role="comdat", rva="0x30")]
        return unit

    def session(self):
        return focus_session.Session(self.repo, self.sha, self.judge, self.job, self.root / "locks", self.config)

    def query(self, *requests, worker=None):
        source = io.BytesIO("\n".join(map(json.dumps, requests)).encode())
        output = io.StringIO()
        focus_session.stream(self.sha, (worker or self.worker).answer, source, output)
        return list(map(json.loads, output.getvalue().splitlines()))


class SessionTests(SessionFixture):
    extra_files = {"baseline/game.dat": RETAIL}

    def test_retail_staging_uses_only_pinned_bytes_and_never_replaces_a_file(self):
        private = self.job.parent
        target = private / "game.dat"
        (self.repo / "baseline/game.dat").write_bytes(b"edited")
        with patch.object(focus, "RETAIL_SHA256", hashlib.sha256(b"edited").hexdigest()):
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                focus_session._stage_retail(self.repo, self.sha, private)
        self.assertFalse(target.exists())
        (self.repo / "baseline/game.dat").unlink()
        with patch.object(focus, "RETAIL_SHA256", hashlib.sha256(RETAIL).hexdigest()):
            self.assertEqual(focus_session._stage_retail(self.repo, self.sha, private), target)
            self.assertEqual(target.read_bytes(), RETAIL)
            target.write_bytes(b"occupied")
            with self.assertRaises(FileExistsError):
                focus_session._stage_retail(self.repo, self.sha, private)
        self.assertEqual(target.read_bytes(), b"occupied")

    def test_worker_startup_and_eof_use_one_private_projection_and_shared_permits(self):
        permits, output = MagicMock(), io.StringIO()
        request = json.dumps(dict(revision=self.sha, tu=TU, rva="0x10")).encode() + b"\n"
        state = self.root / "shared"

        def check_ready():
            self.judge.export.assert_called_once()
            self.judge.ledger.assert_called_once()
            self.judge.judge_tu.assert_not_called()
            permits.local_run.return_value.__exit__.assert_not_called()

        self.stack.enter_context(patch.object(focus, "RETAIL_SHA256", hashlib.sha256(RETAIL).hexdigest()))
        ready = Mock(side_effect=check_ready)

        def configure(private):
            self.judge.PILOT = private
            self.judge.RETAIL = private.parent / "game.dat"
            self.assertEqual(self.judge.RETAIL.read_bytes(), RETAIL)
            self.assertEqual(os.environ["BFME_JUDGE_RETAIL"], str(self.judge.RETAIL))
            self.assertEqual(os.environ["BFME_JUDGE_STATE"], str(private))
            self.judge.WINE_PREFIX = private / "wine"
            return nullcontext(ready)

        with patch.dict(os.environ, BFME_JUDGE_STATE=str(state), TMPDIR=str(self.root), USERPROFILE=str(self.root)), \
                patch.object(sys, "path", sys.path.copy()), \
                patch.dict(sys.modules, judge=self.judge, host_permits=permits), \
                patch.object(focus.precheck, "load_toolchain", return_value=self.config) as setup, \
                patch.object(focus_session.shutil, "which", return_value="available"), \
                patch.object(focus_session, "private_wine", side_effect=configure) as wine:
            focus_session.run(self.repo, self.sha, io.BytesIO(request * 2), output)
        self.assertEqual([json.loads(line)["exit_code"] for line in output.getvalue().splitlines()], [0, 0])
        setup.assert_called_once_with(None, auto_setup=False)
        permits.local_run.assert_called_once_with(root=state / "locks")
        permits.local_run.return_value.__exit__.assert_called_once()
        self.assertEqual(self.judge.Permit.return_value.__exit__.call_count, 3)
        self.judge.export.assert_called_once()
        wine.assert_called_once()
        ready.assert_called_once_with()
        self.assertFalse(wine.call_args.args[0].parent.exists())
        self.assertFalse(state.exists())

    def test_judge_bound_elsewhere_is_refused_before_export(self):
        permits = MagicMock()
        self.stack.enter_context(patch.object(focus, "RETAIL_SHA256", hashlib.sha256(RETAIL).hexdigest()))
        self.judge.RETAIL = self.repo / "baseline/game.dat"
        with patch.dict(os.environ, BFME_JUDGE_STATE=str(self.root / "shared"), TMPDIR=str(self.root),
                        HOME=str(self.root), USERPROFILE=str(self.root)), \
                patch.object(sys, "path", sys.path.copy()), \
                patch.dict(sys.modules, judge=self.judge, host_permits=permits), \
                patch.object(focus.precheck, "load_toolchain", return_value=self.config), \
                patch.object(focus_session.shutil, "which", return_value="available"), \
                patch.object(focus_session, "private_wine", return_value=nullcontext(Mock())), \
                self.assertRaisesRegex(focus.precheck.SetupError, "did not bind"):
            focus_session.run(self.repo, self.sha, io.BytesIO(), io.StringIO())
        self.judge.export.assert_not_called()

    def test_repeated_same_size_edits_and_clean_reads_share_only_setup(self):
        session = self.session()
        self.header.write_bytes(b"ignore me")
        before = ((self.repo / ".git/index").read_bytes(), set((self.repo / ".git/objects").rglob("*")))
        original = self.source.stat()
        for suffix in (b"// A", b"// B"):
            self.source.write_bytes(SOURCE + suffix)
            os.utime(self.source, ns=(original.st_atime_ns, original.st_mtime_ns))
            result = session.answer(TU, "0x10", True, None)
            self.assertEqual(result["source_sha256"], hashlib.sha256(SOURCE + suffix).hexdigest())
            self.assertIsNone(result["snapshot_tree"])
            self.assertFalse(result["cache_hit"] or result["credited"] or result["proof"])
            self.assertEqual(result["relocation_check"], {})
            self.assertEqual((self.job / TU).read_bytes(), SOURCE)
            self.assertFalse((self.job / "obj").exists())
            self.assertFalse((self.judge.PILOT / "replay_evidence.csv").exists())
        for _ in range(2):
            report = session.answer(TU, "0x10", False, None)
            self.assertFalse(report["dirty"] or report["credited"] or report["proof"] or report["next_command"])
        self.assertEqual(self.seen, [SOURCE + b"// A", SOURCE + b"// B", SOURCE, SOURCE])
        self.judge.ledger.assert_called_once_with(self.job)
        self.judge.export.assert_called_once_with(self.sha, self.job)
        self.assertEqual(self.judge.resolve_batch_extras.call_count, 4)
        view = self.judge.GitInputs.return_value
        self.assertEqual(view.canonical.call_count, 5)
        self.assertEqual(self.judge.GitInputs.call_args_list[:2],
                         [((self.judge.BARE, self.sha),), ((self.judge.BARE, "main"),)])
        self.assertEqual(self.judge.GitInputs.call_count, 6)
        self.assertEqual(self.judge._coff_snapshot.cache_clear.call_count, 4)
        self.assertEqual(before, ((self.repo / ".git/index").read_bytes(),
                                  set((self.repo / ".git/objects").rglob("*"))))
        self.assertEqual(self.source.read_bytes(), SOURCE + b"// B")
        self.assertEqual(self.header.read_bytes(), b"ignore me")
        self.runner.assert_not_called()

    def test_failed_dirty_requests_leave_no_object_or_overlay_for_another_unit(self):
        self.worker = self.session()
        for suffix, code in ((b"error", 1), (b"exception", 2)):
            self.source.write_bytes(SOURCE + suffix)
            reports = self.query(dict(tu=TU, rva="0x10", dirty=True, obj_dir=str(self.out)),
                                 dict(tu="src/other.cpp", rva="0x20"), dict(tu=TU, rva="0x30"))
            self.assertEqual([r["exit_code"] for r in reports], [code, 0, 0], reports)
            self.assertEqual(reports[2]["role"], "comdat")
            self.assertFalse(any(self.out.iterdir()))
            self.assertEqual(self.seen[-3:], [SOURCE + suffix, self.blobs["src/other.cpp"], SOURCE])

    def test_refuse_noncommit_before_toolchain_setup(self):
        tree = self.git("rev-parse", "HEAD^{tree}").decode().strip()
        with patch.object(focus.precheck, "load_toolchain") as load:
            for pin in (tree, self.sha[:12], "HEAD"):
                with self.subTest(pin=pin), self.assertRaises(focus.ERRORS):
                    focus_session.run(self.repo, pin, io.BytesIO(), io.StringIO())
            load.assert_not_called()

    def test_bad_targets_head_drift_and_changed_compiler_inputs_fail_before_judging(self):
        session = self.session()
        for tu, address in (("src/other.cpp", "0x10"), (TU, "0x40"), (TU, 16), ("../src/a.cpp", "0x10"),
                            (None, "0x10"), ("src/missing.cpp", "0x10")):
            with self.subTest(tu=tu, address=address), self.assertRaises(ValueError):
                session.answer(tu, address, False, None)
        for data in (SOURCE + b"// cl: /O2", SOURCE + b"\0", b"// FUNCTION: BFME2 0x20"):
            self.source.write_bytes(data)
            with self.assertRaises(ValueError):
                session.answer(TU, "0x10", True, None)
        self.git("-c", "user.name=Focus", "-c", "user.email=focus@example.invalid",
                 "commit", "--allow-empty", "-qm", "move")
        with self.assertRaisesRegex(ValueError, "HEAD"):
            session.answer(TU, "0x10", True, None)
        self.judge.checker_hash.return_value = "changed"
        with self.assertRaisesRegex(RuntimeError, "CHECKER_CHANGED"):
            session.answer(TU, "0x10", False, None)
        self.judge.checker_hash.return_value = "checker"
        self.verify.return_value.ok, self.verify.return_value.errors = False, ["changed DLL"]
        with self.assertRaisesRegex(focus.precheck.SetupError, "changed DLL"):
            session.answer(TU, "0x10", False, None)
        self.verify.return_value.ok = True
        self.judge.GitInputs.return_value.canonical.side_effect = ValueError("differs from generated main")
        with self.assertRaisesRegex(ValueError, "generated main"):
            session.answer(TU, "0x10", False, None)
        self.judge.judge_tu.assert_not_called()

    def test_newer_judge_demangler_check_runs_at_startup_and_per_request(self):
        self.judge.verify_demangler = Mock()
        session = self.session()
        session.answer(TU, "0x10", False, None)
        self.assertEqual(self.judge.verify_demangler.call_count, 2)
        self.judge.verify_demangler.side_effect = RuntimeError("demangler changed")
        with self.assertRaisesRegex(RuntimeError, "demangler"):
            session.answer(TU, "0x10", False, None)
        self.assertEqual(self.judge.judge_tu.call_count, 1)

    def test_object_changed_while_reading_bodies_is_refused(self):
        session = self.session()

        def tamper(obj, symbol):
            obj.write_bytes(b"another compile")
            return b"abc", []

        self.judge.read_body.side_effect = tamper
        with self.assertRaisesRegex(ValueError, "changed during diagnosis"):
            session.answer(TU, "0x10", False, None)
        self.assertFalse((self.job / "obj").exists())

    @unittest.skipUnless(os.name == "posix", "descriptor-relative scratch export requires POSIX")
    def test_export_rechecks_directory_identity_and_checker_after_judging(self):
        session = self.session()
        self.judge.checker_hash.side_effect = ["checker", "changed"]
        with self.assertRaisesRegex(RuntimeError, "CHECKER_CHANGED"):
            session.answer(TU, "0x10", False, str(self.out))
        self.assertFalse(any(self.out.iterdir()))
        self.judge.checker_hash.side_effect = None

        def swap(*args):
            result = self.evaluate(*args)
            self.out.rename(self.root / "former")
            self.out.mkdir()
            return result

        self.judge.judge_tu.side_effect = swap
        with self.assertRaisesRegex(ValueError, "obj_dir changed"):
            session.answer(TU, "0x10", False, str(self.out))
        self.assertFalse(any(self.out.iterdir()))
        self.assertFalse(any((self.root / "former").iterdir()))

    @unittest.skipUnless(os.name == "posix", "descriptor-relative scratch export requires POSIX")
    def test_export_refuses_a_replaced_object_and_consistent_new_receipt(self):
        session = self.session()
        target = self.job / "obj" / "src_example.cpp.obj"
        original_export = focus_session.export_object

        def substitute(judge, job, tu, obj, *rest):
            obj.write_bytes(b"another compile")
            receipt = json.loads(self.receipt)
            receipt["object_sha256"] = hashlib.sha256(obj.read_bytes()).hexdigest()
            obj.with_suffix(".obj.compile.json").write_text(json.dumps(receipt))
            return original_export(judge, job, tu, obj, *rest)

        with patch.object(focus_session, "export_object", side_effect=substitute):
            with self.assertRaisesRegex(ValueError, "object changed between judgment and export"):
                session.answer(TU, "0x10", False, str(self.out))
        self.assertFalse(target.exists())
        self.assertFalse(any(self.out.iterdir()))

    @unittest.skipUnless(os.name == "posix", "descriptor-relative scratch export requires POSIX")
    def test_export_copies_the_original_triplet_or_nothing(self):
        session = self.session()
        inside = self.repo / "empty"
        inside.mkdir()
        link = self.root / "link"
        link.symlink_to(self.out)
        for path in (inside, link, Path("relative"), self.root):
            with self.assertRaises(ValueError):
                session.answer(TU, "0x10", False, str(path))
        self.judge.judge_tu.assert_not_called()
        self.judge.compiler_receipt_problems.return_value = ["stale header"]
        with self.assertRaisesRegex(ValueError, "stale header"):
            session.answer(TU, "0x10", False, str(self.out))
        self.judge.compiler_receipt_problems.return_value = []
        with patch.object(focus_session.shutil, "copyfileobj", side_effect=[None, OSError("full")]), \
                self.assertRaisesRegex(OSError, "full"):
            session.answer(TU, "0x10", False, str(self.out))
        self.assertFalse(any(self.out.iterdir()))
        report = session.answer(TU, "0x10", False, str(self.out))
        obj = self.out / "src_example.cpp.obj"
        self.assertEqual(report["object_path"], str(obj))
        with self.assertRaises(ValueError):
            session.answer(TU, "0x10", False, str(self.out))
        self.assertEqual({p.name: p.read_bytes() for p in self.out.iterdir()},
                         {obj.name: b"synthetic " + SOURCE, obj.name + ".compile.json": self.receipt,
                          obj.name + ".includes.json": b"[ ]\n"})


class BatchTests(SessionFixture):
    source_blob = BATCH_SOURCE

    def setUp(self):
        super().setUp()
        self.worker = self.session()

    def test_four_owned_rows_share_one_judgment_in_request_order(self):
        self.statuses = {0x40: "MISSING", 0x50: "PARTIAL"}
        self.source.write_bytes(BATCH_SOURCE + b"// edit")
        four = dict(tu=TU, rvas=["0x50", "0X0010", "0x40", "0x20"], dirty=True)
        report, pair, single = self.query(four, dict(tu=TU, rvas=["0x20", "0x10"]), dict(tu=TU, rva="0x10"))
        self.assertEqual([r["exit_code"] for r in (report, pair, single)], [0, 0, 0], [report, pair, single])
        self.assertEqual(self.judge.judge_tu.call_count, 3)
        self.assertEqual(self.seen, [BATCH_SOURCE + b"// edit", BATCH_SOURCE, BATCH_SOURCE])
        self.assertEqual([t["rva"] for t in report["targets"]],
                         ["0x00000050", "0x00000010", "0x00000040", "0x00000020"])
        self.assertEqual([t["status"] for t in report["targets"]], ["PARTIAL", "MATCH", "MISSING", "MATCH"])
        self.assertEqual(report["source_sha256"], hashlib.sha256(BATCH_SOURCE + b"// edit").hexdigest())
        for rep in (report, pair):
            self.assertFalse(rep["credited"] or rep["proof"] or rep["hosted_verified"] or rep["next_command"])
            self.assertEqual(rep["outcome"], "diagnostic")
            for row in rep["targets"]:
                self.assertFalse(row["credited"] or row["proof"])
                self.assertNotIn("proofs", row["relocation_check"])
                self.assertFalse({"verification_blockers", "accepted_extras", "rejected_extras", "error",
                                  "owned_order_inversions"} & row.keys())
        self.assertEqual((single["rva"], single["status"]), ("0x00000010", "MATCH"))
        self.assertNotIn("targets", single)
        self.assertEqual((self.job / TU).read_bytes(), BATCH_SOURCE)
        self.assertFalse((self.job / "obj").exists())
        self.judge.export.assert_called_once()

    def test_all_targets_checked_before_any_compile(self):
        pair = ["0x10", "0x20"]
        invalid = [None, 1, "0x10", {}, [], ["0x10"], ["0x10", "0X00000010"], pair + ["0x40", "0x50", "0x60"],
                   *[["0x10", value] for value in (None, False, 32, [], {}, "20", "0x123456789", "0x99", "0x30")]]
        bad = [dict(tu=TU, rvas=values) for values in invalid]
        bad.extend([dict(tu=TU, rva="0x10", rvas=pair), dict(tu=TU, rva=None, rvas=pair), dict(tu=TU, rva=pair),
                    dict(rvas=pair), dict(tu="src/other.cpp", rvas=pair),
                    dict(tu=TU, rvas=pair, dirty=True, dirty_paths=["src/other.cpp"]),
                    dict(tu=TU, rvas=pair, dirty=True, dirty_paths=[HEADER], obj_dir=str(self.out))])
        replies = self.query(*bad)
        self.assertEqual([r["exit_code"] for r in replies], [2] * len(bad), replies)
        self.assertIn("two to four", replies[invalid.index(pair + ["0x40", "0x50", "0x60"])]["error"])
        self.judge.object_rows.return_value[-1]["role"] = "comdat"
        bad, = self.query(dict(tu=TU, rvas=pair + ["0x50"]))
        self.assertIn("owned", bad["error"])
        self.judge.judge_tu.assert_not_called()

    def test_header_overlay_batch_compiles_once_and_restores_the_projection(self):
        self.expected_header = b"header for batch\n"
        self.header.write_bytes(self.expected_header)
        report, = self.query(dict(tu=TU, rvas=["0x20", "0x40", "0x10"], dirty=True, dirty_paths=[HEADER]))
        self.assertEqual(report["exit_code"], 0, report)
        self.assertEqual((report["scope"], report["changed_paths"]), (focus.OVERLAY_SCOPE, [HEADER]))
        self.assertEqual([t["rva"] for t in report["targets"]], ["0x00000020", "0x00000040", "0x00000010"])
        self.assertEqual(self.judge.judge_tu.call_count, 1)
        self.assertEqual((self.job / HEADER).read_bytes(), self.blobs[HEADER])
        self.assertFalse((self.job.parent / "original").exists())

    def test_compile_error_in_a_batch_is_one_exit_for_every_target(self):
        self.source.write_bytes(BATCH_SOURCE + b"error")
        report, = self.query(dict(tu=TU, rvas=["0x10", "0x20"], dirty=True))
        self.assertEqual((report["exit_code"], report["outcome"]), (1, "compile_error"))
        self.assertEqual([t["status"] for t in report["targets"]], ["COMPILE_ERROR"] * 2)
        self.assertEqual(report["error"], "compile failed")

    @unittest.skipUnless(os.name == "posix", "descriptor-relative scratch export requires POSIX")
    def test_batch_exports_the_one_object_behind_every_target(self):
        report, = self.query(dict(tu=TU, rvas=["0x10", "0x40"], obj_dir=str(self.out)))
        self.assertEqual(report["exit_code"], 0, report)
        self.assertEqual(report["object_path"], str(self.out / "src_example.cpp.obj"))
        self.assertEqual(len(list(self.out.iterdir())), 3)


class OverlayTests(SessionFixture):
    second = "include/nested/example.h"
    extra_files = {second: b"nested\n"}

    def setUp(self):
        super().setUp()
        self.worker = self.session()
        self.expected_header = b"header A\n"
        self.header.write_bytes(self.expected_header)
        self.request = dict(tu=TU, rva="0x10", dirty=True, dirty_paths=[HEADER])

    def state(self):
        return (self.git("show-ref", "--head"), (self.repo / ".git/HEAD").read_bytes(),
                (self.repo / ".git/index").read_bytes(), set((self.repo / ".git/objects").rglob("*")),
                self.source.read_bytes(), self.header.read_bytes())

    def test_header_only_ignores_dirty_target_then_explicit_pair_reuses_private_session(self):
        self.source.write_bytes(SOURCE + b"// changed")
        other = self.repo / "other file.cpp"
        other.write_bytes(b"ignored")
        before = self.state()
        pair = dict(self.request, dirty_paths=[TU, HEADER])
        header, both, reordered = self.query(self.request, pair, dict(pair, dirty_paths=[HEADER, TU]))
        self.assertEqual([r["exit_code"] for r in (header, both, reordered)], [0, 0, 0], [header, both, reordered])
        self.assertEqual(header["changed_paths"], [HEADER])
        self.assertEqual(header["ignored_dirty_paths"], sorted([TU, other.name]))
        self.assertEqual(header["source_sha256"], hashlib.sha256(SOURCE).hexdigest())
        self.assertEqual(header["dirty_files"], {HEADER: dict(
            base_sha256=hashlib.sha256(self.blobs[HEADER]).hexdigest(),
            sha256=hashlib.sha256(self.expected_header).hexdigest(), bytes=len(self.expected_header))})
        self.assertEqual(both["changed_paths"], [HEADER, TU])
        self.assertEqual(both["ignored_dirty_paths"], [other.name])
        self.assertEqual(both["source_sha256"], hashlib.sha256(self.source.read_bytes()).hexdigest())
        self.assertNotEqual(header["dirty_id"], both["dirty_id"])
        self.assertEqual(both, reordered)
        for report in (header, both):
            self.assertEqual((report["scope"], report["status"]), (focus.OVERLAY_SCOPE, "MATCH"))
            self.assertFalse(report["hosted_verified"] or report["credited"] or report["cache_hit"])
            self.assertIsNone(report["proof"])
            self.assertEqual(report["relocation_check"], {})
            self.assertIsNone(report["snapshot_tree"])
            self.assertIsNone(report["next_command"])
            self.assertNotIn("object_path", report)
        self.expected_header = self.blobs[HEADER]
        plain, clean = self.query(dict(tu=TU, rva="0x10", dirty=True), dict(tu=TU, rva="0x10"))
        self.assertEqual([plain["exit_code"], clean["exit_code"]], [0, 0])
        self.assertNotIn("dirty_id", plain)
        self.assertEqual(self.seen, [SOURCE] + [self.source.read_bytes()] * 3 + [SOURCE])
        self.assertEqual(self.state(), before)
        self.assertEqual(other.read_bytes(), b"ignored")
        self.judge.export.assert_called_once()
        self.judge.ledger.assert_called_once()
        self.runner.assert_not_called()

    def test_batch_targets_must_be_annotated_owned_rows_of_the_unit(self):
        request = {k: v for k, v in self.request.items() if k != "rva"}
        report, = self.query(dict(request, rvas=["0x10", "0x20"]))
        self.assertEqual(report["exit_code"], 2)
        self.assertIn("annotated owned", report["error"])
        self.judge.judge_tu.assert_not_called()

    def test_multiple_headers_with_same_basename_are_applied_and_restored_by_full_path(self):
        nested = self.repo / self.second
        nested.write_bytes(b"new nested\n")
        self.source.write_bytes(SOURCE + b"// changed")
        projected = self.job / self.second
        observed = []

        def evaluate(*args):
            observed.append(projected.read_bytes())
            return self.evaluate(*args)

        self.judge.judge_tu.side_effect = evaluate
        full, subset = self.query(dict(self.request, dirty_paths=[TU, self.second, HEADER]), self.request)
        self.assertEqual(full["changed_paths"], sorted([TU, self.second, HEADER]))
        self.assertIn(self.second, subset["ignored_dirty_paths"])
        self.assertEqual(observed, [nested.read_bytes(), self.blobs[self.second]])
        self.assertEqual(self.seen, [self.source.read_bytes(), SOURCE])
        self.assertEqual(projected.read_bytes(), self.blobs[self.second])
        self.assertEqual((self.job / HEADER).read_bytes(), self.blobs[HEADER])
        self.judge.export.assert_called_once()

    @unittest.skipUnless(os.name == "posix", "private worker requires POSIX")
    def test_one_shot_dispatch_uses_the_same_worker_and_propagates_status(self):
        def execute(command, argv, env):
            self.assertEqual(command, sys.executable)
            self.assertEqual(argv[3], self.sha)
            self.assertEqual(env["GIT_OPTIONAL_LOCKS"], "0")
            return focus_session.main(argv[3:])

        def serve(repo, sha, source, output):
            self.assertEqual((repo, sha), (self.repo, self.sha))
            focus_session.stream(sha, self.worker.answer, source, output)

        before = self.state()
        args = [*self.args, "--dirty-path", HEADER]
        with patch.object(focus.os, "execve", side_effect=execute), \
                patch.object(focus_session, "run", side_effect=serve) as run:
            code, report = run_json(args)
            self.assertEqual((code, report), (0, self.query(self.request)[0]))
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(focus.main([*args, "--expect-dirty-id", report["dirty_id"]]), 0)
            self.assertIn(report["dirty_id"], output.getvalue())
            self.assertIn("changed " + HEADER, output.getvalue())
            self.assertNotIn("Snapshot tree", output.getvalue())
            self.source.write_bytes(SOURCE + b"error")
            code, report = run_json([*args, "--dirty-path", TU])
            self.assertEqual((code, report["status"], report["changed_paths"]), (1, "COMPILE_ERROR", [HEADER, TU]))
            self.source.write_bytes(SOURCE)
            run.side_effect = ValueError("setup failed")
            code, report = run_json(args)
            self.assertEqual((code, report["error"]), (2, "setup failed"))
        self.assertEqual(self.state(), before)
        self.runner.assert_not_called()

    def test_invalid_allowlists_never_fall_back_to_plain_dirty(self):
        bad = [None, [], HEADER, [None], [HEADER, HEADER.upper()], [TU, "src/other.cpp"],
               ["src/other.cpp"], ["src/Code/Tools/export.cpp"], ["config/map.json"], ["include/upstream/a.h"],
               ["include/../outside.h"], ["include//a.h"], ["include/aux.h"], ["include/./a.h"],
               ["include/a.cpp"], ["include/untracked.h"], ["include/a\\b.h"], ["/include/a.h"],
               [f"include/{n}.h" for n in range(focus.MAX_HEADERS + 1)]]
        (self.repo / "include/untracked.h").write_bytes(b"new")
        requests = [dict(self.request, dirty_paths=paths) for paths in bad]
        requests.extend([dict(self.request, dirty=False), dict(self.request, expect_dirty_id=None),
                         dict(self.request, expect_dirty_id="abc"), dict(self.request, obj_dir=str(self.out)),
                         dict(tu=TU, rva="0x10", dirty=True, expect_dirty_id="a" * 64)])
        results = self.query(*requests)
        self.assertEqual([r["exit_code"] for r in results], [2] * len(requests), results)
        self.assertFalse(any(self.out.iterdir()))
        with patch.object(focus, "launch_session") as launch:
            for args in (["--rva", "0x10", "--tu", TU, "--dirty-path", HEADER],
                         ["--dirty", "--rva", "0x10", "--dirty-path", HEADER],
                         [*self.args, "--expect-dirty-id", "0" * 64],
                         ["--serve", "--rev", self.sha, "--dirty-path", HEADER]):
                self.assertEqual(run_json(args)[0], 2)
            launch.assert_not_called()
        self.judge.judge_tu.assert_not_called()

    def test_reject_staged_changes_inside_or_outside_selection(self):
        for path in (self.source, self.header):
            with self.subTest(path=path):
                data = path.read_bytes()
                path.write_bytes(data + b"// staged")
                self.git("add", "--", path.relative_to(self.repo).as_posix())
                path.write_bytes(data)
                before = self.state()
                report, = self.query(self.request)
                self.assertEqual(report["exit_code"], 2)
                self.assertIn("staged", report["error"])
                self.assertEqual(self.state(), before)
                self.git("restore", "--staged", "--", path.relative_to(self.repo).as_posix())
        self.judge.judge_tu.assert_not_called()

    def test_reject_size_encoding_controls_and_empty_diffs(self):
        for data in (b"\xff", b"x\0", self.blobs[HEADER], b"x" * (focus.MAX_FILE_BYTES + 1)):
            self.header.write_bytes(data)
            self.assertEqual(self.query(self.request)[0]["exit_code"], 2)
        self.header.write_bytes(self.expected_header)
        pair = dict(self.request, dirty_paths=[TU, HEADER])
        with patch.object(focus, "MAX_OVERLAY_BYTES", len(SOURCE)):
            self.assertEqual(self.query(pair)[0]["exit_code"], 2)
        for data in (b"// FUNCTION: BFME2 0x11", SOURCE + b"// cl: /O2"):
            self.source.write_bytes(data)
            self.assertEqual(self.query(pair)[0]["exit_code"], 2)
        self.judge.judge_tu.assert_not_called()

    def test_same_stat_edit_and_stale_expected_identity(self):
        before = self.header.stat()
        request = dict(self.request, dirty_paths=[TU, HEADER])
        first, = self.query(request)
        self.assertEqual(first["changed_paths"], [HEADER])  # The allowlisted TU is clean.
        pinned = dict(request, expect_dirty_id=first["dirty_id"])
        self.assertEqual(self.query(pinned)[0], first)
        self.expected_header = b"header B\n"
        self.header.write_bytes(self.expected_header)
        os.utime(self.header, ns=(before.st_atime_ns, before.st_mtime_ns))
        stale, fresh = self.query(pinned, request)
        self.assertEqual(stale["exit_code"], 2)
        self.assertIn("stale dirty", stale["error"])
        self.assertNotEqual(first["dirty_id"], fresh["dirty_id"])
        self.assertEqual(self.judge.judge_tu.call_count, 3)
        self.judge.export.assert_called_once()

    def test_drift_during_compile_discards_verdict_and_restores_private_files(self):
        def mutate(*args):
            unit = self.evaluate(*args)
            action()
            return unit

        self.judge.judge_tu.side_effect = mutate
        for action, message in (
                (lambda: self.header.write_bytes(b"header B\n"), "inputs changed"),
                (lambda: (self.job / HEADER).write_bytes(b"header B\n"), "private input changed"),
                (lambda: self.git("add", "--", HEADER), "staged"),
                (lambda: self.git("-c", "user.name=Focus", "-c", "user.email=focus@example.invalid",
                                  "commit", "--allow-empty", "-qm", "move"), "HEAD")):
            self.header.write_bytes(self.expected_header)
            report, = self.query(self.request)
            self.assertEqual(report["exit_code"], 2, report)
            self.assertIn(message, report["error"])
            self.assertNotIn("status", report)
            self.assertEqual((self.job / HEADER).read_bytes(), self.blobs[HEADER])
            self.assertFalse((self.job / "obj").exists())
            self.assertFalse((self.job.parent / "original").exists())
            if message == "staged":
                self.git("restore", "--staged", "--", HEADER)

    def test_partial_install_compile_error_and_judge_exception_restore_every_file(self):
        pair = dict(self.request, dirty_paths=[HEADER, TU])
        original_open = Path.open

        def fail_second(path, mode="r", *args, **kwargs):
            if path == self.job / TU and mode == "xb":
                raise OSError("disk full")
            return original_open(path, mode, *args, **kwargs)

        self.source.write_bytes(SOURCE + b"error")
        with patch.object(Path, "open", fail_second):
            failure, = self.query(pair)
        self.assertEqual((failure["exit_code"], failure["error"]), (2, "disk full"))
        self.judge.judge_tu.assert_not_called()
        for suffix, code in ((b"error", 1), (b"exception", 2)):
            self.source.write_bytes(SOURCE + suffix)
            result, = self.query(pair)
            self.assertEqual(result["exit_code"], code, result)
            self.assertEqual((self.job / HEADER).read_bytes(), self.blobs[HEADER])
            self.assertEqual((self.job / TU).read_bytes(), SOURCE)
            self.assertFalse((self.job / "obj").exists())
            self.assertFalse((self.judge.PILOT / "replay_evidence.csv").exists())
        self.expected_header = self.blobs[HEADER]
        self.assertEqual(self.query(dict(tu=TU, rva="0x10"))[0]["exit_code"], 0)
        self.judge.export.assert_called_once()


class UpstreamContractTests(unittest.TestCase):
    """The pinned judge, cache, permit and path modules provide exactly what the session calls.

    Parsed from source: importing the judge would configure Wine, the runner and tempfile."""

    @classmethod
    def setUpClass(cls):
        tools = focus.precheck.REPO_ROOT / "tools"
        cls.modules = {name: ast.parse((tools / path).read_text(encoding="utf-8"))
                       for name, path in (("judge", "judge/bin/judge.py"), ("result_cache", "judge/result_cache.py"),
                                          ("build", "judge/runner-tools/build.py"),
                                          ("host_permits", "judge/host_permits.py"),
                                          ("checker_configuration", "judge/checker_configuration.py"))}

    def names(self, module):
        found = {}
        for node in self.modules[module].body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                found[node.name] = node
            elif isinstance(node, ast.Assign):
                found.update((t.id, node) for t in node.targets if isinstance(t, ast.Name))
            elif isinstance(node, ast.ImportFrom):
                found.update((alias.asname or alias.name, node) for alias in node.names)
            elif isinstance(node, ast.Import):
                found.update((alias.asname or alias.name, node) for alias in node.names)
        return found

    @staticmethod
    def arguments(node):
        return [arg.arg for arg in node.args.args]

    def test_judge_module_surface(self):
        judge = self.names("judge")
        used = {"Permit", "GitInputs", "BARE", "PILOT", "RETAIL", "WINE_PREFIX", "IMPORTED_CHECKER", "_OVERLAY",
                "build", "ANNOT", "masked", "mask_like", "checker_hash", "judge_workers", "export", "ledger",
                "_coff_snapshot", "read_body", "object_rows", "judge_tu", "resolve_batch_extras",
                "compiler_receipt_problems", "effective_source", "compile_settings", "compilation_contract",
                "compiler_base"}
        self.assertEqual(used - judge.keys(), set())
        self.assertEqual(self.arguments(judge["export"])[:2], ["rev", "dest"])
        self.assertEqual(self.arguments(judge["judge_tu"]), ["job", "tu", "led"])
        self.assertEqual(self.arguments(judge["compiler_receipt_problems"]), ["job", "tu", "obj"])
        decorators = [ast.unparse(d) for d in judge["_coff_snapshot"].decorator_list]
        self.assertTrue(any(d.startswith("lru_cache") for d in decorators))
        source = ast.unparse(judge["compile_tu"])
        for field in ("compiler_contract", "include_capture", "msvc-showIncludes-v1", "source_sha256",
                      "object_sha256", "headers", ".compile.json", ".includes.json"):
            self.assertIn(field, source)

    def test_cache_build_and_permit_surface(self):
        inputs = next(node for node in self.modules["result_cache"].body
                      if isinstance(node, ast.ClassDef) and node.name == "GitInputs")
        methods = {node.name: node for node in inputs.body if isinstance(node, ast.FunctionDef)}
        self.assertEqual(self.arguments(methods["__init__"]), ["self", "bare", "revision"])
        self.assertEqual(self.arguments(methods["canonical"]), ["self", "main"])
        self.assertIn("read", methods)
        build = self.names("build")
        self.assertIn("read_target_bytes", build)
        self.assertTrue(any("lru_cache" in ast.unparse(d) for d in build["dxsdk_root"].decorator_list))
        permits = self.names("host_permits")
        self.assertIn("root", self.arguments(permits["Permit"].body[0]))
        self.assertEqual(self.arguments(permits["local_run"])[0], "root")

    def test_session_environment_reaches_the_judge_paths(self):
        configured = {node.args[0].value for node in ast.walk(self.modules["checker_configuration"])
                      if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "configured_path"
                      and node.args and isinstance(node.args[0], ast.Constant)}
        self.assertLessEqual({"STATE", "REPO", "RETAIL", "WINEPREFIX", "RUNNER"}, configured)
        env = focus.backends.judge_environment({"roots": {"vc71": "/vc", "runner": "/runner"}},
                                               repo_git_dir="/git", retail="/game.dat", state="/state")
        self.assertLessEqual({"BFME_JUDGE_" + name for name in ("STATE", "REPO", "RETAIL", "WINEPREFIX", "RUNNER")},
                             env.keys())


if __name__ == "__main__":
    unittest.main()
