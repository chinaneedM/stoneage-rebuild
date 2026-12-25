"""Q16 directed route, component split, owner binding and replay checks."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_jaruga_walk as j


class JarugaWalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = j.source_scope()
        cls.sources = j._sources()
        cls.routes = cls.report["routes"]

    def test_five_stops_and_adjacent_facings(self):
        self.assertEqual([(r["from_site"], r["to_site"]) for r in self.routes],
                         [(3, 1), (1, 2), (2, 1), (1, 3)])
        stands = [([3300, 59, 75], 2), ([20508, 12, 12], 0),
                  ([20507, 31, 29], 2), ([20508, 12, 12], 0), ([3300, 59, 75], 2)]
        for i, leg in enumerate(self.routes):
            self.assertTrue(leg["complete"])
            self.assertEqual((leg["start"], leg["facing_start"]), stands[i])
            self.assertEqual((leg["stand"], leg["facing"]), stands[i+1])
        for site in self.report["sites"]:
            self.assertNotEqual(site["block_sha256"], site["q16_block_sha256"])
            self.assertEqual(site["key"], [j.EVENT, site["number"]-1])
            self.assertEqual(j.walk.front_cell(dict(xy=site["stand"][1:], direction=site["facing"]), 1),
                             tuple(site["site"][1:]))
        self.assertFalse(any(self.report["limits"].values()))

    def test_durations_and_directed_seams(self):
        self.assertEqual([r["steps"] for r in self.routes], [2262, 1063, 1063, 170])
        self.assertEqual([r["cardinal_steps"] for r in self.routes], [2412, 1120, 1120, 224])
        self.assertEqual(self.report["summary"], dict(steps=4558, cardinal_steps=4876, placements=31,
                                                     unique_placements=24, segments=35, unique_segments=28))
        for r in self.routes:
            legs = [self.report["segments"][i] for i in r["segment_ids"]]
            self.assertEqual(legs[0]["start"], r["start"])
            self.assertEqual(legs[-1]["end"], r["stand"])
            self.assertIsNone(legs[-1]["landing"])
            self.assertEqual([s["placement"] for s in legs[:-1]], r["placements"])
            self.assertTrue(all(s["landing"] == t["start"] for s, t in zip(legs, legs[1:])))
            self.assertEqual(sum(r["segment_steps"]), r["steps"])
            self.assertEqual(sum(r["segment_cardinal"]), r["cardinal_steps"])
            self.assertTrue(all(0 < a <= b for a, b in zip(r["segment_steps"], r["segment_cardinal"], strict=True)))

    def test_no_direct_shortcut_or_early_handoff(self):
        regions = self.report["samples"]["partitions"]
        self.assertEqual([r["floor"] for r in regions], list(range(20501, 20508)))
        self.assertEqual([len(r["groups"]) for r in regions], [2]*6 + [1])
        self.assertEqual([g["placements"] for g in regions[0]["groups"]], [[1841, 1842], [1844, 1851]])
        self.assertEqual(regions[-1]["groups"][0]["placements"], [1867, 1868])
        self.assertEqual(regions[-1]["groups"][0]["cells"], 1291)
        first = self.routes[0]
        self.assertEqual(first["placements"][:2], [1121, 1840])
        self.assertEqual(first["placements"][7:9], [1866, 1868])
        self.assertEqual(first["segment_steps"][8], 294)
        through = self.report["segments"][first["segment_ids"][8]]
        self.assertEqual(through["start"], [20507, 8, 53])
        self.assertEqual(through["end"], [20507, 56, 5])
        self.assertNotEqual(through["end"], self.routes[1]["stand"])

    def test_same_step_count_is_not_a_reverse_transfer(self):
        _, inbound, outbound, final = self.routes
        self.assertEqual(inbound["placements"], [1845, 1851, 1855, 1859, 1863, 1865, 1869])
        self.assertEqual(outbound["placements"], [1868, 1864, 1862, 1858, 1854, 1850, 1844])
        self.assertNotEqual(inbound["walk_sha256"], outbound["walk_sha256"])
        self.assertEqual(final["placements"], [1870, 1119])
        self.assertEqual(self.report["ordered_entrance"],
                         dict(selected=1844, excluded=1846, landing=[20508, 7, 24]))
        self.assertFalse(any(1846 in r["placements"] for r in self.routes))

    def test_invalid_seams(self):
        edges = self.sources[-1]
        for refs in ((1840, 1121), (1121, 1840, 1841), (1121, 1840, 1846), (1121, 1840)):
            with self.assertRaises(ValueError):
                j._legs((3, 1), refs, edges)

    def test_wrong_direction_or_occupied_stand(self):
        rows, actors, _, _ = self.sources
        changed = rows.copy()
        changed[j.EVENT, 0] = deepcopy(rows[j.EVENT, 0])
        changed[j.EVENT, 0][10] = 0
        with self.assertRaisesRegex(ValueError, "facing mismatch"):
            j._sites(changed, actors)
        occupied = actors.copy()
        occupied[3300, 59, 75] = [(j.EVENT, 1)]
        with self.assertRaisesRegex(ValueError, "occupied stand"):
            j._sites(rows, occupied)

    def test_tampered_sample_with_same_total(self):
        changed = deepcopy(self.report["samples"])
        changed["walks"][0][0][0] += 1
        changed["walks"][1][0][0] -= 1
        with self.assertRaisesRegex(ValueError, "static measurements"):
            j._collect(changed, self.sources)
        changed = deepcopy(self.report["samples"])
        changed["partitions"][0]["groups"][0]["placements"][1] = 1844
        with self.assertRaisesRegex(ValueError, "static measurements"):
            j._collect(changed, self.sources)
