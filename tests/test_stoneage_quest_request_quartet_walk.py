"""Q31 route fragments must stop before services and occupied cells."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_quartet_walk as q


class QuartetWalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = q.source_scope()
        cls.routes = {(r["from_site"], r["to_site"]): r for r in cls.doc["routes"]}
        cls.sources = q._sources()

    def test_coverage_of_both_orders(self):
        required = set()
        for order in ((9, 10, 11, 12, 11, 10, 9), (9, 11, 10, 12, 11, 10, 9)):
            required.update(zip(order, order[1:]))
        self.assertEqual(set(self.routes), required)
        self.assertEqual({k for k, v in self.routes.items() if v["complete"]}, {(10, 11), (11, 10), (12, 11)})
        for (a, b), row in self.routes.items():
            self.assertEqual((tuple(row["start"]), row["facing_start"]), q.STANDS[a])
            self.assertEqual((tuple(row["stand"]), row["facing"]), q.STANDS[b] if row["complete"] else q.STOPS[a, b])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_field_sides_and_independent_prefixes(self):
        south, north = (self.doc["samples"]["partitions"][k] for k in ("south", "north"))
        self.assertEqual((south["cells"], north["cells"]), (143602, 81067))
        self.assertEqual((south["floors"], north["floors"]), (226, 26))
        for goal in (10, 11):
            prefix = self.routes[9, goal]
            self.assertEqual((prefix["steps"], prefix["stand"], prefix["facing"]), (527, [100, 472, 298], 0))
            self.assertEqual(prefix["placements"], [1639, 1637, 1635, 1633])
        back = self.routes[10, 9]
        self.assertEqual((back["steps"], back["stand"], back["facing"]), (196, [100, 472, 296], 4))
        self.assertEqual([r["steps"] for r in self.doc["extra_approaches"][:3]], [527, 196, 340])

    def test_service_and_guard_boundaries(self):
        for origin, steps in ((10, 225), (11, 223)):
            move = self.routes[origin, 12]
            self.assertEqual((move["steps"], move["stand"], move["facing"]), (steps, [100, 442, 127], 2))
            self.assertNotEqual(move["stand"], self.routes[12, 11]["start"])
        self.assertEqual(self.doc["samples"]["partitions"]["inner_cells"], [69, 631])
        near, far = self.doc["extra_approaches"][-2:]
        self.assertFalse(near["complete"])
        self.assertEqual((near["start"], near["stand"], near["steps"]), ([11107, 18, 41], [11107, 23, 42], 5))
        self.assertEqual((far["start"], far["stand"], far["steps"]), ([11107, 23, 40], [11107, 24, 7], 33))
        self.assertTrue(far["complete"])
        self.assertEqual(self.routes[12, 11]["placements"], [1016, 908])

    def test_individual_segment_continuity(self):
        self.assertEqual(self.doc["summary"]["unique_segments"], 25)
        for move in [*self.doc["routes"], *self.doc["extra_approaches"]]:
            legs = [self.doc["segments"][i] for i in move["segment_ids"]]
            self.assertEqual((legs[0]["start"], legs[-1]["end"]), (move["start"], move["stand"]))
            self.assertEqual([s["placement"] for s in legs[:-1]], move["placements"])
            self.assertTrue(all(a["landing"] == b["start"] for a, b in zip(legs, legs[1:])))
            self.assertEqual((sum(move["segment_steps"]), sum(move["segment_cardinal"])),
                             (move["steps"], move["cardinal_steps"]))

    def test_missing_guard_or_forged_direction(self):
        rows, actors, _, edges, _ = self.sources
        altered = actors.copy()
        del altered[11107, 23, 41]
        with self.assertRaisesRegex(ValueError, "barrier"):
            q._sites(rows, altered)
        with self.assertRaisesRegex(ValueError, "transfer"):
            q._links(q.STANDS[12][0], (1015,), q.STANDS[11][0], edges)

    def test_component_and_walk_evidence_drift(self):
        bad = deepcopy(self.doc["samples"])
        bad["partitions"]["inner_cells"].reverse()
        with self.assertRaisesRegex(ValueError, "measurements"):
            q._collect(bad, self.sources)
        bad = deepcopy(self.doc["samples"])
        bad["walks"][0][0][0] += 1
        bad["walks"][1][0][0] -= 1
        with self.assertRaisesRegex(ValueError, "measurements"):
            q._collect(bad, self.sources)
