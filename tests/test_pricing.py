import unittest

from bench3d.pricing import cost

PRICES = {
    "s": {"input": 2, "output": 10, "cache_read": 0.1, "cache_write_5m": 2.5, "cache_write_1h": 4},
    "h": {"input": 0.1, "output": 0.5, "cache_read": 0.01, "cache_write_5m": 0.125, "cache_write_1h": 0.2,
          "long": {"input": 0.5, "output": 2.5, "cache_read": 0.05, "cache_write_5m": 0.625, "cache_write_1h": 1}},
}
M = 1_000_000


class CostTest(unittest.TestCase):
    def test_each_token_kind_has_its_price(self):
        u = [{"model": "s", "input": M, "output": M, "cache_read": M, "cache_write_5m": M, "cache_write_1h": M}]
        self.assertAlmostEqual(cost(u, PRICES), 18.6)

    def test_thinking_is_not_billed_twice(self):
        u = [{"model": "s", "output": M, "thinking": M}]
        self.assertAlmostEqual(cost(u, PRICES), 10)

    def test_long_prompt_share_uses_the_long_tier(self):
        u = [{"model": "h", "input": M, "long_share": 0.5}]
        self.assertAlmostEqual(cost(u, PRICES), 0.3)

    def test_side_models_are_summed(self):
        u = [{"model": "s", "input": M}, {"model": "h", "input": M}]
        self.assertAlmostEqual(cost(u, PRICES), 2.1)

    def test_dated_model_id_matches_by_prefix(self):
        self.assertAlmostEqual(cost([{"model": "s-20261001", "input": M}], PRICES), 2)

    def test_unknown_model_gives_no_cost_rather_than_a_wrong_one(self):
        self.assertIsNone(cost([{"model": "zzz", "input": M}], PRICES))


if __name__ == "__main__":
    unittest.main()
