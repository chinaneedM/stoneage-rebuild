"""Initial-site walks from controlled landings. No post-service assumptions."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_collection_walk as c


class CollectionWalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = c.source_scope()
        cls.sources = c._sources()

    def test_inbound_coverage_and_selected_floor(self):
        arrivals = self.doc["arrivals"]
        self.assertEqual(len(arrivals), 19)
        self.assertEqual(sum(r["return_trigger"] for r in arrivals), 11)
        item, = [r for r in arrivals if r["arrival"] == 2186]
        self.assertEqual((item["source"], item["landing"]), ([40, 6, 3], [6000, 32, 68]))
        self.assertEqual({r["arrival"] for r in arrivals}, {ref for ids in c.REFS.values() for ref in ids})
        self.assertFalse(any(self.doc["limits"].values()))

    def test_landing_is_a_start_not_an_executed_transfer(self):
        walks = [r for r in self.doc["routes"] if r["arrival"] is not None]
        self.assertEqual(len(walks), 20)
        for row in walks:
            source, = [r for r in self.doc["arrivals"] if r["arrival"] == row["arrival"]]
            self.assertEqual(source["landing"], row["start"])
            self.assertEqual(row["placements"], [])
            self.assertIsNone(row["from_site"])
            self.assertIsNone(row["facing_start"])
            self.assertEqual((tuple(row["stand"]), row["facing"]), c.STANDS[row["to_site"]])
            self.assertTrue(row["complete"])
        self.assertEqual([r["steps"] for r in walks if r["to_site"] == 13], [5, 5])
        distances = [r["steps"] for r in walks if r["to_site"] == 45]
        self.assertEqual((len(distances), min(distances), max(distances)), (16, 13, 41))

    def test_shared_actors_are_physical_keys(self):
        actors = {s["number"]: s["key"] for s in self.doc["sites"]}
        self.assertEqual(actors[151], ["sainasu/event/event15.create", 0])
        self.assertEqual(actors[152], ["sainasu/event/event15.create", 1])
        self.assertNotIn(16, actors)
        starts = [r for r in self.doc["routes"] if r["arrival"] == 1728]
        self.assertEqual([(r["to_site"], r["steps"]) for r in starts], [(151, 49), (152, 52)])
        a, b = [r for r in self.doc["routes"] if r["arrival"] is None]
        self.assertEqual((a["from_site"], b["from_site"]), (151, 152))
        self.assertEqual((a["stand"], a["start"]), (b["start"], b["stand"]))
        self.assertEqual((a["steps"], b["steps"], a["cardinal_steps"], b["cardinal_steps"]), (6, 6, 8, 8))
        self.assertNotEqual(a["walk_sha256"], b["walk_sha256"])

    def test_all_available_neighbors_face_the_designated_site(self):
        adjacency = self.doc["samples"]["adjacency"]
        self.assertEqual([len(r["free_and_facing"]) for r in adjacency], [7, 7, 5, 8])
        for site, controls in zip(self.doc["sites"], adjacency, strict=True):
            for x, y, direction in controls["free_and_facing"]:
                self.assertEqual(c.base.walk.front_cell(dict(xy=(x, y), direction=direction), 1),
                                 tuple(site["site"][1:]))
        self.assertEqual(adjacency[2]["region_sha256"], adjacency[3]["region_sha256"])

    def test_reject_foreign_landing_and_occupied_stand(self):
        rows, actors, _, edges, _ = self.sources
        blocked = actors.copy()
        blocked[c.STANDS[45][0]] = [("extra/event/hougyoku.create", 0)]
        with self.assertRaisesRegex(ValueError, "station"):
            c._sites(rows, blocked)
        changed = edges.copy()
        changed[2186] = changed[2186]._replace(destination=(31706, 1, 1))
        with self.assertRaisesRegex(ValueError, "invalid start"):
            list(c._plans(changed))

    def test_reject_swapped_local_walks(self):
        samples = deepcopy(self.doc["samples"])
        samples["walks"][-1], samples["walks"][-2] = samples["walks"][-2:]
        with self.assertRaisesRegex(ValueError, "measurements"):
            c._collect(samples, self.sources)
