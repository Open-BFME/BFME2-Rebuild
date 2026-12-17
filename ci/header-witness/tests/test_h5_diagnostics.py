"""The worker's versioned diagnostic completeness metadata (ci/managed-nt2/pool_worker.py, pool_protocol.py).

It is computed over the whole compiler log before the display text is bounded, bound to the request, profile, unit,
contract and source, and returned only when a plan row asks for it, so the H2 probe receipt keeps its exact legacy
result keys (ci/managed-check/header_worker_proof.py) and RPC version 1 is unchanged."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "managed-nt2"))
sys.path.insert(0, str(HERE.parents[1] / "managed-check"))
sys.path.insert(0, str(HERE))
import header_worker_proof  # noqa: E402
import pool_protocol  # noqa: E402
import pool_worker  # noqa: E402
import vc71  # noqa: E402

TU = "src/t.cpp"
OBJECT = vc71.store("evidence-vc71.json")


def recorded_object():
    data = json.loads((HERE / "fixtures/evidence-vc71.json").read_text())
    return OBJECT.object({"include/Foo.h": data["base"].encode(), TU: data["source"].encode()}, TU,
                         [flag for flag in data["flags"] if flag not in ("-nologo", "-c")])


class Layout:
    guest_job = Path("/ci/job")

    def flag(self, flag):
        return flag

    def environment(self, options):
        return {}

    def record(self, raw, files, tu):
        return None


def run_one(output, returncode, entry_extra=None, request_digest="r" * 64, pin="p" * 64, obj=b""):
    files = {TU: "s" * 64, "include/Foo.h": "h" * 64}
    entry = {"tu": TU, "flags": ["-c", "-showIncludes"], "source": "s" * 64, "contract": "c" * 64, "env": {}}
    entry.update(entry_extra or {})
    profile = {"launcher": "/launcher", "wine": "/wine", "compiler": "/cl.exe", "timeout_s": 60}

    def fake_run(command, cwd, env, stdin, stdout, stderr, timeout, check):
        stdout.write(output.encode())
        return subprocess.CompletedProcess(command, returncode)
    with tempfile.TemporaryDirectory() as job, \
            unittest.mock.patch.object(pool_worker.subprocess, "run", fake_run), \
            unittest.mock.patch.object(pool_worker, "read_regular", lambda path, limit: obj):
        return pool_worker.one(profile, Layout(), Path(job), files, entry, 0, request_digest, pin)


ERRORS = "".join(f"src\\t.cpp({10 + i}) : error C2664: 'take' : cannot convert parameter 1 from 'void *' to "
                 f"'Bar *'\n" for i in range(9))


class Summary(unittest.TestCase):
    def test_without_a_request_the_legacy_result_keys_are_exact(self):
        result = run_one(ERRORS, 2)
        self.assertEqual(set(result), {"tu", "source", "contract", "status", "diagnostics"})
        self.assertEqual(len(result["diagnostics"].splitlines()), 8)                  # the bounded display
        result = run_one("", 0, obj=recorded_object())
        self.assertEqual(set(result), {"tu", "source", "contract", "status", "artifact", "sha256", "includes"})

    def test_the_requested_summary_counts_every_error_before_truncation_and_binds_the_request(self):
        padding = "warning text\n" * 4000                     # pushes the last errors past the display window
        lines = ERRORS.splitlines(keepends=True)
        result = run_one("".join(lines[:2]) + padding + "".join(lines[2:]), 2, {"diagnostic_summary": 1})
        summary = result["diagnostic_summary"]
        self.assertEqual({key: summary[key] for key in ("version", "request", "profile", "tu", "contract", "source")},
                         {"version": 1, "request": "r" * 64, "profile": "p" * 64, "tu": TU, "contract": "c" * 64,
                          "source": "s" * 64})
        self.assertEqual((summary["total_error_count"], len(summary["error_lines"])), (9, 8))
        self.assertFalse(summary["all_error_lines_captured"])                       # the ninth was dropped
        self.assertEqual(summary["error_lines"][0], [TU, 10, "C2664",
                                                     "'take' : cannot convert parameter 1 from 'void *' to 'Bar *'"])
        self.assertLess(len(result["diagnostics"].splitlines()), 8)

    def test_a_clean_compile_reports_zero_errors(self):
        result = run_one("t.cpp\n", 0, {"diagnostic_summary": 1}, obj=recorded_object())
        summary = result["diagnostic_summary"]
        self.assertEqual((summary["total_error_count"], summary["all_error_lines_captured"],
                          summary["unclassified_count"], summary["error_lines"]), (0, True, 0, []))

    def test_unclassified_and_unapproved_error_lines_are_counted(self):
        output = ("cl : Command line error D8003 : missing source filename\n"
                  "Z:\\outside\\x.h(3) : error C2143: syntax error\n"
                  "src\\t.cpp(4) : fatal error C1004: unexpected end of file\n")
        summary = pool_protocol.diagnostic_summary(TU, output, ["include/Foo.h"], {})
        self.assertEqual((summary["total_error_count"], summary["unclassified_count"], summary["error_lines"]),
                         (3, 2, [[TU, 4, "C1004", "unexpected end of file"]]))

    def test_an_invalid_request_flag_is_refused(self):
        for value in (True, 2, "1"):
            with self.subTest(value=value), self.assertRaises(pool_protocol.ProtocolError):
                run_one(ERRORS, 2, {"diagnostic_summary": value})
        with self.assertRaises(pool_protocol.ProtocolError):
            run_one(ERRORS, 2, {"diagnostic_summary": 1}, request_digest=None)

    def test_the_h2_probe_receipt_keeps_its_exact_legacy_keys(self):
        """header_worker_proof.collect accepts the unchanged error result and still refuses any extra key."""
        payload = b'{"plan":[]}'
        row = {"tu": TU, "source": "s" * 64, "contract": "c" * 64}
        contracts = {TU: ("include/Foo.h", {"profile_sha256": "p" * 64}, ())}
        legacy = run_one(ERRORS, 2)
        reply = {"version": 1, "request": hashlib.sha256(payload).hexdigest(), "profile": "p" * 64,
                 "results": [legacy]}
        found = header_worker_proof.collect(reply, payload, [row], contracts, {}, {})
        self.assertEqual(found[TU]["status"], "held")
        extended = dict(reply, results=[run_one(ERRORS, 2, {"diagnostic_summary": 1})])
        with self.assertRaises(ValueError):
            header_worker_proof.collect(extended, payload, [row], contracts, {}, {})

    def test_rpc_version_one_is_unchanged(self):
        self.assertEqual(pool_protocol.VERSION, 1)
        measure = (HERE.parents[1] / "managed-nt2" / "measure.py").read_text()
        self.assertIn('reply["version"] != 1', measure)
        self.assertNotIn("diagnostic_summary", measure)
        self.assertNotIn("diagnostic_summary", (HERE.parents[1] / "managed-check" / "header_worker_proof.py")
                         .read_text())


if __name__ == "__main__":
    unittest.main()
