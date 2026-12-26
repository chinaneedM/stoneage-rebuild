from collections import Counter
from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_listener as gate


class GateListenerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = gate.report()
        cls.rows = cls.data["rows"]

    def test_shared_registry_without_window_execution(self):
        self.assertEqual([self.data[k] for k in ("role", "slots", "talk_slot", "reply_slot")], [26, 19, 8, 15])
        self.assertEqual(self.data["bound"], [0, 5, 6, 8, 15])
        self.assertIn(gate.BUILD, gate._Bound.native_functions)
        self.assertNotIn(gate.SLOTS[8], gate._Bound.native_functions)
        self.assertIn(gate.SLOTS[8], gate._Listener.native_functions)
        self.assertFalse({gate.WINDOW, gate.CONNECTION, gate.SLOTS[15], "__CHAR_setWorkInt"}
                         & gate._Listener.native_functions)
        self.assertIsNone(self.data["selected"])
        self.assertFalse(any(self.data["limits"].values()))

    def test_reversed_order_first_listener_stops_differ_independently(self):
        self.assertEqual(len(self.rows), 14)
        for direct, reverse in zip(self.rows[:7], self.rows[7:], strict=True):
            self.assertEqual(direct[:2], reverse[:2])
            self.assertEqual(direct[2], [1, 2])
            self.assertEqual(reverse[2], [2, 1])
            for i in (0, 1):
                x, y = direct[3][i], reverse[3][i]
                self.assertEqual(x[0], y[0])
                if i == 1 and direct[1] == [16, 18, 0]:
                    self.assertEqual(x, [2, None, 0, [], [], "return"])
                    self.assertEqual(y, x)
                    continue
                self.assertEqual(x[1:], [1, 1, [0], [96, 87, 89], "before_window_selection"])
                self.assertEqual(y[1:], [2, 1, [], [96], "before_connection_lookup"])

    def test_turned_away_area_reads_no_argument_and_facing_misses(self):
        for _, _, labels, scans in self.rows:
            ordinary, _, turned, missed = scans
            self.assertEqual(turned, [ordinary[0], labels[0], 0, [], [96], "return"])
            self.assertEqual(missed, [2, None, 0, [], [], "return"])

    def test_trial_counts_and_first_object_cell(self):
        tests = [trial for *_, trials in self.rows for trial in trials]
        self.assertEqual(len(tests), self.data["trials"])
        self.assertEqual(len(tests), 56)
        self.assertEqual(Counter(t[-1] for t in tests),
                         {"return": 30, "before_window_selection": 13, "before_connection_lookup": 13})
        self.assertEqual(sum(t[1] is None for t in tests), 16)
        self.assertEqual(sum(t[2] for t in tests), 26)
        self.assertEqual([r[3][0][0] for r in self.rows[:7]], [24, 31, 32, 23, 24, 31, 32])

    def test_changed_role_order_or_external_claim_fails(self):
        prior = gate.order.report()
        for index, value in ((0, 49), (1, 2), (2, 0), (3, [1]), (4, [96]), (5, "window_opened")):
            rows = deepcopy(self.rows)
            rows[0][3][0][index] = value
            with self.subTest(index=index), self.assertRaises(ValueError):
                gate._check(rows, prior)
        with patch.dict(gate.SLOTS, {8: gate.SLOTS[15]}), self.assertRaises(ValueError):
            gate.report()

    def test_missing_private_input_rejected(self):
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            gate.report(td)
