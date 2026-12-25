"""Counter-facing geometric endpoints and occupied exit checks."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_garuna_shops as s


class CounterApproachTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = s.base.source_scope()
        cls.doc = s.source_scope()
        cls.routes = {(r["from_site"], r["to_site"]): r for r in cls.doc["routes"]}

    def test_two_cell_rays_stop_before_the_middle_cell(self):
        ref = self.doc["facing_reference"]
        self.assertEqual(ref["two_cell_grid"], {"mutual": 8, "refused": 504})
        self.assertFalse(ref["middle_tile_tested"] or ref["counter_dispatch_verified"])
        for c, point in zip(self.doc["counters"], ((31102, 42), (31002, 21)), strict=True):
            f, y = point
            self.assertEqual((c["site"], c["direction"]), ([f, 45, y], 6))
            self.assertEqual(c["middle"], [f, 44, y])
            self.assertEqual((c["stand"], c["facing"]), ([f, 43, y], 2))
        partitions = self.doc["samples"]["partitions"]
        self.assertEqual([(p["approach_cells"], p["opposite_cells"], p["adjacent_cells"])
                          for p in partitions], [(792, 11, 5), (863, 8, 5)])
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertFalse(any(r["dialogue_verified"] for r in self.routes.values()))

    def test_round_trips(self):
        for first, shop, steps, cardinal in ((1, 8, 317, 435), (4, 7, 337, 448)):
            out, back = self.routes[first, shop], self.routes[shop, first]
            self.assertTrue(out["complete"] and back["complete"])
            self.assertEqual((out["target_distance"], back["target_distance"]), (2, 1))
            self.assertEqual((out["stand"], out["facing"]), (back["start"], back["facing_start"]))
            self.assertEqual((out["start"], out["facing_start"]), (back["stand"], back["facing"]))
            self.assertNotEqual(out["walk_sha256"], back["walk_sha256"])
            for leg in (out, back):
                self.assertEqual((leg["steps"], leg["cardinal_steps"]), (steps, cardinal))
        self.assertEqual(self.doc["summary"]["round_trips"], [634, 674])

    def test_no_landing_inside_31205(self):
        for counter, expected in ((7, 454), (8, 413)):
            paths = [self.routes[counter, target] for target in (3, 6)]
            self.assertEqual(paths[0]["segment_ids"], paths[1]["segment_ids"])
            for r in paths:
                self.assertEqual(r["steps"], expected)
                self.assertEqual(r["placements"][-4:], [2055, 2059, 2061, 2063])
                self.assertEqual((r["stand"], r["facing"]), ([31204, 43, 27], 2))
                self.assertFalse(r["complete"])
                self.assertFalse(set(r["placements"]) & {2057, 2065, 2070})

    def test_reuse_and_direction(self):
        self.assertEqual(self.doc["first_new_segment"], len(self.base["segments"]))
        self.assertEqual(len(self.doc["new_segments"]), 4)
        segments = self.base["segments"] + self.doc["new_segments"]
        for r in self.routes.values():
            legs = [segments[i] for i in r["segment_ids"]]
            self.assertEqual(sum(i >= self.doc["first_new_segment"] for i in r["segment_ids"]), 1)
            self.assertEqual(legs[0]["start"], r["start"])
            self.assertEqual(legs[-1]["end"], r["stand"])
            self.assertTrue(all(a["landing"] == b["start"] for a, b in zip(legs, legs[1:])))
            self.assertEqual(sum(r["segment_steps"]), r["steps"])

    def test_swapped_direction_and_false_entrance(self):
        samples = deepcopy(self.doc["samples"])
        samples["walks"][:2] = samples["walks"][1::-1]
        with self.assertRaisesRegex(ValueError, "counter samples"):
            s._collect(self.base, self.doc["counters"], samples)
        altered = deepcopy(self.base)
        leg = next(x for x in altered["segments"] if x["placement"] == 2055)
        leg["placement"] = 2070
        with self.assertRaisesRegex(ValueError, "disconnected"):
            s._collect(altered, self.doc["counters"], s.SAMPLES)

    def test_conflicting_owner_and_occupied_stand(self):
        rows, actors, _, _ = s.base._sources()
        actors[31002, 43, 21] = [(s.base.EVENT, 6)]
        with self.assertRaisesRegex(ValueError, "facing"):
            s._counters(rows, actors)
        del actors[31002, 43, 21]
        rows[s.base.EVENT, 7][10] = 2
        with self.assertRaisesRegex(ValueError, "owner"):
            s._counters(rows, actors)
