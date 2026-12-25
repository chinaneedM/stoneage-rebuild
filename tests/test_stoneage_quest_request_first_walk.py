"""Static directions, first-quest owner checks and source drift."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_first_walk as first


class FirstWalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = first.source_scope()
        cls.sources = first._sources()
        cls.out, cls.back = cls.doc["routes"]

    def test_stands_and_task_identity(self):
        self.assertEqual([(s["key"], s["site"]) for s in self.doc["sites"]],
                         [(["jaruga/event/event.create", 0], [3110, 16, 15]),
                          (["jaruga/event/event.create", 1], [20105, 16, 20])])
        for a, b, r in ((1, 2, self.out), (2, 1, self.back)):
            self.assertEqual((r["from_site"], r["to_site"]), (a, b))
            self.assertEqual((tuple(r["start"]), r["facing_start"]), first.STANDS[a])
            self.assertEqual((tuple(r["stand"]), r["facing"]), first.STANDS[b])
            self.assertEqual((r["origin_floor"], r["end_floor"]), (r["start"][0], r["stand"][0]))
            self.assertTrue(r["complete"])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_equal_totals_and_distinct_tracks(self):
        self.assertEqual(self.doc["summary"], dict(steps=672, cardinal_steps=950, placements=14,
                                                    segments=16, origin_floor=3110, end_floor=3110))
        self.assertEqual(self.out["segment_steps"], [6, 42, 72, 74, 43, 42, 38, 19])
        self.assertEqual(self.back["segment_steps"], [19, 38, 42, 43, 74, 73, 41, 6])
        self.assertNotEqual(self.out["segment_steps"][::-1], self.back["segment_steps"])
        self.assertNotEqual(self.out["walk_sha256"], self.back["walk_sha256"])
        for r in (self.out, self.back):
            self.assertEqual((sum(r["segment_steps"]), sum(r["segment_cardinal"])), (336, 475))
            self.assertEqual((r["steps"], r["cardinal_steps"]), (336, 475))

    def test_real_landing_does_not_imply_reverse_trigger(self):
        edges = self.sources[-1]
        self.assertEqual(self.out["placements"], [4341, 1109, 1768, 1772, 1776, 1780, 1782])
        self.assertEqual(self.back["placements"], [1783, 1781, 1777, 1773, 1769, 1105, 4340])
        self.assertEqual((edges[1109].destination, edges[1105].source), ((200, 481, 92), (200, 480, 92)))
        self.assertEqual((edges[1105].destination, edges[1109].source), ((3100, 84, 77), (3100, 85, 77)))
        for route in (self.out, self.back):
            legs = [self.doc["segments"][i] for i in route["segment_ids"]]
            self.assertEqual(legs[0]["start"], route["start"])
            self.assertEqual(legs[-1]["end"], route["stand"])
            self.assertEqual([s["placement"] for s in legs[:-1]], route["placements"])
            self.assertTrue(all(prev["landing"] == nxt["start"] for prev, nxt in zip(legs, legs[1:])))
            self.assertIsNone(legs[-1]["landing"])

    def test_reject_misdirected_or_unbound_edges(self):
        edges = self.sources[-1].copy()
        refs = first.REFS[1, 2]
        for invalid in (refs[::-1], refs[:-1], (4342, *refs[1:]), (4341, 4340, *refs[1:])):
            with self.assertRaises(ValueError):
                first._legs((1, 2), invalid, edges)
        edges[1109] = edges[1109]._replace(condition="clock")
        with self.assertRaisesRegex(ValueError, "unselected transfer"):
            first._legs((1, 2), refs, edges)

    def test_conflicting_site_and_facing(self):
        rows, actors, _, _ = self.sources
        occupied = actors.copy()
        occupied[20105, 15, 20] = [(first.EVENT, 0)]
        with self.assertRaisesRegex(ValueError, "occupied stand"):
            first._sites(rows, occupied)
        shifted = rows.copy()
        shifted[first.EVENT, 0] = deepcopy(rows[first.EVENT, 0])
        shifted[first.EVENT, 0][10] = 2
        with self.assertRaisesRegex(ValueError, "site mismatch"):
            first._sites(shifted, actors)

    def test_reject_reversed_sample_despite_equal_totals(self):
        with self.assertRaisesRegex(ValueError, "measurements"):
            first._collect(self.doc["samples"][::-1], self.sources)
