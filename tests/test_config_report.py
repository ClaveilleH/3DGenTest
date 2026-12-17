import tempfile
import unittest
from pathlib import Path

from bench3d import config, gallery
from bench3d.ledger import Ledger
from bench3d.plan import Stage, build_plan

ROOT = Path(__file__).parent.parent


class ConfigTest(unittest.TestCase):
    def test_shipped_campaigns(self):
        cfg = config.load(ROOT / "bench.toml")
        self.assertEqual(len(build_plan(cfg, [1])), 18)  # (6 étapes A + 3 étapes B) x 2 essais
        self.assertEqual(len(build_plan(cfg, [1, 2])), 26)  # + S>S, S>O, H>O et H>O (B)
        self.assertIn("at most 45 minutes", cfg["task"])

    def test_the_document_for_review_is_what_models_receive(self):
        cfg = config.load(ROOT / "bench.toml")
        self.assertEqual((ROOT / "docs" / "cahier-des-charges.md").read_text().strip(), cfg["task"])

    def test_every_model_has_a_price(self):
        from bench3d.pricing import cost
        for name in ("bench.toml", "smoke.toml"):
            cfg = config.load(ROOT / name)
            for model in cfg["models"].values():
                self.assertIsNotNone(cost([{"model": model["model"]}], cfg["prices"]), model)


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(Path(self.tmp.name) / "l.db")
        prices = {"m": {"input": 1}}
        self.prices = prices
        first = Stage("aaa", None, 1, "haiku", "build", "haiku")
        second = Stage("bbb", "aaa", 1, "sonnet", "detail", "haiku>sonnet")
        for stage, status, tokens, duration in ((first, "interrupted", 5, 1), (first, "done", 10, 60),
                                                (second, "done", 20, 30)):
            n = self.ledger.start(stage, "claude")
            self.ledger.finish(n, status, usage=[{"model": "m", "input": tokens * 100000}], duration=duration,
                               previews=2, dir=self.tmp.name)

    def tearDown(self):
        self.ledger.close()
        self.tmp.cleanup()

    def test_chain_totals_include_earlier_steps(self):
        self.ledger.rate("bbb", 4, 3)
        rows = {r["label"]: r for r in gallery.results(self.ledger, self.prices)}
        chain = rows["haiku>sonnet"]
        self.assertAlmostEqual(chain["cost"], 3.0)
        self.assertEqual((chain["duration"], chain["tokens"], chain["previews"]), (90, 3_000_000, 4))
        self.assertEqual((chain["resemblance"], chain["finish"], chain["rated"]), (4, 3, 1))
        self.assertIsNone(rows["haiku"]["resemblance"])
        self.assertAlmostEqual(rows["haiku"]["wasted"], 0.5)

    def test_failures_count_against_the_configuration_and_its_chains(self):
        stages = [Stage("ccc", None, 2, "haiku", "build", "haiku"),
                  Stage("ddd", "ccc", 2, "sonnet", "detail", "haiku>sonnet"),
                  Stage("aaa", None, 1, "haiku", "build", "haiku"),
                  Stage("bbb", "aaa", 1, "sonnet", "detail", "haiku>sonnet")]
        n = self.ledger.start(stages[0], "claude")
        self.ledger.finish(n, "failed", usage=[{"model": "m", "input": 400000}])
        rows = {r["label"]: r for r in gallery.results(self.ledger, self.prices, stages)}
        self.assertEqual((rows["haiku"]["success"], rows["haiku"]["finished"]), (1, 2))
        self.assertEqual((rows["haiku>sonnet"]["success"], rows["haiku>sonnet"]["finished"]), (1, 2))
        self.assertAlmostEqual(rows["haiku"]["failed_cost"], 0.4)
        self.assertAlmostEqual(rows["haiku"]["wasted"], 0.5)

    def test_configuration_that_only_fails_is_listed(self):
        stage = Stage("eee", None, 1, "opus", "build", "opus")
        self.ledger.finish(self.ledger.start(stage, "claude"), "failed")
        rows = {r["label"]: r for r in gallery.results(self.ledger, self.prices, [stage])}
        self.assertEqual((rows["opus"]["success"], rows["opus"]["finished"], rows["opus"]["cost"]), (0, 1, None))

    def test_scores_are_averaged_and_the_cheapest_best_are_starred(self):
        for stage_id, label, tokens, total in (("x1", "cheap", 1, 0.5), ("x2", "dear", 9, 0.4), ("x3", "best", 5, 0.9)):
            n = self.ledger.start(Stage(stage_id, None, 1, "haiku", "build", label), "claude")
            self.ledger.finish(n, "done", usage=[{"model": "m", "input": tokens * 100000}], duration=1,
                               stats={"score": {"total": total, "layout": total, "detail": 0, "game": 1},
                                      "retained": 0.8}, dir=self.tmp.name)
        rows = {r["label"]: r for r in gallery.results(self.ledger, self.prices)}
        self.assertEqual((rows["best"]["total"], rows["best"]["retained"]), (0.9, 0.8))
        self.assertEqual([rows[k]["efficient"] for k in ("cheap", "best", "dear")], [True, True, False])

    def test_layout_only_scenes_are_neither_rated_nor_starred(self):
        n = self.ledger.start(Stage("lay", None, 1, "haiku", "layout", "haiku (B)"), "claude")
        self.ledger.finish(n, "done", usage=[{"model": "m", "input": 1}], duration=1, dir=self.tmp.name,
                           stats={"score": {"total": 0.5, "layout": 1, "detail": 0, "game": 0}})
        self.ledger.rate("aaa", 1, 1)
        self.ledger.rate("bbb", 1, 1)
        self.assertIn("Tout est noté", gallery.rating_page(self.ledger))
        rows = {r["label"]: r for r in gallery.results(self.ledger, self.prices)}
        self.assertFalse(rows["haiku (B)"]["efficient"])

    def test_rating_page_hides_who_made_the_scene(self):
        page = gallery.rating_page(self.ledger)
        for secret in ("haiku", "sonnet", "claude"):
            self.assertNotIn(secret, page.lower())
        self.assertIn("2 à noter", page)

    def test_rated_scenes_are_not_shown_again(self):
        self.ledger.rate("aaa", 1, 1)
        self.ledger.rate("bbb", 1, 1)
        self.assertIn("Tout est noté", gallery.rating_page(self.ledger))


if __name__ == "__main__":
    unittest.main()
