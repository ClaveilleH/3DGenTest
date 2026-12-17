import tempfile
import unittest
from pathlib import Path

from bench3d.ledger import Ledger
from bench3d.plan import Stage
from bench3d.runner import Outcome, Runner

A = Stage("a", None, 1, "haiku", "build", "haiku")
B = Stage("b", "a", 1, "sonnet", "detail", "haiku>sonnet")
G = Stage("g", None, 1, "gemini", "build", "gemini")
PROVIDERS = {"haiku": "claude", "sonnet": "claude", "gemini": "agy"}


class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(Path(self.tmp.name) / "l.db")
        self.clock = 1000.0
        self.calls = []
        self.script = {}

    def tearDown(self):
        self.ledger.close()
        self.tmp.cleanup()

    def execute(self, stage, parent):
        self.calls.append((stage.id, self.clock))
        queue = self.script.get(stage.id)
        action = queue.pop(0) if queue else Outcome("done")
        return action() if callable(action) else action

    def sleep(self, seconds):
        self.clock += seconds

    def runner(self, stages):
        return Runner(stages, PROVIDERS, self.ledger, self.execute, now=lambda: self.clock, sleep=self.sleep,
                      notify=lambda *a: None)

    def order(self):
        return [c[0] for c in self.calls]

    def test_child_runs_after_parent_and_receives_it(self):
        seen = []
        real = self.execute
        self.execute = lambda s, p: (seen.append((s.id, p and p["stage_id"])), real(s, p))[1]
        self.runner([A, B]).run()
        self.assertEqual(seen, [("a", None), ("b", "a")])

    def test_resume_skips_what_is_done(self):
        self.runner([A]).run()
        self.runner([A, B]).run()
        self.assertEqual(self.order(), ["a", "b"])

    def test_child_of_a_failed_stage_is_not_run(self):
        self.script["a"] = [Outcome("failed")]
        self.runner([A, B]).run()
        self.assertEqual(self.order(), ["a"])

    def test_other_provider_continues_while_one_waits_for_quota(self):
        self.script["a"] = [Outcome("quota", quota_reset=5000.0)]
        self.runner([A, B, G]).run()
        self.assertEqual(self.order(), ["a", "g", "a", "b"])
        self.assertGreaterEqual(self.calls[2][1], 5000)

    def test_unknown_reset_time_waits_a_quarter_hour(self):
        self.script["a"] = [Outcome("quota", quota_reset=0)]
        self.runner([A]).run()
        self.assertGreaterEqual(self.calls[1][1], 1900)

    def test_weekly_cap_stops_that_provider_only(self):
        self.script["a"] = [Outcome("done", weekly=0.93)]
        runner = self.runner([A, B, G])
        runner.max_weekly = 0.92
        runner.run()
        self.assertEqual(self.order(), ["a", "g"])

    def test_stop_marks_the_current_stage_interrupted_and_keeps_its_tokens(self):
        runner = self.runner([A, B])

        def stop():
            runner.stop()
            return Outcome("done", {"usage": [{"model": "m", "input": 7}]})

        self.script["a"] = [stop]
        runner.run()
        self.assertEqual(self.order(), ["a"])
        attempt = self.ledger.attempts("a")[0]
        self.assertEqual((attempt["status"], attempt["usage"]), ("interrupted", [{"model": "m", "input": 7}]))

    def test_stop_while_waiting_for_quota_returns(self):
        self.script["a"] = [Outcome("quota", quota_reset=10**9)]
        runner = self.runner([A])
        runner.sleep = lambda s: runner.stop()
        runner.run()
        self.assertEqual(self.order(), ["a"])

    def test_a_crash_is_an_error_retried_three_times(self):
        def boom():
            raise RuntimeError("docker")

        self.script["a"] = [boom, boom, boom, boom]
        self.runner([A]).run()
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(self.ledger.attempts("a")[0]["error"], "docker")


if __name__ == "__main__":
    unittest.main()
