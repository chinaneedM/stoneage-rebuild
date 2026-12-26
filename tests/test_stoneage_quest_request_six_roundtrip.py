from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_six_roundtrip as paths


class SixRoundtripTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = paths._sources()
        cls.prior = paths.approach.report()
        cls.report = paths.report()

    def test_four_independent_routes(self):
        routes = self.report["routes"]
        self.assertEqual([(r["direction"], r["placements"], r["segment_steps"], r["steps"], r["cardinal_steps"])
                          for r in routes],
                         [("out", [1823, 1087], [47, 264, 75], 386, 528),
                          ("out", [1825, 1087], [47, 262, 75], 384, 526),
                          ("back", [1089, 1822], [76, 263, 47], 386, 528),
                          ("back", [1089, 1824], [76, 261, 47], 384, 526)])
        self.assertEqual(len({r["walk_sha256"] for r in routes}), 4)
        self.assertEqual(len(self.report["segments"]), 10)
        self.assertEqual(paths.digest(self.report["samples"]), paths.SAMPLE_HASH)
        self.assertFalse(any(self.report["limits"].values()))
        for r in routes:
            stands = [[20401, 12, 14], [4000, 71, 98]]
            self.assertEqual([r["start"], r["stand"]], stands if r["direction"] == "out" else stands[::-1])
            self.assertEqual((r["facing_start"], r["facing"], r["complete"]), (0, 0, True))
            self.assertEqual(sum(r["segment_cardinal"]), r["cardinal_steps"])
            legs = [self.report["segments"][i] for i in r["segment_ids"]]
            self.assertEqual([s["placement"] for s in legs], [*r["placements"], None])
            self.assertEqual([s["landing"] for s in legs[:-1]], [s["start"] for s in legs[1:]])

    def test_village_lands_next_to_exit_and_dungeon_walks_off_trigger(self):
        _, actors, edges, _ = self.sources
        self.assertEqual(edges[1087].destination, (4000, 103, 55))
        self.assertEqual(edges[1089].source, (4000, 104, 55))
        self.assertEqual(edges[1089].destination, (200, 304, 599))
        self.assertEqual(edges[1087].source, (200, 303, 599))
        for route in paths._plans(actors, edges):
            for previous, nxt in zip(route, route[1:]):
                self.assertNotEqual(nxt[0], nxt[1])
                if previous[2] in paths.RECIPROCAL:
                    self.assertEqual(nxt[0], edges[paths.RECIPROCAL[previous[2]]].source)
                else:
                    self.assertNotIn(nxt[0], actors)

    def test_no_occupied_landing_timed_transfer_or_shifted_trigger(self):
        _, actors, edges, _ = self.sources
        with self.assertRaises(ValueError):
            paths._plans({**actors, edges[1087].destination: [(paths.EVENT, 1)]}, edges)
        for ref, change in ((1823, dict(destination=edges[1824].source)), (1089, dict(condition="M")),
                            (1089, dict(source=paths.STANDS[1]))):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                paths._plans(actors, {**edges, ref: edges[ref]._replace(**change)})

    def test_wrong_direction_occupied_stand_or_swapped_script(self):
        rows, actors, _, _ = self.sources
        self.assertEqual([s["site"] for s in self.report["sites"]], [[20401, 12, 13], [4000, 71, 97]])
        self.assertEqual(self.report["samples"]["adjacent"], [[0, 1, 2, 4, 5, 6, 7], [0, 1, 2, 3, 4, 5, 6]])
        key = paths.EVENT, 1
        with self.assertRaises(ValueError):
            paths._sites(rows, {**actors, paths.STANDS[1]: [key]})
        for index, value in ((10, 3), (15, rows[paths.EVENT, 0][15])):
            row = list(rows[key])
            row[index] = value
            with self.subTest(index=index), self.assertRaises(ValueError):
                paths._sites({**rows, key: row}, actors)

    def test_shared_entrance_or_field_occupancy_drift(self):
        rows, actors, edges, sites = self.sources
        prior = deepcopy(self.prior)
        segment = self.report["segments"][-1]
        prior["samples"][prior["segments"].index(segment)][0][1] = "0"*64
        with self.assertRaises(ValueError):
            paths._collect(self.sources, prior)
        actors = dict(actors)
        del actors[200, 479, 507]
        with self.assertRaises(ValueError):
            paths._collect((rows, actors, edges, sites), self.prior)

    def test_remeasurement_rejects_swapped_equal_lengths_or_blocked_facing(self):
        for swap in (True, False):
            changed = deepcopy(self.report["samples"])
            if swap:
                walks = changed["walks"]
                walks[0], walks[3] = walks[3], walks[0]
            else:
                changed["adjacent"][1].remove(0)
            with patch.object(paths, "_measure", return_value=changed), self.assertRaises(ValueError):
                paths._collect(self.sources, self.prior, ".")

    def test_missing_source_cannot_use_stored_samples(self):
        with patch.object(paths, "checked", side_effect=ValueError("missing source")), \
                self.assertRaisesRegex(ValueError, "missing source"):
            paths._collect(self.sources, self.prior, ".")
