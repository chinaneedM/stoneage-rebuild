from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_seventeen_approach as paths


class SeventeenApproachTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = paths._sources()
        cls.prior = paths.approach.report()
        cls.report = paths.report()

    def test_walk_ends_before_gate(self):
        r = self.report["route"]
        self.assertTrue(r["complete"])
        self.assertEqual((r["start"], r["facing_start"]), ([20801, 12, 63], 2))
        self.assertEqual((r["stand"], r["facing"]), ([20807, 10, 37], 2))
        self.assertEqual(self.report["gate"], [20807, 11, 37])
        self.assertEqual(r["placements"], [1182, 1184, 1186, 1188, 1190, 1192])
        self.assertEqual(r["landings"], [[20802, 10, 3], [20803, 21, 7], [20804, 33, 4],
                                          [20805, 36, 3], [20806, 46, 32], [20807, 5, 38]])
        self.assertEqual(r["segment_steps"], [135, 81, 74, 53, 118, 116, 6])
        self.assertEqual(r["segment_cardinal"], [173, 102, 89, 61, 146, 144, 6])
        self.assertEqual((r["steps"], r["cardinal_steps"]), (583, 721))
        self.assertFalse(any(self.report["limits"].values()))

    def test_landing_requires_walk_and_only_return_touches_near_side(self):
        _, actors, edges, _ = self.sources
        self.assertEqual(actors[20807, 23, 25], paths.WINDOW)
        segments = self.report["segments"]
        for s, nxt in zip(segments, segments[1:]):
            self.assertEqual(s["landing"], list(edges[s["placement"] + 1].source))
            self.assertEqual(nxt["start"], s["landing"])
            self.assertNotEqual(nxt["start"], nxt["end"])
        self.assertIsNone(segments[-1]["placement"])
        self.assertIsNone(segments[-1]["landing"])
        samples = self.report["samples"]
        self.assertEqual(paths.digest(samples), paths.SAMPLE_HASH)
        self.assertEqual((samples["touching"], samples["cells"], samples["adjacent"]),
                         ([1193], 65, [0, 1, 2, 3, 7]))

    def test_reject_wrong_facing_occupied_stand_and_other_side(self):
        rows, actors, edges, gate = self.sources
        with patch.object(paths, "FACING", 0), self.assertRaises(ValueError):
            paths._legs(self.sources)
        with self.assertRaises(ValueError):
            paths._legs((rows, {**actors, paths.STAND: paths.WINDOW}, edges, gate))
        with patch.object(paths, "STAND", tuple(gate["target"])), self.assertRaises(ValueError):
            paths._legs(self.sources)

    def test_timed_or_moved_return_trigger(self):
        rows, actors, edges, gate = self.sources
        for ref, change in ((1188, dict(condition="M")), (1193, dict(source=paths.STAND)),
                            (1182, dict(destination=edges[1185].source))):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                paths._legs((rows, actors, {**edges, ref: edges[ref]._replace(**change)}, gate))

    def test_wrong_arrival_or_missing_occupant(self):
        prior = deepcopy(self.prior)
        prior["routes"][-1]["stand"][1] += 1
        with self.assertRaises(ValueError):
            paths._collect(self.sources, prior, paths.SAMPLES)
        rows, actors, edges, gate = self.sources
        actors = dict(actors)
        del actors[20807, 23, 25]
        with self.assertRaises(ValueError):
            paths._collect((rows, actors, edges, gate), self.prior, paths.SAMPLES)

    def test_changed_walk_or_spurious_access_to_far_side(self):
        for key, value in (("walks", []), ("adjacent", [1, 3]), ("touching", [1177, 1193])):
            samples = {**paths.SAMPLES, key: value}
            with self.subTest(key=key), self.assertRaises(ValueError):
                paths._collect(self.sources, self.prior, samples)

    def test_missing_source_stops_private_replay(self):
        with patch.object(paths, "checked", side_effect=ValueError("missing source")), \
                self.assertRaisesRegex(ValueError, "missing source"):
            paths.report(".")
