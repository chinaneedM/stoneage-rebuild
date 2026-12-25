"""Birth 3 and 4 independently reach the Q28 stand via the north field."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_first_birth as birth


class FirstBirthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = birth.source_scope()
        cls.sources = birth._sources()
        cls.previous = birth.first.source_scope()

    def test_starts_directions_and_lengths(self):
        a, b = self.doc["routes"]
        self.assertEqual((a["birth"], a["start"], a["placements"], a["steps"], a["cardinal_steps"]),
                         (3, [3006, 21, 16], [4257, 1071, 1105, 4340], 400, 539))
        self.assertEqual((b["birth"], b["start"], b["placements"], b["steps"], b["cardinal_steps"]),
                         (4, [4006, 14, 20], [4303, 1089, 1105, 4340], 697, 952))
        self.assertNotEqual(a["walk_sha256"], b["walk_sha256"])
        for route in (a, b):
            self.assertTrue(route["complete"])
            self.assertEqual((route["stand"], route["facing"]), ([3110, 15, 15], 2))
            self.assertEqual(sum(route["segment_steps"]), route["steps"])
            self.assertEqual(sum(route["segment_cardinal"]), route["cardinal_steps"])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_all_triggers_reserved_including_four_timed_and_three_ambiguous(self):
        rows, actors, edges = self.sources
        self.assertEqual((len(actors), len(edges)), (280, 131))
        self.assertEqual({k for k, e in edges.items() if e.condition}, {4267, 4270, 4306, 4309})
        self.assertEqual({k for k, e in edges.items() if len(actors[e.source]) > 1}, {1871, 1890, 3344})
        self.assertTrue(all(rows[k][11] == "npcgen_warp" for e in edges.values() for k in actors[e.source]))
        self.assertEqual(actors[200, 479, 507], [birth.field.GUARD])
        self.assertEqual(self.doc["samples"]["north_cells"], 140299)
        self.assertEqual(self.doc["samples"]["exit_neighbor"], [481, 92])

    def test_return_landings_are_not_immediate_reversals(self):
        _, actors, edges = self.sources
        for route in self.doc["routes"]:
            legs = [self.doc["segments"][i] for i in route["segment_ids"]]
            for a, b in zip(legs, legs[1:]):
                self.assertEqual(a["landing"], b["start"])
                self.assertNotEqual(b["start"], b["end"])
            for i, reverse in ((0, route["placements"][0]-1), (3, 4341)):
                self.assertEqual(legs[i]["landing"], list(edges[reverse].source))
                self.assertIn(edges[reverse].source, actors)
            self.assertEqual(legs[-2:], self.previous["segments"][-2:])
            self.assertEqual(legs[-1]["landing"], None)
            self.assertEqual(legs[-1]["placement"], None)

    def test_short_centers_cannot_be_dropped_or_moved_between_villages(self):
        rows, actors, _ = self.sources
        for key, xy in birth.CENTERS.items():
            self.assertIn(key, actors[rows[key][5], *xy])
            changed = rows.copy()
            changed.pop(key)
            with self.assertRaisesRegex(ValueError, "footprint"):
                birth._occupancy(changed)
            changed[key] = deepcopy(rows[key])
            changed[key][5] = 4000 if rows[key][5] == 3000 else 3000
            with self.assertRaisesRegex(ValueError, "center"):
                birth._occupancy(changed)

    def test_reject_wrong_branch_and_repeated_trigger(self):
        edges = self.sources[2].copy()
        edges[1071] = edges[4256]
        with self.assertRaisesRegex(ValueError, "transfer"):
            birth._plans(edges)
        e = self.sources[2][1071]
        edges[1071] = type(e)(e.ref, edges[4257].destination, e.destination)
        with self.assertRaisesRegex(ValueError, "transfer"):
            birth._plans(edges)

    def test_reject_exchanged_prefix_or_modified_common_tail(self):
        samples = deepcopy(self.doc["samples"])
        samples["walks"][0], samples["walks"][5] = samples["walks"][5], samples["walks"][0]
        with self.assertRaisesRegex(ValueError, "measurements"):
            birth._collect(samples, self.sources, self.previous)
        previous = deepcopy(self.previous)
        previous["samples"][-1][-1][0][1] = "different"
        with self.assertRaisesRegex(ValueError, "shared approach"):
            birth._collect(self.doc["samples"], self.sources, previous)


if __name__ == "__main__":
    unittest.main()
