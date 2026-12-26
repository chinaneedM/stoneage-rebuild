from unittest.mock import patch
import unittest

from tools import stoneage_quest_request_gate_client_reentry as gate


class ClientReentryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = gate.report()

    def test_idle_does_not_read_or_queue(self):
        self.assertEqual({r for r, _ in self.doc["idle"]}, {4257, 4258, 4271, 4272, 4303, 4305, 4310, 4311})
        self.assertTrue(all(v == [0]*4 for _, v in self.doc["idle"]))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_proposed_step_and_actual_terrain_are_distinct(self):
        steps = self.doc["steps"]
        self.assertEqual(len(steps), 23)
        self.assertTrue(all(row[-1] == [1, 1, 1, 0] for row in steps))
        blocked = [row for row in steps if not row[-2]]
        self.assertEqual(len(blocked), 7)
        self.assertTrue(all(not r[3] for r in blocked))
        self.assertEqual(sum(1 for r in steps if r[3] and r[4]), 8)

    def test_leave_return_and_neighbor(self):
        rows = self.doc["transitions"]
        pairs = [(a, b, r) for a, b, *_, r in rows]
        self.assertEqual(len(pairs), 12)
        self.assertEqual(sum(not b for _, b, _ in pairs), 5)
        self.assertEqual(sum(not a for a, _, _ in pairs), 5)
        self.assertEqual([(a, b) for a, b, _ in pairs if a and b], [(4303, 4305), (4305, 4303)])
        for _, b, outcome in pairs:
            self.assertEqual(outcome, [1, 1, 1, 0] if b else [0]*4)

    def test_real_deltas_are_mapped_to_client_directions(self):
        for a, b, p, q, d, _ in self.doc["transitions"]:
            self.assertEqual(gate.queue.VECTORS[d], (q[1]-p[1], q[2]-p[2]))
            self.assertEqual(p[0], q[0])

    def test_reject_partial_set(self):
        m, r, t = gate._inputs()
        with patch.object(gate, "_inputs", return_value=(m, r, t[:-1])), self.assertRaises(ValueError):
            gate.report()


if __name__ == "__main__":
    unittest.main()
