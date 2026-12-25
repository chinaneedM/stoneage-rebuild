"""Only walk to the service. Incoming 21015 edges are checked separately."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_ruri_walk as r


class RuriWalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = r.source_scope()
        cls.sources = r._sources()
        cls.primary, = cls.doc["routes"]
        cls.alternate = cls.doc["alternate_approach"]

    def test_endpoint_is_the_adjacent_stand(self):
        p = self.primary
        self.assertEqual((p["from_site"], p["to_site"]), (2, 3))
        self.assertEqual((p["start"], p["facing_start"]), ([3413, 15, 18], 2))
        self.assertEqual((p["stand"], p["facing"]), ([200, 157, 1005], 2))
        self.assertEqual((p["segment_steps"], p["segment_cardinal"]), ([5, 73], [8, 89]))
        self.assertTrue(p["complete"])
        downstream, start, stop = self.doc["sites"]
        self.assertEqual((downstream["site"], downstream["stand"]), ([21015, 10, 8], None))
        self.assertEqual((start["direction"], start["facing"]), (4, 2))
        self.assertEqual(stop["site"], [200, 158, 1005])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_two_distinct_exits_and_one_landing(self):
        exits = (self.primary, self.alternate)
        self.assertEqual([x["placements"] for x in exits], [[3345], [3347]])
        self.assertEqual([x["steps"] for x in exits], [78, 78])
        self.assertEqual([x["cardinal_steps"] for x in exits], [97, 96])
        self.assertNotEqual(self.primary["walk_sha256"], self.alternate["walk_sha256"])
        for y, route in zip((15, 16), exits, strict=True):
            a, b = (self.doc["segments"][i] for i in route["segment_ids"])
            self.assertEqual(a["end"], [3413, 10, y])
            self.assertEqual(a["landing"], [200, 229, 988])
            self.assertEqual(a["landing"], b["start"])
            self.assertEqual(b["end"], route["stand"])
            self.assertIsNone(b["placement"])
            self.assertIsNone(b["landing"])

    def test_no_assumed_reverse_entrance(self):
        census = self.doc["ingress"]
        self.assertEqual((census["incoming_ordinary"], census["incoming_timed"]), (0, 0))
        self.assertEqual([e["placement"] for e in census["outgoing"]], [1575, 1576, 1577])
        for edge in census["outgoing"]:
            self.assertEqual((edge["source"][0], edge["landing"][0]), (21015, 21014))
        self.assertEqual([(x["ordinary_edges"], x["timed_edges"], x["reachable_floors"])
                          for x in census["profiles"]], [(2814, 0, 232), (2814, 14, 242)])
        self.assertFalse(any(p["destination_reachable"] for p in census["profiles"]))

    def test_reject_added_ordinary_or_timed_ingress(self):
        ordinary, timed = r.base.access._classic()
        ordinary += r.base.access._extension()
        for pool in (ordinary, timed):
            old = pool[0]
            pool[0] = old._replace(destination=(21015, 10, 8))
            with self.assertRaisesRegex(ValueError, "edge drift"):
                r._ingress(ordinary, timed)
            pool[0] = old

    def test_reject_wrong_landing_or_occupied_endpoint(self):
        rows, actors, _, edges, _ = self.sources
        altered = edges.copy()
        altered[3345] = altered[3345]._replace(destination=(200, 229, 989))
        with self.assertRaisesRegex(ValueError, "invalid first transfer"):
            r._legs(altered)
        occupied = actors.copy()
        occupied[200, 157, 1005] = [(r.EVENT, 2)]
        with self.assertRaisesRegex(ValueError, "occupied stand"):
            r._sites(rows, occupied, r.base._report("21"))

    def test_reject_alternative_substitution_at_equal_length(self):
        samples = deepcopy(self.doc["samples"])
        samples[0], samples[1] = samples[1], samples[0]
        with self.assertRaisesRegex(ValueError, "measurements"):
            r._collect(samples, self.sources)
