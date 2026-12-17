import json
import tempfile
import time
import unittest
from pathlib import Path

from bench3d import adapters


def lines(*objs):
    return "\n".join(json.dumps(o) for o in objs)


def start(mid, inp, read, write):
    return {"type": "stream_event", "event": {"type": "message_start", "message": {"id": mid, "model": "claude-x", "usage": {
        "input_tokens": inp, "cache_read_input_tokens": read, "cache_creation_input_tokens": write, "output_tokens": 1,
        "cache_creation": {"ephemeral_5m_input_tokens": 0, "ephemeral_1h_input_tokens": write}}}}}


def delta(out):
    return {"type": "stream_event", "event": {"type": "message_delta", "usage": {"output_tokens": out}}}


RESULT = {"type": "result", "is_error": False, "result": "done", "modelUsage": {"claude-x": {
    "inputTokens": 10, "outputTokens": 70, "cacheReadInputTokens": 200000, "cacheCreationInputTokens": 30,
    "thinkingTokens": 5, "cacheCreationEphemeral5mInputTokens": 10, "cacheCreationEphemeral1hInputTokens": 20}}}


class ClaudeParseTest(unittest.TestCase):
    def test_totals_come_from_the_result_event(self):
        r = adapters.Claude().parse(lines(start("a", 10, 0, 30), delta(70), RESULT), "", 0)
        self.assertIsNone(r.error)
        u = r.usage[0]
        self.assertEqual((u["model"], u["input"], u["output"], u["cache_read"]), ("claude-x", 10, 70, 200000))
        self.assertEqual((u["cache_write_5m"], u["cache_write_1h"], u["thinking"]), (10, 20, 5))
        self.assertFalse(r.partial)

    def test_long_share_is_weighted_by_prompt_size(self):
        r = adapters.Claude().parse(lines(start("a", 50000, 0, 0), start("b", 150000, 0, 0), RESULT), "", 0)
        self.assertAlmostEqual(r.usage[0]["long_share"], 0.75)

    def test_killed_run_still_reports_the_tokens_spent(self):
        r = adapters.Claude().parse(lines(start("a", 10, 5, 30), delta(40), start("b", 1, 2, 3)) + '\n{"trunc', "", 137)
        u = r.usage[0]
        self.assertEqual((u["input"], u["output"], u["cache_read"], u["cache_write_1h"]), (11, 41, 7, 33))
        self.assertTrue(r.partial)

    def test_rejected_rate_limit_is_a_quota_stop(self):
        ev = {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": 1797471000}}
        res = {"type": "result", "is_error": True, "api_error_status": 429, "result": "limit", "modelUsage": {}}
        r = adapters.Claude().parse(lines(ev, res), "", 1)
        self.assertEqual(r.quota_reset, 1797471000)

    def test_allowed_rate_limit_is_not_a_quota_stop(self):
        ev = {"type": "rate_limit_event", "rate_limit_info": {"status": "allowed_warning", "resetsAt": 1797471000}}
        r = adapters.Claude().parse(lines(ev, RESULT), "", 0)
        self.assertIsNone(r.quota_reset)

    def test_429_without_reset_time_is_still_a_quota_stop(self):
        res = {"type": "result", "is_error": True, "api_error_status": 429, "result": "limit", "modelUsage": {}}
        self.assertEqual(adapters.Claude().parse(lines(res), "", 1).quota_reset, 0)

    def test_weekly_usage_is_read(self):
        ev = {"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "unifiedWindows": {
            "seven_day": {"utilization": 0.57}}}}
        self.assertEqual(adapters.Claude().parse(lines(ev, RESULT), "", 0).weekly, 0.57)

    def test_no_output_is_an_error(self):
        r = adapters.Claude().parse("", "docker: boom", 125)
        self.assertIn("boom", r.error)


class AgyParseTest(unittest.TestCase):
    def test_usage_and_model(self):
        out = json.dumps({"status": "SUCCESS", "response": "ok", "usage": {
            "input_tokens": 100, "output_tokens": 20, "thinking_tokens": 5, "cache_read_tokens": 40, "total_tokens": 165}})
        r = adapters.Agy().parse(out, "", 0, model="gemini-4-hydrogen-medium")
        u = r.usage[0]
        self.assertEqual(u["model"], "gemini-4-hydrogen-medium")
        # la reflexion est facturee comme de la sortie
        self.assertEqual((u["input"], u["output"], u["cache_read"], u["thinking"]), (100, 25, 40, 5))
        self.assertIsNone(r.error)

    def test_stream_json_result_is_nested(self):
        out = lines({"event": "init", "init": {"tools": []}}, {"event": "result", "result": {
            "status": "SUCCESS", "usage": {"input_tokens": 100, "output_tokens": 20}}})
        r = adapters.Agy().parse(out, "", 0, model="g")
        self.assertEqual((r.usage[0]["input"], r.usage[0]["output"], r.error), (100, 20, None))

    def test_quota_message_gives_reset_delay(self):
        err = "error: Individual quota reached. Resets in 1h8m39s.\nRESOURCE_EXHAUSTED (code 429)"
        r = adapters.Agy().parse("", err, 1, model="g", now=1000)
        self.assertEqual(r.quota_reset, 1000 + 3600 + 8 * 60 + 39)

    def test_auth_failure_is_an_error(self):
        out = json.dumps({"status": "ERROR", "error": "authentication failed or timed out", "usage": {}})
        r = adapters.Agy().parse(out, "", 1, model="g")
        self.assertIn("authentication", r.error)


class ClaudeCredentialsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.creds = self.root / "creds.json"

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, lifetime):
        self.creds.write_text(json.dumps({"claudeAiOauth": {
            "accessToken": "A", "refreshToken": "R", "expiresAt": (time.time() + lifetime) * 1000}}))

    def prepare(self, **kw):
        adapter = adapters.Claude(self.creds)
        return adapter.prepare_home(self.root / "home", self.root / "auth", **kw)

    def test_copy_has_no_refresh_token_and_original_is_untouched(self):
        self.write(7200)
        env, mounts = self.prepare(timeout=2700)
        copy = json.loads((self.root / "home" / ".claude" / ".credentials.json").read_text())
        self.assertEqual((copy["claudeAiOauth"]["accessToken"], "refreshToken" in copy["claudeAiOauth"]), ("A", False))
        self.assertEqual((env, mounts), ({}, []))
        self.assertIn("refreshToken", self.creds.read_text())

    def test_token_too_close_to_expiry_pauses_instead_of_failing(self):
        self.write(600)
        with self.assertRaises(adapters.Unavailable):
            self.prepare(timeout=2700)

    def test_long_lived_token_is_preferred(self):
        (self.root / "auth").mkdir()
        (self.root / "auth" / "claude_token").write_text("LONG\n")
        env, mounts = self.prepare(timeout=2700)
        self.assertEqual(env, {"CLAUDE_CODE_OAUTH_TOKEN": "LONG"})
        self.assertFalse((self.root / "home" / ".claude" / ".credentials.json").exists())


if __name__ == "__main__":
    unittest.main()
