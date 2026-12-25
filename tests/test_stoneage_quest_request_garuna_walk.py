"""The two stopped prefixes and four independent post-gap combinations."""
from copy import deepcopy
from itertools import product
import unittest

from tools import stoneage_quest_request_garuna_walk as g


class GarunaWalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = g.source_scope()
        cls.routes = {(r["from_site"], r["to_site"]): r for r in cls.doc["routes"]}
        cls.sources = g._sources()

    def test_origins_reach_only_the_near_neighbor(self):
        for pair, floor, steps, cardinal in (((2, 3), 31103, 445, 542), ((5, 6), 31003, 423, 544)):
            route = self.routes[pair]
            self.assertEqual((route["start"], route["facing_start"]), ([floor, 17, 8], 6))
            self.assertEqual((route["stand"], route["facing"]), ([31204, 43, 27], 2))
            self.assertEqual((route["steps"], route["cardinal_steps"]), (steps, cardinal))
            self.assertFalse(route["complete"])
            self.assertEqual(route["placements"][-4:], [2055, 2059, 2061, 2063])
            self.assertNotEqual(route["stand"], self.routes[pair[1], 1]["start"])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_partition_and_competing_entrance(self):
        guard = self.doc["barrier"]
        self.assertEqual((guard["key"], guard["site"]), (["300/sb_hag.create", 0], [31204, 44, 27]))
        self.assertFalse(guard["explicit_time"])
        self.assertEqual(self.doc["summary"]["free_cells"], [1273, 69])
        self.assertEqual(guard["competing"], [[2055, 31201, 23, 49], [2057, 31201, 24, 49],
                                               [2070, 31205, 20, 11]])
        for route in self.routes.values():
            self.assertFalse({2057, 2070, 2065}.intersection(route["placements"]))

    def test_independent_trial_combinations(self):
        for start, side in product((3, 6), (1, 4)):
            other = 5 - side
            legs = [self.routes[start, side], self.routes[side, other], self.routes[other, side]]
            self.assertTrue(all(r["complete"] for r in legs))
            self.assertEqual(legs[0]["start"], [31205, 11, 11 if start == 3 else 12])
            self.assertEqual(legs[0]["facing_start"], 2)
            self.assertEqual(legs[0]["placements"][0], 2069)
            for a, b in zip(legs, legs[1:]):
                self.assertEqual((a["stand"], a["facing"]), (b["start"], b["facing_start"]))
            self.assertEqual(legs[2]["stand"], [31103, 19, 10] if side == 1 else [31003, 14, 5])
            self.assertEqual(legs[2]["facing"], 6)
            self.assertEqual(sum(r["steps"] for r in legs), 866 if side == 1 else 845)

    def test_directional_segments(self):
        self.assertEqual(len(self.doc["segments"]), 26)
        self.assertEqual(len({r["walk_sha256"] for r in self.routes.values()}), 8)
        for route in self.routes.values():
            legs = [self.doc["segments"][i] for i in route["segment_ids"]]
            self.assertEqual(legs[0]["start"], route["start"])
            self.assertEqual(legs[-1]["end"], route["stand"])
            self.assertIsNone(legs[-1]["placement"])
            self.assertIsNone(legs[-1]["landing"])
            self.assertEqual([s["placement"] for s in legs[:-1]], route["placements"])
            self.assertEqual(route["steps"], sum(route["segment_steps"]))
            for prev, cur in zip(legs, legs[1:]):
                self.assertEqual(prev["landing"], cur["start"])
                self.assertEqual(cur["start"][0], cur["end"][0])

    def test_unexpected_occupation_or_owner(self):
        rows = self.sources[0].copy()
        rows[g.GUARD] = deepcopy(rows[g.GUARD])
        rows[g.GUARD][8] = [44, 27, 2, 1]
        with self.assertRaisesRegex(ValueError, "placement shape"):
            g._owners(rows)
        rows[g.GUARD][8] = [43, 27, 1, 1]
        with self.assertRaisesRegex(ValueError, "stand or target"):
            g._owners(rows)
        rows = self.sources[0].copy()
        rows[g.EVENT, 2] = rows[g.EVENT, 5]
        with self.assertRaisesRegex(ValueError, "stand or target"):
            g._owners(rows)

    def test_equal_total_and_partition_tampering(self):
        changed = deepcopy(self.doc["samples"])
        changed["walks"][0][0][0] += 1
        changed["walks"][1][0][0] -= 1
        with self.assertRaisesRegex(ValueError, "measurement drift"):
            g._collect(changed, self.sources)
        changed = deepcopy(self.doc["samples"])
        changed["partition"]["free_cells"].reverse()
        with self.assertRaisesRegex(ValueError, "measurement drift"):
            g._collect(changed, self.sources)
