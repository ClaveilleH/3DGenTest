import tempfile
import unittest
from pathlib import Path

from bench3d.ledger import Ledger
from bench3d.plan import Stage

STAGE = Stage("abc", None, 1, "haiku", "build", "haiku")


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(Path(self.tmp.name) / "l.db")

    def tearDown(self):
        self.ledger.close()
        self.tmp.cleanup()

    def attempt(self, status, **fields):
        n = self.ledger.start(STAGE, "claude")
        self.ledger.finish(n, status, **fields)
        return n

    def test_new_stage_is_pending(self):
        self.assertEqual(self.ledger.state("abc"), "pending")

    def test_done_and_failed_are_final(self):
        self.attempt("failed")
        self.assertEqual(self.ledger.state("abc"), "failed")
        self.attempt("done")
        self.assertEqual(self.ledger.state("abc"), "done")

    def test_interrupted_and_quota_stay_pending(self):
        for status in ("interrupted", "quota", "interrupted", "quota"):
            self.attempt(status)
        self.assertEqual(self.ledger.state("abc"), "pending")

    def test_three_errors_block_the_stage(self):
        for _ in range(2):
            self.attempt("error")
        self.assertEqual(self.ledger.state("abc"), "pending")
        self.attempt("error")
        self.assertEqual(self.ledger.state("abc"), "blocked")

    def test_attempt_left_running_by_a_crash_is_recovered(self):
        self.ledger.start(STAGE, "claude")
        self.ledger.recover()
        self.assertEqual([a["status"] for a in self.ledger.attempts("abc")], ["interrupted"])

    def test_fields_round_trip(self):
        self.attempt("done", duration=3.5, previews=2, usage=[{"model": "m", "input": 1}], dir="d")
        a = self.ledger.done_attempt("abc")
        self.assertEqual((a["duration"], a["previews"], a["usage"], a["dir"]), (3.5, 2, [{"model": "m", "input": 1}], "d"))

    def test_retry_forgets_failures_but_keeps_their_cost(self):
        self.attempt("failed", usage=[{"model": "m", "input": 1}])
        self.ledger.retry()
        self.assertEqual(self.ledger.state("abc"), "pending")
        self.assertEqual(len(self.ledger.attempts("abc")), 1)

    def test_rating_is_replaced_not_duplicated(self):
        self.ledger.rate("abc", 1, 2)
        self.ledger.rate("abc", 4, 5)
        self.assertEqual(self.ledger.ratings(), {"abc": (4, 5)})

    def test_rating_outside_one_to_five_is_refused(self):
        with self.assertRaises(ValueError):
            self.ledger.rate("abc", 0, 3)


if __name__ == "__main__":
    unittest.main()
