import unittest

from tools.stoneage_map_world_10202_counter_audit import accepted, category, check


class CounterAudit(unittest.TestCase):
    def test_full_walk_and_missing_coverage(self):
        result = accepted()
        check(result)
        scope = result["placement_scope"]
        counts = {k: len(v) for k, v in scope["groups"].items()}
        self.assertEqual(counts, dict(excluded_custom=3, repeated_cell=4, non_point=3,
                                      single_matching_shop_seed=150, outside_maps=9,
                                      no_initial_placements_on_floor=22))
        self.assertEqual(len(scope["floors_without_placements"]), 11)
        self.assertEqual(result["stock_source"], "INDEX_ONLY")
        self.assertEqual((result["control"]["steps"], result["control"]["checkpoints"]), (68, 4))

    def test_region_and_repeated_cells_never_imply_unique_placement(self):
        point = (1, 2, 1, 2)
        for location in ((1, 2), (1, 2, 3, 4)):
            self.assertEqual(category(1, location, False, {1}, {1}, 1), "non_point")
        self.assertEqual(category(1, point, True, {1}, {1}, 1), "repeated_cell")
        self.assertEqual(category(1, point, False, {}, {}, 0), "outside_maps")
        self.assertEqual(category(1, point, False, {1}, {}, 0), "no_initial_placements_on_floor")
        for count in (0, 2):
            self.assertEqual(category(1, point, False, {1}, {1}, count), "no_unique_shop_seed")
        self.assertEqual(category(1, point, False, {1}, {1}, 1), "single_matching_shop_seed")

    def test_occupancy_is_not_an_offer(self):
        for index, key, value in (
                (0, "offers_by_direction", [0]*8), (0, "counter_visible", False),
                (1, "counter_visible", True), (4, "has_2422_detail", True),
                (7, "live", [[2643, "ItemShop"]]), (9, "inventory_count", 1),
                (3, "level", 30), (2, "live", []), (10, "birth", 3)):
            with self.subTest(index=index, key=key):
                result = accepted()
                result["observations"][index][key] = value
                with self.assertRaises(ValueError):
                    check(result)

    def test_lost_row_or_wider_claim_is_rejected(self):
        for key in ("purchase_attempted", "gates_activated", "new_active_edges", "original_ui_verified"):
            altered = accepted()
            altered[key] = True
            with self.assertRaises(ValueError):
                check(altered)
        altered = accepted()
        altered["placement_scope"]["groups"]["outside_maps"][0] = 134
        with self.assertRaises(ValueError):
            check(altered)
