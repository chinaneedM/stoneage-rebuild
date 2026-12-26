from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_overlap as overlap


class GateOverlapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = overlap.report()

    def test_loader_keeps_both_bindings_in_either_order(self):
        self.assertEqual(self.report["create_file_rows"], 12)
        self.assertFalse(any(self.report["limits"].values()))
        self.assertIsNone(self.report["selected"])
        first, second, third, last = self.report["orders"]
        for a, b in ((first, third), (second, last)):
            self.assertEqual(a["floor"], b["floor"])
            self.assertEqual(a["labels"], [1, 2])
            self.assertEqual(b["labels"], [2, 1])
            self.assertEqual(a["trials"], b["trials"])
        self.assertEqual([r["indices"] for r in self.report["orders"]], [[2, 8], [3, 10], [4, 10], [6, 11]])

    def test_zero_delay_requires_positive_delta_and_cap_is_per_record(self):
        self.assertEqual((self.report["delay"], self.report["cap_per_record"]), (0, 1))
        for row in self.report["orders"]:
            same_tick, ready, high_draw, blocked, first_full, second_full = row["trials"]
            self.assertEqual(same_tick, [0, []])
            self.assertEqual(ready, [2, [0, 1]])
            self.assertEqual(high_draw, ready)
            self.assertEqual(blocked, [2, []])
            self.assertEqual(first_full, [1, [1]])
            self.assertEqual(second_full, [1, [0]])

    def test_distinct_object_labels_share_a_cell_but_repeat_is_rejected(self):
        for row in self.report["orders"]:
            returns, labels = row["list_fixture"]
            self.assertEqual(returns, [1, 1, 0])
            self.assertEqual(labels, row["labels"])
        self.assertEqual(self.report["static_talk_loops"], 2)
        self.assertFalse(self.report["limits"]["dispatcher_executed"])

    def test_reachable_facing_controls_do_not_pick_a_script(self):
        self.assertEqual(self.report["tested_orientations"], 512)
        near = [[1, 4, 0], [1, 5, 1], [1, 6, 2]]
        for room in self.report["rooms"]:
            first, alternate = room["passed"]
            self.assertEqual(first, alternate)
            self.assertEqual(first[:3], near)
            self.assertTrue(all(v in room["rays"] for v in first))
        south, other = self.report["rooms"]
        self.assertEqual(south["passed"][0][3:], [[2, 4, 0]])
        self.assertEqual(other["passed"][0], near)
        self.assertNotIn([2, 7, 3], other["rays"])

    def test_reject_invented_priority_or_changed_trial(self):
        for fault in ("single", "order", "blocked", "turn", "claim"):
            data = deepcopy(overlap._expected())
            if fault == "single":
                data["orders"][0]["labels"].pop()
            elif fault == "order":
                data["orders"][1]["list_fixture"][1].reverse()
            elif fault == "blocked":
                data["orders"][2]["trials"][3][1].append(0)
            elif fault == "turn":
                data["rooms"][0]["passed"][1].pop()
            else:
                data["selected"] = 1
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                overlap._check(data)

    def test_missing_inputs_and_altered_trial_domain_fail(self):
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            overlap.report(td)
        with patch.object(overlap, "TRIALS", overlap.TRIALS[1:]), self.assertRaises(ValueError):
            overlap.report()
