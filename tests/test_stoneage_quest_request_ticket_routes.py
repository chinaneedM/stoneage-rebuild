from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_ticket_routes as routes


class EmptyGrid(routes.home.path._Grid):
    def __init__(self):
        self.bounds = (0, 0, 4, 4)
        self.stride = 5
        self.cache = bytearray(25)
        self.blocked = set()

    def point(self, point):
        return all(0 <= n < 5 for n in point)


class TicketRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = routes._sources()
        with patch.object(routes, "_sources", return_value=cls.sources):
            cls.data = routes.report()

    def test_separate_approaches_and_last_heading(self):
        self.assertFalse(any(self.data["limits"].values()))
        self.assertEqual(len(self.data["segments"]), 11)
        trips = self.data["routes"]
        self.assertEqual(trips[0]["stand"], trips[1]["start"])
        self.assertEqual(trips[1]["stand"], trips[2]["stand"])
        self.assertEqual(trips[2]["start"], [10202, 21, 27])
        self.assertEqual(trips[3]["stand"], [10202, 21, 32])
        self.assertNotIn(trips[3]["stand"], [t["start"] for t in trips])
        expected = (([1640, 1642], 116, 155, 117, 157, 4),
                    ([1643, 1641], 116, 155, 117, 157, 4),
                    ([1643, 1641], 115, 154, 116, 156, 4),
                    ([1089, 1648, 1645], 308, 461, 309, 463, 0))
        for trip, row in zip(trips, expected, strict=True):
            fields = ("refs", "steps", "cardinal_steps", "aligned_steps", "aligned_cardinal_steps")
            self.assertEqual(tuple(trip[k] for k in fields), row[:-1])
            floor, x, y = trip["stand"]
            self.assertEqual(trip["west"], [floor, x-1, y])
            self.assertEqual(trip["facing"], 2)
            legs = [self.data["segments"][j] for j in trip["segments"]]
            self.assertEqual(legs[0]["start"], trip["start"])
            self.assertEqual(legs[-1]["end"], trip["stand"])
            for i, key in enumerate(("steps", "cardinal_steps")):
                prefix = sum(s[key] for s in legs[:-1])
                last = legs[-1]["aligned"][i]
                self.assertEqual(prefix + legs[-1][key], trip[key])
                self.assertEqual(legs[-1]["first_last"][i][-1], row[-1])
                self.assertEqual(prefix + last[0], trip["aligned_"+key])
                self.assertEqual(last[2], 2)

    def test_reverse_markers_are_landings_only(self):
        _, actors, edges, *_ = self.sources
        for trip, reverse in zip(self.data["routes"], ([1641, 1643], [1642, 1640],
                                                       [1642, 1640], [None, 1649, 1644]), strict=True):
            legs = [self.data["segments"][j] for j in trip["segments"]]
            self.assertEqual([s["reverse_marker"] for s in legs[:-1]], reverse)
            for leg, nxt in zip(legs, legs[1:]):
                self.assertEqual(leg["landing"], nxt["start"])
                self.assertIsNone(leg["aligned"])
                if leg["reverse_marker"] is None:
                    self.assertNotIn(tuple(leg["landing"]), actors)
                else:
                    edge = edges[leg["reverse_marker"]]
                    self.assertEqual(tuple(leg["landing"]), edge.source)
                    self.assertEqual(tuple(leg["end"]), edge.destination)

    def test_west_requires_real_detour_with_no_early_stand_or_flank(self):
        grid = EmptyGrid()
        for diagonal in (True, False):
            moves = routes._aligned(grid, (3, 2), (2, 2), diagonal)
            self.assertEqual((len(moves), moves[-1]), (5, 2))
            self.assertFalse(grid.blocked)
        for fake in ([6, 6], [7, 5]):
            with patch.object(routes.home.path, "_find", return_value=fake), self.assertRaises(ValueError):
                routes._aligned(grid, (3, 2), (2, 2), True)
            self.assertFalse(grid.blocked)
        for blocked in ((1, 2), (2, 2)):
            grid.blocked = {blocked}
            with self.assertRaises(ValueError):
                routes._aligned(grid, (3, 2), (2, 2), False)
            self.assertEqual(grid.blocked, {blocked})

    def test_upper_bound_all_three_catalogues(self):
        cut = self.data["boundary"]
        self.assertEqual(cut["returned_starts"], [[3006, 21, 16], [4006, 14, 20]])
        self.assertEqual((cut["equivalent_directed_cut"], cut["only_inbound"]), (1643, 1645))
        self.assertTrue(cut["floor_only_1100"] and cut["terrain_split_32"])
        self.assertFalse(cut["terrain_split_1100"] or cut["terrain_split_28"])
        self.assertEqual([r[:2] for r in cut["terrain_regions"]], [[28, 366], [32, 250]])
        self.assertEqual([(r["coordinate_pairs"], r["floor_only"], r["terrain_split"]) for r in cut["scopes"]],
                         [(2828, 242, 132), (2928, 254, 133), (2929, 254, 133)])

    def test_extra_landing_or_shortcut_changes_cut(self):
        starts = [(3006, 21, 16), (4006, 14, 20)]
        sides = {28: {(9, 7)}, 32: {(33, 49)}}
        pairs = {(starts[0], starts[1]), (starts[1], starts[0]), (starts[0], (10202, 33, 49)),
                 ((10202, 9, 7), (10201, 18, 48)), ((10201, 18, 48), routes.SHOP)}
        self.assertEqual(routes._scope(pairs, starts, sides)[0], 3)
        for extra in ((10202, 9, 7), routes.SHOP):
            with self.assertRaises(ValueError):
                routes._scope(pairs | {(starts[1], extra)}, starts, sides)

    def test_changed_path_or_missing_private_root_fails_closed(self):
        edited = deepcopy(routes.SAMPLES)
        edited["samples"][2][3][0][2] = 4
        with patch.object(routes, "_sources", return_value=self.sources):
            with patch.object(routes, "SAMPLES", edited), self.assertRaises(ValueError):
                routes.report()
            with TemporaryDirectory() as root, self.assertRaises(ValueError):
                routes.report(root)
