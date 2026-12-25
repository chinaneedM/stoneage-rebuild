"""Keep controlled arrivals separate from village station interactions."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_hometown as home
from tools import stoneage_quest_request_crossing as crossing


class SmallGrid:
    def __init__(self, free):
        self.cells = set(free)

    def free(self, xy):
        return xy in self.cells


class HometownTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = home.source_scope()
        cls.rows, cls.edges, cls.selected, cls.blocked = home._inputs()

    def test_approaches_stop_at_field(self):
        a, b = self.doc["approaches"]
        self.assertEqual((a["start"], a["placements"], a["landing"], a["steps"]),
                         ([1006, 15, 22], [4054, 861], [100, 706, 488], 74))
        self.assertEqual((b["start"], b["placements"], b["landing"], b["steps"]),
                         ([2006, 20, 16], [4184, 870], [100, 79, 614], 35))
        self.assertFalse(a["reached_station"] or b["reached_station"])
        self.assertNotEqual(a["walk_sha256"], b["walk_sha256"])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_no_chaining_an_immediate_reverse_trigger(self):
        for start, exit_id in home.REFS:
            arrival = self.selected[start].destination
            self.assertIn(arrival, self.blocked)
            self.assertEqual(self.selected[start-1].source, arrival)
            self.assertEqual(self.selected[start-1].destination, self.selected[start].source)
            self.assertNotIn(self.selected[exit_id].destination, self.blocked)
        self.assertEqual(len(home.CENTERS), 6)
        self.assertEqual(sum(map(len, home.CENTERS.values())), 14)
        self.assertTrue(all(p in self.blocked for group in home.CENTERS.values() for p in group))

    def test_directional_bound(self):
        r = self.doc["summary"]
        self.assertEqual((r["birth_region"], r["station_region"]), (143602, 81067))
        self.assertEqual((r["outbound_sources"], r["excluded_sources"]), (57, 15))
        self.assertEqual((r["floor_upper_bound"], r["distinct_landings"], r["landing_on_blocked_cell"]),
                         (226, 44, 11))
        self.assertEqual((r["neighbor"], r["to_neighbor_only"]), ([100, 472, 298], [280, 480]))
        self.assertFalse(r["conditional_service_included"])

    def test_occupied_bridge_does_not_join_two_components(self):
        grid = SmallGrid([(x, 1) for x in (0, 1, 3, 4)] + [(2, 0)])
        self.assertEqual(home._fill(grid, (0, 1)), {(0, 1), (1, 1)})
        self.assertEqual(home._fill(grid, (4, 1)), {(4, 1), (3, 1)})
        with self.assertRaisesRegex(ValueError, "blocked"):
            home._fill(grid, (2, 1))
        grid.cells.add((2, 1))
        self.assertEqual(home._fill(grid, (0, 1)), grid.cells)

    def test_cannot_turn_a_marked_coordinate_into_a_destination(self):
        fake = crossing.source_scope()
        fake["destination"] = fake["parameters"]["hash_prefixed_coordinates"]
        with self.assertRaisesRegex(ValueError, "crossing"):
            home._collect(self.doc["measurements"], fake, self.selected)

    def test_no_interchangeable_path_or_component_evidence(self):
        for key in ("approaches", "cut"):
            sample = deepcopy(self.doc["measurements"])
            sample[key].reverse()
            with self.assertRaisesRegex(ValueError, "drift"):
                home._collect(sample, crossing.source_scope(), self.selected)
