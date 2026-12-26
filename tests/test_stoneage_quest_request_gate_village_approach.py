import unittest
from unittest.mock import patch
from tools import stoneage_quest_request_gate_village_approach as gate


class VillageApproachTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = gate.report()
        cls.rows = cls.doc["rows"]

    def test_different_paths_share_five_last_steps(self):
        self.assertEqual(len(self.rows), 8)
        self.assertEqual({(r["birth"], r["initial_exit"]) for r in self.rows}, {(3, 4257), (4, 4303)})
        self.assertEqual([r["length"] for r in self.rows], [16, 21, 18, 24, 26, 30, 24, 27])
        self.assertEqual(len({(r["gate"], tuple(r["last_free"])) for r in self.rows}), 5)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_two_approaches_to_4309(self):
        a, b = [r for r in self.rows if r["gate"] == 4309]
        self.assertEqual((a["last_free"], b["last_free"]), ([4000, 57, 94], [4000, 57, 93]))
        self.assertEqual((a["client_direction"], b["client_direction"]), (2, 1))
        self.assertEqual((a["last_step"][0][1], b["last_step"][0][1]), ([1, 1, 1], [1]))

    def test_both_markers_survive(self):
        for row in self.rows:
            step, other, counts, reads = row["last_step"]
            self.assertEqual((counts, reads, step[2], step[4], step[6]), ([1, 0], 0, None, [], "before_encounter"))
            self.assertEqual(step[5][1:], [2])
            self.assertEqual(sorted([step[5][0], *other]), [0, 1])
            self.assertEqual(gate.walker._point(row["last_free"], step[0]), tuple(step[3]))
            self.assertEqual(gate.client.VECTORS[row["client_direction"]], gate.walker.DIRECTIONS[step[0]])

    def test_offsets_are_only_clock_samples(self):
        for r in self.rows:
            expected = [3706, 4918] if r["gate"] in (4267, 4306) else [0, 1068, 1069, 1596, 4919, 5399]
            self.assertEqual(r["queued_offsets"], expected)

    def test_route_drift_rejected(self):
        with patch.dict(gate.SAMPLES, {4270: [(17, 0), (24, 0)]}), self.assertRaises(ValueError):
            gate.report()


if __name__ == "__main__":
    unittest.main()
