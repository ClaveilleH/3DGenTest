import unittest

from bench3d import brief

LAMP = brief.Item("lamp_01", "detail", at=(0, 4.5), size=(None, None, 4.0), base=0.15, parts={"pole": 1, "head": 1})


def obj(lo, hi, parent=None, kind="MESH", mesh="m", color=None, text=None):
    return {"min": list(lo), "max": list(hi), "parent": parent, "type": kind, "mesh": mesh, "color": color, "text": text}


def lamp(name="lamp_01", x=0.0, height=4.0, base=0.15, mesh="pole"):
    return {
        name: {"min": None, "max": None, "parent": None, "type": "EMPTY", "mesh": None, "color": None, "text": None},
        f"{name}_pole": obj((x - 0.1, 4.4, base), (x + 0.1, 4.6, base + height - 0.3), name, mesh=mesh),
        f"{name}_head": obj((x - 0.2, 4.3, base + height - 0.3), (x + 0.2, 4.7, base + height), name, mesh="head"),
    }


class ItemTest(unittest.TestCase):
    def checks(self, dump, item=LAMP):
        return brief.check_item(item, dump)

    def test_exact_object_passes_everything(self):
        self.assertEqual(self.checks(lamp()), {"position": True, "size": True, "base": True, "parts": True})

    def test_missing_object_fails_everything(self):
        self.assertFalse(any(self.checks({}).values()))

    def test_each_defect_fails_its_own_check(self):
        self.assertEqual(self.checks(lamp(x=1.0))["position"], False)
        self.assertEqual(self.checks(lamp(height=5.0))["size"], False)
        self.assertEqual(self.checks(lamp(base=0.6))["base"], False)
        dump = lamp()
        del dump["lamp_01_head"]
        self.assertEqual(self.checks(dump)["parts"], False)

    def test_empty_named_like_an_object_is_not_an_object(self):
        self.assertFalse(self.checks({"lamp_01": lamp()["lamp_01"]})["position"])

    def test_parts_are_counted_by_name_even_with_blender_suffixes(self):
        item = brief.Item("car_01", "detail", at=(0, 0), parts={"wheel": 2})
        dump = {"car_01": obj((-1, -1, 0), (1, 1, 1)),
                "car_01_wheel_1": obj((0, 0, 0), (0.1, 0.1, 0.1), "car_01"),
                "car_01_wheel.001": obj((0, 0, 0), (0.1, 0.1, 0.1), "car_01")}
        self.assertTrue(self.checks(dump, item)["parts"])

    def test_sub_pieces_of_a_part_are_not_counted_as_parts(self):
        item = brief.Item("car_01", "detail", at=(0, 0), parts={"wheel": 1})
        dump = {"car_01": obj((-1, -1, 0), (1, 1, 1)),
                "car_01_wheel_1": obj((0, 0, 0), (0.1, 0.1, 0.1), "car_01"),
                "car_01_wheel_1_hub": obj((0, 0, 0), (0.1, 0.1, 0.1), "car_01_wheel_1")}
        self.assertTrue(self.checks(dump, item)["parts"])

    def test_body_part_gives_size_and_colour_of_a_building(self):
        item = brief.Item("building_N1", "layout", at=(0, 10), size=(12, 6, 10), base=0, body="body", color=(0.5, 0.2, 0.1))
        dump = {"building_N1_body": obj((-6, 7, 0), (6, 13, 10), color=[0.52, 0.2, 0.1]),
                "building_N1_awning": obj((-2, 5, 3), (2, 7, 3.5))}
        self.assertEqual(self.checks(dump, item), {"position": True, "size": True, "base": True, "color": True})

    def test_window_grid_and_sign_text(self):
        item = brief.Item("b", "layout", at=(0, 10), windows=[(-2, 5), (2, 5)], sign="BOULANGERIE")
        dump = {"b_window_1": obj((-2.6, 6.9, 4.2), (-1.4, 7, 5.8)),
                "b_window_2": obj((1.4, 6.9, 4.2), (2.6, 7, 5.8)),
                "b_sign_text": obj((-2, 6.8, 3), (2, 7, 3.5), kind="FONT", text="BOULANGERIE")}
        got = self.checks(dump, item)
        self.assertEqual((got["windows"], got["sign"]), (True, True))
        dump["b_window_2"] = obj((3.4, 6.9, 4.2), (4.6, 7, 5.8))
        dump["b_sign_text"]["text"] = "BOUCHERIE"
        got = self.checks(dump, item)
        self.assertEqual((got["windows"], got["sign"]), (False, False))


class PlacedTest(unittest.TestCase):
    ITEM = brief.Item("car_01", "detail", at=None, placed={"wheel": [((0, 0, 0.3), (0.6, None, 0.6)),
                                                                    ((2, 0, 0.3), (0.6, None, 0.6))]},
                      round=("wheel",))

    def wheel(self, n, x, size=0.6, verts=64):
        data = obj((x - size / 2, -0.1, 0.3 - size / 2), (x + size / 2, 0.1, 0.3 + size / 2), "car_01")
        data["verts"] = verts
        return {f"car_01_wheel_{n}": data}

    def test_each_expected_place_is_worth_its_share(self):
        got = brief.check_item(self.ITEM, {**self.wheel(1, 0), **self.wheel(2, 2.5)})
        self.assertEqual(got, {"place_wheel": 0.5, "round_wheel": 1})

    def test_wrong_size_does_not_count(self):
        got = brief.check_item(self.ITEM, {**self.wheel(1, 0, size=0.9), **self.wheel(2, 2)})
        self.assertEqual(got["place_wheel"], 0.5)

    def test_a_square_wheel_is_not_round(self):
        got = brief.check_item(self.ITEM, {**self.wheel(1, 0, verts=8), **self.wheel(2, 2, verts=8)})
        self.assertEqual(got["round_wheel"], 0)

    def test_one_object_cannot_fill_two_places(self):
        item = brief.Item("car_01", "detail", at=None, placed={"wheel": [((0, 0, 0.3), None)] * 2})
        self.assertEqual(brief.check_item(item, self.wheel(1, 0))["place_wheel"], 0.5)

    def test_close_places_take_the_nearest_object(self):
        item = brief.Item("b", "detail", at=None, placed={"spoke": [((0, 0, 0), None), ((0.07, 0, 0), None)]})
        dump = {"b_spoke_1": obj((0.06, -0.01, -0.01), (0.08, 0.01, 0.01)),
                "b_spoke_2": obj((-0.01, -0.01, -0.01), (0.01, 0.01, 0.01))}
        self.assertEqual(brief.check_item(item, dump)["place_spoke"], 1)

    def test_a_round_item_may_carry_small_flat_parts(self):
        item = brief.Item("bin_01", "detail", at=None, round=("",))
        body = obj((0, 0, 0), (0.5, 0.5, 1))
        body["verts"] = 64
        handle = obj((0, 0, 1), (0.1, 0.1, 1.05), "bin_01", mesh="h")
        handle["verts"] = 8
        dump = {"bin_01": body, "bin_01_lid_1": handle}
        self.assertEqual(brief.check_item(item, dump)["round_"], 1)

    def test_every_placed_part_is_described(self):
        text = brief.text()
        for word in ("_frame_", "_sill_", "_baluster_", "_spoke_", "every 30", "24 vertices"):
            self.assertIn(word, text)


class GameTest(unittest.TestCase):
    def test_budgets(self):
        good = {"triangles": 1000, "materials": 10, "glb_bytes": 1000, "objects": {}}
        self.assertTrue(all(brief.check_game(good)[k] for k in ("triangles", "materials", "export")))
        bad = {"triangles": 10**7, "materials": 100, "glb_bytes": None, "objects": {}}
        self.assertFalse(any(brief.check_game(bad)[k] for k in ("triangles", "materials", "export")))

    def test_repeated_objects_must_share_their_meshes(self):
        key = "instancing_lamp"
        shared = {**lamp("lamp_01"), **lamp("lamp_02", x=2)}
        copied = {**lamp("lamp_01"), **lamp("lamp_02", x=2, mesh="pole.001")}
        self.assertTrue(brief.check_game({"objects": shared})[key])
        self.assertFalse(brief.check_game({"objects": copied})[key])
        self.assertFalse(brief.check_game({"objects": {}})[key])


class ScoreTest(unittest.TestCase):
    def test_empty_scene_scores_zero(self):
        score = brief.score({"triangles": 0, "materials": 0, "glb_bytes": None, "objects": {}})
        self.assertEqual((score["layout"], score["detail"], score["total"]), (0, 0, 0))

    def test_every_item_is_described_in_the_text(self):
        text = brief.text()
        for item in brief.ITEMS:
            self.assertIn(item.name, text)
        self.assertIn("Part A", text)
        self.assertIn("Part B", text)


if __name__ == "__main__":
    unittest.main()


class CoherenceTest(unittest.TestCase):
    def item(self, name):
        return next(i for i in brief.ITEMS if i.name == name)

    def test_instances_must_be_linked_duplicates(self):
        self.assertIn("no collection instances", brief.text())

    def test_stairs_lead_to_a_raised_door(self):
        self.assertIn("door sill at z = 0.6", self.item("building_S4").note)

    def test_nothing_on_the_north_sidewalk_blocks_a_door(self):
        doors = [-24 + 12 * i + 4 for i in range(5)]
        bike = self.item("bicycle_01")
        for door in doors:
            self.assertGreaterEqual(abs(bike.at[0] - door), bike.size[0] / 2 + 0.6)
