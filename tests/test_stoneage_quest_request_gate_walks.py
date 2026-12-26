from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_walks as gate


class GateWalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = gate._sources()
        with patch.object(gate, "_sources", return_value=cls.sources):
            cls.data = gate.report()

    def test_stop_at_gate_and_two_separate_departures(self):
        counter, first, second = self.data["routes"]
        self.assertFalse(any(self.data["limits"].values()))
        self.assertEqual(counter["start"], [4000, 98, 85])
        self.assertEqual(counter["stand"], [10202, 21, 32])
        self.assertEqual(self.data["service"]["source"], [10202, 22, 32])
        self.assertEqual(self.data["service"]["target"], [10202, 21, 27])
        self.assertEqual(first["start"], self.data["service"]["target"])
        self.assertEqual(second["start"], first["start"])
        self.assertEqual((first["stand"], second["stand"]), ([2000, 55, 93], [1000, 56, 124]))
        self.assertNotEqual(counter["stand"], first["start"])
        self.assertFalse(set(counter["segments"]) & set(first["segments"] + second["segments"]))
        self.assertEqual(first["segments"][:3], second["segments"][:3])

    def test_directional_segments_and_totals(self):
        self.assertEqual(len(self.data["segments"]), 11)
        expected = (([1089, 1648, 1645], 2, 308, 461),
                    ([1643, 1641, 889, 866], 0, 566, 684),
                    ([1643, 1641, 889, 856], 2, 427, 610))
        for row, values in zip(self.data["routes"], expected, strict=True):
            self.assertEqual((row["refs"], row["facing"], row["steps"], row["cardinal_steps"]), values)
            legs = [self.data["segments"][i] for i in row["segments"]]
            self.assertEqual(legs[0]["start"], row["start"])
            self.assertEqual(legs[-1]["end"], row["stand"])
            self.assertIsNone(legs[-1]["landing"])
            self.assertEqual([s["ref"] for s in legs], row["refs"] + [None])
            for a, b in zip(legs, legs[1:]):
                self.assertEqual(a["landing"], b["start"])
                self.assertNotEqual(b["start"], b["end"])
            for field in ("steps", "cardinal_steps"):
                self.assertEqual(sum(s[field] for s in legs), row[field])

    def test_no_automatic_reverse_or_occupied_landing(self):
        _, actors, edges, _ = self.sources
        reverse = {1648: 1649, 1645: 1644, 1643: 1642, 1641: 1640}
        for seg in self.data["segments"]:
            ref = seg["ref"]
            if ref in reverse:
                self.assertEqual(tuple(seg["landing"]), edges[reverse[ref]].source)
            elif ref is not None:
                self.assertNotIn(tuple(seg["landing"]), actors)
        self.assertEqual(edges[889].destination, (100, 472, 630))
        self.assertEqual(edges[1641].destination, (1100, 96, 62))

    def test_wrong_side_occupancy_and_altered_edges_rejected(self):
        rows, actors, edges, service = self.sources
        with self.assertRaises(ValueError):
            gate._plans(rows, actors, edges, dict(service, target=[10202, 21, 33]))
        for point in (gate.LANDING, gate.crossing.GATE, edges[889].destination, (2000, 55, 93)):
            with self.subTest(point=point), self.assertRaises(ValueError):
                gate._plans(rows, {**actors, point: [("occupied", 0)]}, edges, service)
        for ref, changes in ((1642, dict(destination=(10202, 9, 8))), (1641, dict(condition="clock")),
                             (889, dict(destination=(200, 472, 630))), (1640, dict(condition="clock"))):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                gate._plans(rows, actors, {**edges, ref: edges[ref]._replace(**changes)}, service)

    def test_changed_sample_and_missing_private_inputs_rejected(self):
        with patch.object(gate, "_sources", return_value=self.sources):
            with patch.object(gate, "SAMPLES", gate.SAMPLES[::-1]), self.assertRaises(ValueError):
                gate.report()
            with TemporaryDirectory() as root, self.assertRaises(ValueError):
                gate.report(root)
