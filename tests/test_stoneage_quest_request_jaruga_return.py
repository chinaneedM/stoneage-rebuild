"""Independent static returns via the two ordered 20301 exits."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_jaruga_return as j


class JarugaReturnTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = j.source_scope()
        cls.prior = j.base.source_scope()
        cls.sources = j._sources()

    def test_station_continuity(self):
        outward, inward = self.doc["routes"]
        self.assertEqual([(r["from_site"], r["to_site"]) for r in self.doc["routes"]], [(3, 5), (5, 3)])
        old_start, old_end = self.prior["routes"][0], self.prior["routes"][-1]
        self.assertEqual((outward["start"], outward["facing_start"]), (old_end["stand"], old_end["facing"]))
        self.assertEqual((inward["stand"], inward["facing"]), (old_start["start"], old_start["facing_start"]))
        self.assertEqual(self.doc["reused_departure_sha256"], old_start["walk_sha256"])
        self.assertEqual((outward["stand"], outward["facing"]), ([3000, 113, 69], 2))
        self.assertEqual((inward["start"], inward["facing_start"]), ([3000, 113, 69], 2))
        self.assertTrue(outward["complete"] and inward["complete"])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_route_measurements(self):
        outward, inward = self.doc["routes"]
        self.assertEqual(outward["placements"], [1121, 1788, 1785, 1067])
        self.assertEqual(inward["placements"], [1071, 1784, 1789, 1119])
        self.assertEqual(outward["segment_steps"], [18, 119, 312, 455, 59])
        self.assertEqual(inward["segment_steps"], [60, 454, 312, 120, 17])
        self.assertNotEqual(outward["walk_sha256"], inward["walk_sha256"])
        for leg in (outward, inward):
            self.assertEqual((leg["steps"], leg["cardinal_steps"]), (963, 1315))
            segments = [self.doc["segments"][i] for i in leg["segment_ids"]]
            self.assertEqual([s["start"][0] for s in segments[1:4]], [200, 20301, 200])
            self.assertEqual(segments[0]["start"], leg["start"])
            self.assertEqual(segments[-1]["end"], leg["stand"])
            self.assertTrue(all(a["landing"] == b["start"] for a, b in zip(segments, segments[1:])))
            self.assertFalse({1787, 1791, 1820} & set(leg["placements"]))

    def test_guard_and_short_centers_remain_excluded(self):
        _, actors, _, _ = self.sources
        self.assertEqual(actors[200, 479, 507], [("200/sb_kinzo.create", 0)])
        self.assertEqual(actors[3000, 93, 94], [("my/tiancai/transfer.create", 2)])
        self.assertEqual(actors[3000, 97, 86], [("sa60/newbie/newbie.create", 2)])
        regions = self.doc["samples"]["regions"]
        self.assertEqual([regions[k] for k in ("south_cells", "north_cells", "transit_cells")],
                         [140321, 140299, 9194])
        self.assertEqual(self.doc["excluded_guard"]["site"], [200, 479, 507])

    def test_reject_unresolved_footprint(self):
        rows = self.sources[0].copy()
        key = j.base.EVENT, 4
        rows[key] = deepcopy(rows[key])
        rows[key][7] = None
        with self.assertRaisesRegex(ValueError, "unresolved center"):
            j._occupancy(rows)

    def test_reject_unordered_or_wrong_floor(self):
        edges = self.sources[-1].copy()
        edges[1788] = edges[1785]
        with self.assertRaisesRegex(ValueError, "broken directed segment"):
            j._plans(edges)
        edges = self.sources[-1].copy()
        edges[1788] = edges[1788]._replace(condition="clock")
        with self.assertRaisesRegex(ValueError, "broken directed segment"):
            j._plans(edges)

    def test_source_comparison_and_direction_hashes(self):
        old = deepcopy(self.prior)
        old["segments"][0]["landing"][1] -= 1
        with self.assertRaisesRegex(ValueError, "changed 3300 segment"):
            j._collect(j.SAMPLES, self.sources, old)
        samples = deepcopy(j.SAMPLES)
        samples["walks"].reverse()
        with self.assertRaisesRegex(ValueError, "return measurements"):
            j._collect(samples, self.sources, self.prior)
