import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_client_queue as gate


class QueueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = gate.report()
        cls.rows = {r["ref"]: r for r in cls.doc["rows"]}

    def test_eight_inputs_with_no_real_movement(self):
        self.assertEqual(len(self.rows), 20)
        self.assertEqual(set(gate.VECTORS), {(x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y})
        self.assertEqual(self.doc["counts"], dict(pending=864, other_branch=736,
                                                  next_second_outside=112, extra_phase=80))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_activation_holds_then_reaches_call_site(self):
        for r in self.rows.values():
            self.assertEqual(len(r["trials"]), 10)
            for _, _, pending, held, before, rechecks, _ in r["trials"]:
                self.assertEqual((held, before, rechecks), (pending, pending, 0))
                if r["ref"] in gate.NORMAL:
                    self.assertEqual(pending, 1)

    def test_only_one_closing_boundary_per_timed_point(self):
        for r in self.rows.values():
            changes = [t[0] for t in r["trials"] if t[2] and not t[-1]]
            self.assertEqual(changes, {3: [], 6: [4918], 7: [1596], 8: [3705]}[r["code"]])

    def test_village_a_waits_even_in_extra_range(self):
        for ref in (4270, 4309):
            trials = {t[0]: t[2:] for t in self.rows[ref]["trials"]}
            self.assertEqual(trials[1069], [1, 1, 1, 0, 1])
            self.assertEqual(trials[1596], [1, 1, 1, 0, 0])
            self.assertEqual(trials[1597], [0, 0, 0, 0, 0])

    def test_control_drift_or_missed_queue_rejected(self):
        with patch.object(gate, "NORMAL", gate.NORMAL[:-1]), self.assertRaises(ValueError):
            gate.report()
        with patch.object(gate.window, "_model", return_value=0), self.assertRaises(ValueError):
            gate.report()


if __name__ == "__main__":
    unittest.main()
