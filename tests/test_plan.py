import unittest

from bench3d.plan import build_plan

MODELS = {
    "haiku": {"provider": "claude", "model": "h", "effort": "medium"},
    "sonnet": {"provider": "claude", "model": "s", "effort": "medium"},
    "opus": {"provider": "claude", "model": "o", "effort": "medium"},
}


def cfg(**over):
    base = {
        "reps": 2,
        "models": MODELS,
        "task": "a street",
        "roles": {"build": "B", "detail": "D", "finalize": "F"},
        "configs": [
            {"steps": ["haiku"], "group": 1},
            {"steps": ["haiku", "sonnet", "opus"], "group": 1},
            {"steps": ["haiku", "sonnet"], "group": 2},
        ],
    }
    base.update(over)
    return base


class PlanTest(unittest.TestCase):
    def test_shared_prefixes_are_run_once(self):
        stages = build_plan(cfg(), groups=[1])
        self.assertEqual(len(stages), 6)  # (H, H>S, H>S>O) x 2 essais

    def test_group_two_adds_nothing_when_it_is_an_intermediate_step(self):
        self.assertEqual(
            {s.id for s in build_plan(cfg(), groups=[1, 2])},
            {s.id for s in build_plan(cfg(), groups=[1])},
        )

    def test_roles_follow_position(self):
        stages = build_plan(cfg(reps=1), groups=[1])
        self.assertEqual(
            [(s.label, s.role) for s in stages],
            [("haiku", "build"), ("haiku>sonnet", "detail"), ("haiku>sonnet>opus", "finalize")],
        )

    def test_parent_links_and_order(self):
        stages = build_plan(cfg(), groups=[1])
        seen = set()
        for s in stages:
            if s.parent_id:
                self.assertIn(s.parent_id, seen)
            seen.add(s.id)
        # tout l'essai 1 passe avant l'essai 2
        self.assertEqual([s.rep for s in stages], [1, 1, 1, 2, 2, 2])

    def test_changing_the_task_changes_every_id(self):
        a = {s.id for s in build_plan(cfg(), groups=[1])}
        b = {s.id for s in build_plan(cfg(task="a park"), groups=[1])}
        self.assertFalse(a & b)

    def test_changing_a_later_role_keeps_earlier_stages(self):
        a = build_plan(cfg(reps=1), groups=[1])
        b = build_plan(cfg(reps=1, roles={"build": "B", "detail": "D2", "finalize": "F"}), groups=[1])
        self.assertEqual(a[0].id, b[0].id)
        self.assertNotEqual(a[1].id, b[1].id)

    def test_a_configuration_can_choose_its_roles(self):
        chains = [{"steps": ["haiku", "opus"], "group": 1},
                  {"steps": ["haiku", "opus"], "roles": ["layout", "details"], "variant": "B", "group": 1}]
        roles = {"build": "B", "detail": "D", "finalize": "F", "layout": "L", "details": "T"}
        stages = build_plan(cfg(reps=1, configs=chains, roles=roles), groups=[1])
        self.assertEqual([(s.label, s.role) for s in stages],
                         [("haiku", "build"), ("haiku (B)", "layout"),
                          ("haiku>opus", "detail"), ("haiku>opus (B)", "details")])
        self.assertEqual(stages[3].parent_id, stages[1].id)

    def test_unknown_model_is_rejected(self):
        with self.assertRaises(ValueError):
            build_plan(cfg(configs=[{"steps": ["nope"], "group": 1}]), groups=[1])


if __name__ == "__main__":
    unittest.main()
