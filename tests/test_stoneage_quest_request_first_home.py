"""Return-direction evidence and exact-home, non-trigger stops."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_first_home as h


class FirstHomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = h.source_scope()
        cls.sources = h.birth._sources()
        cls.approach = h.birth.source_scope()
        cls.task = h.first.source_scope()

    def test_exact_final_points(self):
        for r, birth, point, costs in zip(self.doc["routes"], (3, 4), ([3006, 21, 16], [4006, 14, 20]),
                                          ((400, 539), (697, 952)), strict=True):
            self.assertEqual((r["birth"], r["stand"], r["facing"]), (birth, point, None))
            self.assertTrue(r["complete"])
            self.assertEqual((r["steps"], r["cardinal_steps"]), costs)
            self.assertEqual((r["start"], r["facing_start"]), ([3110, 15, 15], 2))
            self.assertEqual(r["start"], self.task["routes"][-1]["stand"])
            self.assertNotIn(tuple(point), self.sources[1])
            self.assertNotIn(tuple(point), {e.source for e in self.sources[2].values()})
        self.assertFalse(any(self.doc["limits"].values()))

    def test_walk_after_the_last_landing(self):
        for r, arrival, n in zip(self.doc["routes"], ([3006, 20, 21], [4006, 10, 20]), (5, 4), strict=True):
            segments = [self.doc["segments"][i] for i in r["segment_ids"]]
            self.assertEqual((segments[-2]["landing"], segments[-1]["start"]), (arrival, arrival))
            self.assertEqual(segments[-1]["end"], r["stand"])
            self.assertNotEqual(segments[-1]["start"], r["stand"])
            self.assertIsNone(segments[-1]["placement"])
            self.assertIsNone(segments[-1]["landing"])
            self.assertEqual(r["segment_steps"][-1], n)
            self.assertTrue(all(a["landing"] == b["start"] for a, b in zip(segments, segments[1:])))

    def test_independent_ordinary_edges(self):
        a, b = self.doc["routes"]
        self.assertEqual(a["placements"], [4341, 1109, 1067, 4256])
        self.assertEqual(b["placements"], [4341, 1109, 1087, 4302])
        self.assertEqual(a["segment_steps"], [6, 42, 288, 59, 5])
        self.assertEqual(b["segment_steps"], [6, 42, 573, 72, 4])
        self.assertEqual(a["segment_ids"][:2], b["segment_ids"][:2])
        self.assertEqual(self.doc["segments"][:2], self.task["segments"][:2])
        self.assertNotEqual(a["walk_sha256"], b["walk_sha256"])
        for r in (a, b):
            self.assertFalse(set(h.birth.REFS[r["birth"]]) & set(r["placements"]))
            self.assertEqual(sum(r["segment_steps"]), r["steps"])

    def test_reject_occupied_or_trigger_home_even_if_other_data_matches(self):
        rows, actors, edges = self.sources
        occupied = actors.copy()
        occupied[h.home.STARTS[2]] = [(h.first.EVENT, 0)]
        with self.assertRaisesRegex(ValueError, "home is occupied"):
            h._plans((rows, occupied, edges))
        changed = edges.copy()
        changed[4305] = changed[4305]._replace(source=h.home.STARTS[3])
        with self.assertRaisesRegex(ValueError, "triggers a transfer"):
            h._plans((rows, actors, changed))

    def test_reject_wrong_landing_or_timed_segment(self):
        rows, actors, edges = self.sources
        changed = edges.copy()
        changed[4256] = changed[4256]._replace(destination=(3006, 21, 21))
        with self.assertRaisesRegex(ValueError, "indoor landing"):
            h._plans((rows, actors, changed))
        changed = edges.copy()
        changed[1087] = changed[1087]._replace(condition="clock")
        with self.assertRaisesRegex(ValueError, "directed return"):
            h._plans((rows, actors, changed))

    def test_reject_swapped_hometown_and_substituted_measurement(self):
        changed = deepcopy(self.approach)
        changed["routes"][0]["start"] = changed["routes"][1]["start"]
        with self.assertRaisesRegex(ValueError, "wrong hometown"):
            h._collect(self.doc["samples"], self.sources, changed, self.task)
        bad = deepcopy(self.doc["samples"])
        bad["walks"][-1][0][0] += 1
        bad["walks"][-2][0][0] -= 1
        with self.assertRaisesRegex(ValueError, "home measurements"):
            h._collect(bad, self.sources, self.approach, self.task)
