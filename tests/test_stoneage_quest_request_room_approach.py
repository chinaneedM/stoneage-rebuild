from collections import Counter
from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_room_approach as approach


class RoomApproachTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = approach.report()
        cls.rooms = cls.data["rooms"]

    def test_role_lookup_and_slot_coverage(self):
        self.assertEqual(self.data["roles"], {
            9: [20, 25, [0, 8, 15]], 11: [26, 28, [0, 5, 6, 8, 15]],
            21: [4, 7, [0]], 40: [-1, None, None]})
        self.assertEqual(self.data["unresolved_templates"], [40])
        self.assertEqual(Counter(r[1] for room in self.rooms for r in room["objects"]),
                         {9: 2, 11: 6, 21: 4, 40: 3})
        for room in self.rooms:
            occupants = {label: (xy, n) for xy, n, label, _ in room["objects"] if label}
            self.assertEqual(occupants[1], occupants[2])
            self.assertEqual([occupants[i][1] for i in range(1, 5)], [11, 11, 11, 9])
        for n, slots in approach.CALLBACKS.items():
            self.assertEqual(sorted(slots), self.data["roles"][n][2])
            self.assertTrue(set(slots.values()).isdisjoint(
                {approach.listener.order.TALK, approach.listener.WINDOW}))
            self.assertFalse({v for i, v in slots.items() if i in (8, 15)}
                             & approach._Register.native_functions)
        self.assertIsNone(self.data["selected"])
        self.assertFalse(any(self.data["limits"].values()))

    def test_every_arrival_requires_last_step_alignment(self):
        expected = {3014: [(14, 17, 0, 4), (14, 18, 0, 4), (15, 17, 7, 4),
                           (15, 17, 1, 4), (16, 17, 0, 4), (16, 18, 0, 3)],
                    4014: [(15, 19, 2, 4), (16, 19, 2, 3), (17, 18, 4, 5), (18, 16, 2, 6)]}
        for room in self.rooms:
            poses = room["poses"]
            self.assertEqual([(*p["xy"], p["look"], len(p["moves"])) for p in poses if p["moves"]],
                             expected[room["floor"]])
            for p in poses:
                self.assertEqual(p["moves"] is None, bool(p["blocked"]))
                for key in ("moves", "cardinal"):
                    moves = p[key]
                    if moves:
                        self.assertEqual(approach._end(room["landing"], moves), p["xy"])
                        self.assertEqual(moves[-1], p["look"])
                        if key == "cardinal":
                            self.assertEqual(set(moves) - {0, 2, 4, 6}, set())
        a, b = [r["poses"] for r in self.rooms]
        self.assertEqual([p["blocked"] for p in a if p["blocked"]], ["marker", "marker"])
        self.assertEqual([p["blocked"] for p in b if p["blocked"]], ["terrain", "marker", "terrain",
                                                                     "flank", "terrain"])
        self.assertEqual(b[6]["prior_last"], 1)
        self.assertEqual(b[6]["moves"], [0, 0, 0, 0, 1, 2])

    def test_all_scan_candidates_even_if_arrival_heading_is_blocked(self):
        a, b = [r["poses"] for r in self.rooms]
        self.assertEqual([p["area"] for p in a], [
            [[3], [1, 2]], [[3], [1, 2]]] + [[[3], [1, 2], [4]]]*6)
        self.assertEqual([p["area"] for p in b], [
            [[4], [3]], [[4], [3], [1, 2]], [[4], [3], [1, 2]], [[3]], [[3], [1, 2]],
            [[3]], [[3], [1, 2]], [[3], [1, 2]], [[3], [1, 2]]])
        self.assertEqual(len(a+b), 17)
        self.assertEqual([(i, p["unresolved_area"]) for i, p in enumerate(a+b) if p["unresolved_area"]],
                         [(2, [[13, 13], [17, 13]]), (4, [[13, 13], [17, 13]]), (14, [[18, 13]])])
        for p in a+b:
            self.assertFalse(p["unresolved_facing"])
            face = [[3]] if p["role"] == "issuer" else [[1, 2]]
            self.assertEqual(p["facing"], face if p["distance"] == 1 else [])
            if p["role"] == "shared":
                self.assertEqual(p["area"][:2], [[3], [1, 2]])

    def test_both_orders_and_no_free_turn(self):
        a, b = self.rooms
        self.assertEqual([len(r["pairs"]) for r in self.rooms], [18, 6])
        self.assertEqual(a["shortest"], {"issuer_adjacent": [6, 0, 5], "issuer_any": [5, 1, 5],
                                         "shared_adjacent": [6, 5, 0], "shared_any": [4, 7, 3]})
        self.assertEqual(b["shortest"], {"issuer_adjacent": [7, 2, 6], "issuer_any": [7, 2, 6],
                                         "shared_adjacent": [8, 6, 4], "shared_any": [8, 6, 4]})
        self.assertEqual(a["poses"][3]["xy"], a["poses"][5]["xy"])
        self.assertIn([3, 5, [5, 1]], a["pairs"])
        self.assertIn([5, 3, [3, 7]], a["pairs"])
        for room in self.rooms:
            poses = room["poses"]
            for i, j, moves in room["pairs"]:
                self.assertNotEqual(poses[i]["role"], poses[j]["role"])
                self.assertEqual(moves[-1], poses[j]["look"])
                self.assertEqual(approach._end(poses[i]["xy"], moves), poses[j]["xy"])

    def test_corner_block_and_alternate_approach(self):
        class Grid:
            blocked = {(0, 0)}

            def point(self, xy):
                return xy in {(0, 0), (0, 1), (1, 1), (1, 0)}

            def free(self, xy):
                return self.point(xy) and xy not in self.blocked

        grid = Grid()
        self.assertIsNone(approach._walk(grid, (0, 1), (1, 0), 1))
        self.assertEqual(approach._blocked(grid, (0, 1), (1, 0), 1), "flank")
        self.assertEqual(approach._walk(grid, (0, 1), (1, 0), 0), [2, 0])
        self.assertEqual(approach._walk(grid, (1, 0), (1, 0), 0), [4, 0])
        self.assertIsNone(approach._walk(grid, (1, 0), (1, 0), 2))

    def test_changed_observations_roles_or_missing_sources_fail(self):
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            approach.report(td)
        samples = deepcopy(approach.SAMPLES)
        samples[3014][1][6][2] = []
        with patch.object(approach, "SAMPLES", samples), self.assertRaises(ValueError):
            approach.report()
        with patch.dict(approach.ROLES, {21: [4, 7, [0, 8]]}), self.assertRaises(ValueError):
            approach.report()
        with self.assertRaises(ValueError):
            approach._scan([], (0, 0), -1, "area")
        with self.assertRaises(ValueError):
            approach._scan([], (0, 0), 0, "unknown")


if __name__ == "__main__":
    unittest.main()
