"""Directed grid evidence for the two fixed villages and the shared field."""
from copy import deepcopy
from itertools import product
import unittest

from tools import stoneage_quest_request_villages as v


class VillageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = v.source_scope()
        cls.rows, cls.blocked, cls.edges = v._scope()

    def test_coverage(self):
        samples = self.doc["samples"]
        self.assertEqual({tuple(r[0]) for r in samples if r[1]},
                         set(product(range(911, 914), range(892, 900))) |
                         set(product(range(900, 908), range(908, 911))))
        self.assertEqual([r[2] for r in samples if not r[1]], [[29, 385, 24], [25, 385, 28]])
        self.assertEqual(len({r[-1] for r in samples}), 50)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_fixed_endpoints_and_distinct_routes(self):
        a, b = self.doc["routes"]
        self.assertEqual((a["start"], a["stand"]), ([1400, 70, 89], [1300, 19, 42]))
        self.assertEqual((b["start"], b["stand"]), (a["stand"], a["start"]))
        self.assertEqual((a["facing"], a["facing_start"], b["facing"], b["facing_start"]), (6,)*4)
        self.assertEqual([a["steps"], b["steps"]], [409, 409])
        self.assertNotEqual(a["walk_sha256"], b["walk_sha256"])
        self.assertEqual([a["placements"], b["placements"]], [[911, 892], [900, 908]])

    def test_directional_seams(self):
        self.assertEqual(v._segments(self.edges, 0, (911, 892)), (
            ((1400, 70, 89), (1400, 70, 116)), ((100, 258, 171), (100, 622, 190)),
            ((1300, 24, 59), (1300, 19, 42))))
        self.assertEqual(v._segments(self.edges, 1, (900, 908)), (
            ((1300, 19, 42), (1300, 23, 59)), ((100, 621, 190), (100, 258, 170)),
            ((1400, 70, 115), (1400, 70, 89))))
        for pair in ((900, 908), (911, 908), (892, 911)):
            with self.assertRaisesRegex(ValueError, "interrupted"):
                v._segments(self.edges, 0, pair)

    def test_avoid_the_entire_spawn_rectangle(self):
        area = v._footprint(self.rows[v.AREA, 0])
        self.assertEqual(len(area), 6216)
        self.assertTrue({(100, 230, 180), (100, 525, 200), (100, 400, 190)} <= area <= self.blocked)
        self.assertTrue(all(k not in self.blocked for k in v.STANDS))
        for edge in self.edges.values():
            self.assertIn(edge.source, self.blocked)
            self.assertNotIn(edge.destination, self.blocked)

    def test_unknown_spawn_geometry(self):
        row = deepcopy(self.rows[v.AREA, 0])
        row[7][0] += 1
        with self.assertRaisesRegex(ValueError, "bounds"):
            v._footprint(row)
        row[7], row[8] = None, [100, 100]
        with self.assertRaisesRegex(ValueError, "center"):
            v._footprint(row)

    def test_tampering_with_equal_totals(self):
        samples = deepcopy(self.doc["samples"])
        samples[0][2][0] -= 1
        samples[0][2][2] += 1
        with self.assertRaisesRegex(ValueError, "samples"):
            v._collect(samples)

    def test_unrelated_site_substitution(self):
        samples = deepcopy(self.doc["samples"])
        samples[0][0] = [912, 892]
        with self.assertRaisesRegex(ValueError, "samples"):
            v._collect(samples)
