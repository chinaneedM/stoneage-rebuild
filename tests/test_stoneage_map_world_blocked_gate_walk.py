from unittest import TestCase

from tools.stoneage_map_world_blocked_gate_walk import (
    FAILED, LANDING, RESET, actual_origins, validate_reset,
)


class BlockedGateTests(TestCase):
    def setUp(self):
        self.attempts = [dict(origin=list(point), origin_save=f"save-{i}", target_floor=floor,
                              status="DIRECTED_FRONTIER_EXHAUSTED")
                         for i, (point, floor) in enumerate(FAILED.items())]

    def test_distinct_landings_across_waves(self):
        actual = actual_origins(self.attempts[::-1])
        self.assertEqual(len(actual), 7)
        self.assertEqual({p for p in actual if p[0] == 20301},
                         {(20301, 18, 6), (20301, 200, 37), (20301, 281, 125)})

    def test_incomplete_or_unrelated_record_cannot_supply_missing_origin(self):
        for drift in (dict(status="SEARCH_BOUND_REACHED"), dict(target_floor=20301), dict(origin=[20301, 200, 41])):
            with self.subTest(drift=drift), self.assertRaises(ValueError):
                actual_origins(self.attempts[:-1] + [{**self.attempts[-1], **drift}])

    def test_slot_collisions_fail(self):
        with self.assertRaises(ValueError):
            actual_origins(self.attempts + [{**self.attempts[0], "origin_save": "different"}])
        self.attempts[1]["origin_save"] = self.attempts[0]["origin_save"]
        with self.assertRaises(ValueError):
            actual_origins(self.attempts)

    def test_return_must_move_to_trigger_before_landing(self):
        # Shape only. Actual collision and movement must pass in the runner.
        commands = [(20301, 200, 38), (20301, 200, 39), RESET]
        validate_reset(LANDING, commands, LANDING)
        for path, end in (([], LANDING), (commands, (20301, 200, 41)), ([RESET], LANDING),
                          (commands[:-1], LANDING), (commands + [RESET], LANDING)):
            with self.subTest(path=path, end=end), self.assertRaises(ValueError):
                validate_reset(LANDING, path, end)

    def test_nearest_search_uses_directed_edges_and_excludes_the_site(self):
        from tools.stoneage_map_world_blocked_gate_walk import closest_standing_cell
        graph = {(0, 0): [(1, 0), (1, 1)], (1, 0): [(2, 0), (1, 1)], (1, 1): [(0, 0)]}
        path, gap, cells = closest_standing_cell((0, 0), (2, 0), graph.__getitem__)
        self.assertEqual((path, gap, cells), ([(1, 0)], 1, 2))

    def test_nearer_cell_can_require_a_longer_walk(self):
        from tools.stoneage_map_world_blocked_gate_walk import closest_standing_cell
        graph = {(1, 1): [(2, 1), (1, 2)], (2, 1): [], (1, 2): [(2, 2)], (2, 2): [(3, 2)], (3, 2): []}
        path, gap, _ = closest_standing_cell((1, 1), (4, 1), graph.__getitem__)
        self.assertEqual((path, gap), ([(1, 2), (2, 2), (3, 2)], 1))

    def test_blocked_origin_never_counts_as_standing_cell(self):
        from tools.stoneage_map_world_blocked_gate_walk import closest_standing_cell
        with self.assertRaises(ValueError):
            closest_standing_cell((0, 0), (1, 0), lambda p: [(1, 0)])
