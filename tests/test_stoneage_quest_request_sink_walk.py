"""Q40 service and occupied-cell stops stay separate from handoffs."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_sink_walk as sink


class SinkWalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = sink.source_scope()
        cls.sources = sink._sources()

    def test_three_sites_and_no_completed_journey(self):
        self.assertEqual([(s["number"], s["key"][1], s["site"]) for s in self.doc["sites"]],
                         [(7, 12, [5106, 26, 15]), (1, 1, [20309, 46, 45]), (2, 2, [30016, 26, 30])])
        for row in self.doc["routes"]:
            first, last = row["from_site"], row["to_site"]
            self.assertEqual((tuple(row["start"]), row["facing_start"]), sink.STANDS[first])
            self.assertEqual((tuple(row["stand"]), row["facing"]), sink.STOPS[first])
            self.assertNotEqual(tuple(row["stand"]), sink.STANDS[last][0])
            self.assertFalse(row["complete"])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_ordinary_field_connector_and_prior_client_segment(self):
        p = self.doc["routes"][0]
        self.assertEqual(p["placements"], [3905, 3878, 3929, 3922, 3919, 3925, 3863, 2144, 2183])
        self.assertEqual((p["steps"], p["cardinal_steps"]), (717, 969))
        self.assertEqual((p["stand"], p["facing"]), ([40, 12, 17], 4))
        self.assertEqual(self.doc["samples"]["partitions"]["field_cells"], [10768, 35379])
        legs = [self.doc["segments"][i] for i in p["segment_ids"]]
        self.assertTrue(all(a["landing"] == b["start"] for a, b in zip(legs, legs[1:])))
        self.assertEqual([r["source"] for r in legs], ["server"]*9 + ["prior_client_observation"])
        self.assertEqual(legs[-2]["end"], [31301, 10, 103])
        self.assertEqual(legs[-1]["start"], [40, 12, 1])
        self.assertEqual(sum(p["segment_steps"][:-1]), 701)
        self.assertEqual(p["segment_steps"][-1], 16)

    def test_inner_and_outer_guard_stops(self):
        p = self.doc["routes"][1]
        self.assertEqual((p["steps"], p["placements"], p["stand"]), (3, [], [20309, 43, 47]))
        approaches = self.doc["independent_approaches"]
        self.assertEqual([(r["arrival"], r["steps"], r["stand"]) for r in approaches],
                         [(1814, 25, [20309, 43, 49]), (2017, 32, [30016, 26, 67]),
                          ("corridor/2944", 31, [30016, 26, 67])])
        self.assertFalse(any(r["complete"] for r in approaches))
        a, b = self.doc["samples"]["partitions"]["station_partitions"]
        self.assertEqual((a["adjacent_stands"], a["station_cells"], a["arrival_cells"]), (8, 39, 144))
        self.assertEqual((b["adjacent_stands"], b["station_cells"], b["arrival_cells"]), (4, 386, 165))
        self.assertEqual((a["explicit_time"], b["explicit_time"]), (None, 60000))
        self.assertEqual((a["outgoing_refs"], b["outgoing_refs"]), ([], [2026, 2027]))

    def test_floor_profiles_cover_event_four_and_both_gaps(self):
        counts = {(r["origin_floor"], r["target_floor"]): [p["floors"] for p in r["profiles"]]
                  for r in self.doc["reachability"]}
        self.assertEqual(counts, {(10204, 5106): [233, 243], (2000, 5106): [232, 242],
                                  (5106, 20309): [86, 88], (20309, 30016): [232, 242],
                                  (5106, 30016): [86, 88]})
        self.assertFalse(any(r["connected"] for r in self.doc["reachability"]))

    def test_reject_ambiguous_placement_and_forged_approach(self):
        edges = self.sources[3].copy()
        edges[2183] = edges[2183]._replace(source=(31706, 35, 60))
        with self.assertRaisesRegex(ValueError, "interrupted approach"):
            sink._legs(edges)
        row = deepcopy(self.doc["client_approach"])
        row["stand"][0] = 20309
        with self.assertRaisesRegex(ValueError, "coverage"):
            sink._collect(self.doc["samples"], self.sources, row)

    def test_reject_missing_guard_and_equal_length_reassignment(self):
        rows, actors = self.sources[:2]
        changed = actors.copy()
        del changed[30016, 26, 66]
        with self.assertRaisesRegex(ValueError, "guard binding"):
            sink._sites(rows, changed)
        samples = deepcopy(self.doc["samples"])
        samples["walks"][0][0][0] += 1
        samples["walks"][1][0][0] -= 1
        with self.assertRaisesRegex(ValueError, "measurements"):
            sink._collect(samples, self.sources, self.doc["client_approach"])
