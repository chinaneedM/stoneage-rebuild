"""The two geometrically similar pairs belong to distinct event locations."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_quiz_walk as q


class QuizWalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = q.source_scope()
        cls.sources = q._sources()
        cls.edges = {row["ref"]: row for row in cls.doc["transfers"]}

    def test_distinct_owners_for_same_scripts(self):
        sites = self.doc["sites"]
        self.assertEqual([s["key"] for s in sites], [[q.CREATE, i] for i in (1, 2, 4, 5)])
        self.assertEqual([s["site"] for s in sites], [[f, x, 16] for f in (810, 850) for x in (29, 28)])
        self.assertEqual(len({s["block_sha256"] for s in sites}), 4)
        for a, b in zip(sites[:2], sites[2:], strict=True):
            self.assertEqual(a["script_sha256"], b["script_sha256"])
            self.assertNotEqual(a["stand"], b["stand"])
        self.assertEqual(self.doc["summary"]["adjacent_counts"], [7, 6, 7, 6])
        for site, row in zip(sites, self.doc["samples"]["adjacency"], strict=True):
            self.assertEqual(site["number"], row["number"])
            self.assertIn([*site["stand"][1:], site["facing"]], row["free_and_facing"])
            for x, y, d in row["free_and_facing"]:
                self.assertEqual(q.base.walk.front_cell(dict(xy=(x, y), direction=d), 1), tuple(site["site"][1:]))

    def test_no_implicit_cross_floor_leg(self):
        routes = self.doc["routes"]
        self.assertEqual([(r["from_site"], r["to_site"]) for r in routes], [(1, 2), (4, 5), (2, 1), (5, 4)])
        self.assertEqual(len({r["walk_sha256"] for r in routes}), 4)
        for r in routes:
            self.assertTrue(r["complete"])
            self.assertEqual(r["start"][0], r["stand"][0])
            self.assertEqual((tuple(r["start"]), r["facing_start"]), q.STANDS[r["from_site"]])
            self.assertEqual((tuple(r["stand"]), r["facing"]), q.STANDS[r["to_site"]])
            self.assertEqual((r["steps"], r["cardinal_steps"], r["placements"]), (1, 1, []))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_controlled_landings_remain_distinct(self):
        rows = self.doc["approaches"]
        self.assertEqual(len(rows), 12)
        self.assertEqual(len({r["walk_sha256"] for r in rows}), 12)
        for r in rows:
            self.assertIn(r["arrival"], q.REFS[r["stand"][0]])
            self.assertEqual(self.edges[r["arrival"]]["landing"], r["start"])
            self.assertEqual(r["placements"], [])
            self.assertEqual((r["steps"], r["cardinal_steps"]), (10, 10 + int(r["stand"][1] != r["start"][1])))
            self.assertIsNone(r["from_site"])
            self.assertTrue(r["complete"])

    def test_competing_returns_remain_reserved(self):
        self.assertEqual(len(self.edges), 24)
        self.assertEqual({ref for ref, e in self.edges.items() if not e["selected"]}, {3197, 3199})
        for chosen, other in ((3139, 3197), (3141, 3199)):
            a, b = self.edges[chosen], self.edges[other]
            self.assertEqual(a["source"], b["source"])
            self.assertNotEqual(a["block_sha256"], b["block_sha256"])
            self.assertEqual((a["landing"][0], b["landing"][0]), (809, 829))
            self.assertEqual(self.edges[other-1]["landing_trigger"], chosen)
        self.assertEqual([r["floors"] for r in self.doc["closed"]], [[809, 810], [849, 850]])

    def test_gate_prefixes_end_outside_service(self):
        rows = self.doc["prefixes"]
        self.assertEqual(len(rows), 6)
        self.assertEqual([(r["steps"], r["cardinal_steps"]) for r in rows], [(15, 20), (17, 21)]*3)
        for cut in self.doc["cuts"]:
            groups = [p for p in self.doc["samples"]["regions"] if p["floor"] == cut["floor"]]
            self.assertEqual(sorted(g["cells"] for g in groups), [34, 336])
            self.assertEqual(next(g["exits"] for g in groups if g["cells"] == 34), cut["unreachable_exits"])
            for r in [r for r in rows if r["arrival"] in cut["arrivals"]]:
                self.assertEqual(r["stand"], cut["stand"])
                self.assertEqual(r["start"], self.edges[r["arrival"]]["landing"])
                self.assertFalse(r["complete"])
                self.assertIsNone(r["to_site"])
                self.assertEqual(r["placements"], [])

    def test_reject_owner_swap_and_foreign_landing(self):
        rows, actors, _, edges, *_ = self.sources
        changed = actors.copy()
        changed[850, 29, 16] = [(q.CREATE, 1)]
        with self.assertRaisesRegex(ValueError, "station"):
            q._sites(rows, changed)
        edges = edges.copy()
        edges[3138] = edges[3138]._replace(destination=(850, 28, 27))
        with self.assertRaisesRegex(ValueError, "arrival floor"):
            list(q._plans(edges))

    def test_reject_collapsed_partition_or_swapped_samples(self):
        samples = deepcopy(self.doc["samples"])
        samples["walks"][0], samples["walks"][1] = samples["walks"][1], samples["walks"][0]
        with self.assertRaisesRegex(ValueError, "measurements"):
            q._collect(samples, self.sources)
        first, second = [p for p in samples["regions"] if p["floor"] == 809]
        first["exits"] += second["exits"]
        second["exits"] = []
        with self.assertRaisesRegex(ValueError, "partition"):
            q._closure(samples, self.sources[3], self.sources[4])
