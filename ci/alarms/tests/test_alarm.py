"""Unit tests for ci/alarms/alarm.py HTTP retry, headers, clear query, and token resolution."""

from email.message import Message
import io
import json
import os
from pathlib import Path
import sys
import unittest
from unittest import mock
import urllib.error

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import alarm  # noqa: E402


def make_http_error(code, body_text="", headers=None):
    hdrs = Message()
    for key, value in (headers or {}).items():
        hdrs[key] = str(value)
    return urllib.error.HTTPError(
        "https://api.github.com/repos/Open-BFME/BFME2-Rebuild/issues",
        code,
        "err",
        hdrs,
        io.BytesIO(body_text.encode("utf-8")),
    )


class FakeResponse:
    def __init__(self, payload):
        self._raw = json.dumps(payload).encode("utf-8") if payload is not None else b""

    def read(self, _limit=-1):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class AlarmGitHubClientTests(unittest.TestCase):
    def test_sends_user_agent_header(self):
        seen = {}

        def fake_urlopen(req, timeout=30):
            seen["headers"] = dict(req.header_items())
            return FakeResponse([])

        api = alarm.GitHub("Open-BFME/BFME2-Rebuild", "secret-tok")
        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = api.call("GET", "issues?labels=alarm")
        self.assertEqual(res, [])
        self.assertEqual(seen["headers"].get("User-agent"), alarm.USER_AGENT)

    def test_retries_403_429_and_5xx_with_bounded_backoff(self):
        sleeps = []
        logs = []
        responses = [
            make_http_error(403, '{"message":"API rate limit exceeded"}', {
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": "1012",
                "X-GitHub-Request-Id": "REQ-403",
            }),
            make_http_error(429, '{"message":"secondary rate limit"}', {
                "Retry-After": "120",
            }),
            make_http_error(503, "Service Unavailable", {}),
            FakeResponse([{"number": 7, "state": "open"}]),
        ]

        def fake_urlopen(req, timeout=30):
            nxt = responses.pop(0)
            if isinstance(nxt, Exception):
                raise nxt
            return nxt

        api = alarm.GitHub(
            "Open-BFME/BFME2-Rebuild",
            "secret-tok",
            max_attempts=4,
            max_wait=45.0,
            sleep=sleeps.append,
            clock=lambda: 1000.0,
            err=logs.append,
        )
        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = api.call("GET", "issues?labels=alarm")

        self.assertEqual(res, [{"number": 7, "state": "open"}])
        # 1st: reset(1012) - now(1000) + 1 = 13.0; 2nd: Retry-After 120 clamped to 45.0; 3rd: 2**3 = 8.0
        self.assertEqual(sleeps, [13.0, 45.0, 8.0])
        joined = "\n".join(logs)
        self.assertIn("HTTP 403", joined)
        self.assertIn("X-RateLimit-Remaining=0", joined)
        self.assertIn("API rate limit exceeded", joined)
        self.assertIn("HTTP 429", joined)
        self.assertIn("HTTP 503", joined)
        self.assertNotIn("secret-tok", joined)

    def test_exhausted_403_logs_error_body_and_raises(self):
        sleeps = []
        logs = []

        def fake_urlopen(req, timeout=30):
            raise make_http_error(403, '{"message":"Resource not accessible"}', {
                "X-RateLimit-Limit": "1000",
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": "9999999999",
            })

        api = alarm.GitHub(
            "Open-BFME/BFME2-Rebuild",
            "secret-tok",
            max_attempts=3,
            max_wait=30.0,
            sleep=sleeps.append,
            clock=lambda: 1000.0,
            err=logs.append,
        )
        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                api.call("GET", "issues?labels=alarm")
        self.assertEqual(ctx.exception.code, 403)
        self.assertEqual(sleeps, [30.0, 30.0])
        joined = "\n".join(logs)
        self.assertIn("attempt 3/3", joined)
        self.assertIn("Resource not accessible", joined)
        self.assertIn("X-RateLimit-Limit=1000", joined)
        self.assertNotIn("secret-tok", joined)

    def test_404_not_retried_and_silent(self):
        sleeps = []
        logs = []
        calls = 0

        def fake_urlopen(req, timeout=30):
            nonlocal calls
            calls += 1
            raise make_http_error(404, '{"message":"Not Found"}')

        api = alarm.GitHub(
            "Open-BFME/BFME2-Rebuild",
            "secret-tok",
            max_attempts=4,
            sleep=sleeps.append,
            err=logs.append,
        )
        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                api.call("GET", "labels/alarm")
        self.assertEqual(ctx.exception.code, 404)
        self.assertEqual(calls, 1)
        self.assertEqual(sleeps, [])
        self.assertEqual(logs, [])


class AlarmQueryAndTokenTests(unittest.TestCase):
    def test_clear_queries_state_open_and_raise_queries_state_all(self):
        paths = []

        class RecordingApi:
            def call(self, method, path, body=None):
                paths.append((method, path))
                if method == "GET" and path.startswith("issues?"):
                    return []
                if method == "GET" and path == "labels/alarm":
                    return {}
                if method == "POST" and path == "issues":
                    return {"number": 9}
                raise AssertionError((method, path))

        api = RecordingApi()
        self.assertEqual(alarm.clear_alarm(api, "state-parity", "", out=lambda _m: None), "none")
        self.assertEqual(len(paths), 1)
        self.assertIn("state=open", paths[0][1])
        self.assertNotIn("state=all", paths[0][1])

        paths.clear()
        self.assertEqual(alarm.raise_alarm(api, "state-parity", "detail", "", out=lambda _m: None), "opened")
        self.assertIn("state=all", paths[0][1])

    def test_token_resolution_priority_and_fallback(self):
        captured = []

        class StubGitHub:
            def __init__(self, repo, token):
                captured.append((repo, token))

            def call(self, method, path, body=None):
                return []

        base_env = {"GITHUB_REPOSITORY": "Open-BFME/BFME2-Rebuild"}

        # 1. BFME_ALARM_TOKEN overrides ALARM_TOKEN and GITHUB_TOKEN
        with mock.patch.dict(os.environ, {
            **base_env,
            "BFME_ALARM_TOKEN": "bfme-tok",
            "ALARM_TOKEN": "alarm-tok",
            "GITHUB_TOKEN": "gh-tok",
        }, clear=True), mock.patch.object(alarm, "GitHub", StubGitHub):
            self.assertEqual(alarm.main(["clear", "state-parity"]), 0)
        self.assertEqual(captured[-1], ("Open-BFME/BFME2-Rebuild", "bfme-tok"))

        # 2. ALARM_TOKEN used when BFME_ALARM_TOKEN is empty/unset
        with mock.patch.dict(os.environ, {
            **base_env,
            "BFME_ALARM_TOKEN": "  ",
            "ALARM_TOKEN": "alarm-tok",
            "GITHUB_TOKEN": "gh-tok",
        }, clear=True), mock.patch.object(alarm, "GitHub", StubGitHub):
            self.assertEqual(alarm.main(["clear", "state-parity"]), 0)
        self.assertEqual(captured[-1], ("Open-BFME/BFME2-Rebuild", "alarm-tok"))

        # 3. Clean fallback to GITHUB_TOKEN when only GITHUB_TOKEN is set
        with mock.patch.dict(os.environ, {
            **base_env,
            "GITHUB_TOKEN": "gh-tok",
        }, clear=True), mock.patch.object(alarm, "GitHub", StubGitHub):
            self.assertEqual(alarm.main(["clear", "state-parity"]), 0)
        self.assertEqual(captured[-1], ("Open-BFME/BFME2-Rebuild", "gh-tok"))

        # 4. Missing all tokens returns exit code 1
        with mock.patch.dict(os.environ, base_env, clear=True):
            buf = io.StringIO()
            with mock.patch("sys.stdout", buf):
                self.assertEqual(alarm.main(["clear", "state-parity"]), 1)
            self.assertIn("BFME_ALARM_TOKEN", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
