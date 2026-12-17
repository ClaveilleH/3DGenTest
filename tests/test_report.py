import base64
import json
import re
import tempfile
import unittest
from pathlib import Path

from bench3d import judge, report
from bench3d.ledger import Ledger
from bench3d.plan import Stage

PRICES = {"m": {"input": 1, "output": 10, "cache_read": 0.1, "cache_write_1h": 2}}


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.ledger = Ledger(self.root / "ledger.db")
        self.stages = [Stage("a1", None, 1, "haiku", "build", "haiku"),
                       Stage("a2", None, 2, "haiku", "build", "haiku"),
                       Stage("b1", "a1", 1, "opus", "detail", "haiku>opus"),
                       Stage("l1", None, 1, "haiku", "layout", "haiku (B)")]
        for stage, score, tokens in zip(self.stages, (0.5, 0.7, 0.9, 0.4), (1, 1, 4, 1)):
            work = self.root / stage.id / "render" / "thumb"
            work.mkdir(parents=True)
            (work / "1_start.jpg").write_bytes(b"jpg-" + stage.id.encode())
            n = self.ledger.start(stage, "claude")
            self.ledger.finish(n, "done", duration=60, previews=2, dir=str(self.root / stage.id),
                               usage=[{"model": "m", "input": tokens * 100000, "output": 100000}],
                               stats={"score": {"total": score, "layout": score, "detail": score, "game": 1,
                                                "failed": ["bin_01:round_"]}, "triangles": 10})

    def tearDown(self):
        self.ledger.close()
        self.tmp.cleanup()

    def data(self, verdicts=None):
        return report.collect(self.ledger, PRICES, self.stages, verdicts or {})

    def test_marginal_gain_of_each_extra_step(self):
        step = next(s for s in self.data()["steps"] if s["label"] == "haiku>opus")
        self.assertAlmostEqual(step["score_gain"], 0.4)
        self.assertAlmostEqual(step["added_cost"], 1.4)

    def test_best_of_two_costs_both_and_keeps_the_best_score(self):
        best = next(b for b in self.data()["best_of"] if b["label"] == "haiku")
        self.assertAlmostEqual(best["score"], 0.7)
        self.assertAlmostEqual(best["cost"], 2.2)

    def test_token_breakdown_per_configuration(self):
        row = next(t for t in self.data()["tokens"] if t["label"] == "haiku>opus")
        self.assertEqual((row["input"], row["output"]), (500000, 200000))

    def test_gallery_is_blind_and_skips_layout_only_scenes(self):
        data = self.data()
        self.assertEqual(len(data["scenes"]), 3)
        page = report.render(data)
        visible = re.sub(r'<script type="application/octet-stream" id="secret">.*?</script>', "", page, flags=re.S)
        self.assertNotIn("haiku", visible.lower())
        self.assertNotIn("opus", visible.lower())
        secret = re.search(r'id="secret">(.*?)</script>', page, re.S).group(1)
        self.assertIn("haiku>opus", base64.b64decode(secret).decode())

    def test_page_is_a_single_file(self):
        page = report.render(self.data())
        self.assertIn("data:image/jpeg;base64,", page)
        self.assertNotRegex(page, r'(src|href)="https?://')

    def test_judge_verdicts_are_attached_to_their_scene(self):
        data = self.data({"b1": {"resemblance": 8, "finish": 7, "comment": "ok"}})
        self.assertEqual(sum(1 for s in data["scenes"] if s["judge"]), 1)


class JudgeTest(unittest.TestCase):
    def test_passes_are_averaged_and_garbage_ignored(self):
        codes = {"S01": "a", "S02": "b"}
        passes = [json.dumps({"S01": {"resemblance": 4, "finish": 6, "comment": "x"}, "S99": {"resemblance": 1}}),
                  json.dumps({"S01": {"resemblance": 6, "finish": 8}, "S02": {"resemblance": "?"}}), "not json"]
        self.assertEqual(judge.merge(passes, codes), {"a": {"resemblance": 5, "finish": 7, "comment": "x"}})


if __name__ == "__main__":
    unittest.main()
