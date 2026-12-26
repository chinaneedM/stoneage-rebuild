from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_order as order


class GateOrderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = order.report()
        cls.rows = cls.data["rows"]

    def test_both_list_orders_at_independently_verified_stands(self):
        near = [(3014, 16, 17, 0), (3014, 15, 17, 1), (3014, 15, 16, 2),
                (4014, 19, 17, 0), (4014, 18, 17, 1), (4014, 18, 16, 2)]
        self.assertEqual(len(self.rows), 14)
        for labels in ([1, 2], [2, 1]):
            rows = [r for r in self.rows if r["labels"] == labels]
            stands = [(r["site"][0], *r["stand"]) for r in rows if r["distance"] == 1]
            self.assertEqual(stands, near)
            self.assertEqual([r["stand"] for r in rows if r["distance"] == 2], [[16, 18, 0]])

    def test_silent_first_boundary_precedes_second_object_lookup(self):
        self.assertEqual(self.data["boundary_reply"], 0)
        for r in self.rows:
            a, b = r["labels"]
            visits = [["slot", 0], ["object", a], ["check", a], ["slot", a], ["boundary", a],
                      ["object", b], ["check", b], ["slot", b], ["boundary", b]]
            self.assertEqual(r["scans"]["area"][0], [49, [1, 1], visits])
            if r["distance"] == 1:
                self.assertEqual(r["scans"]["facing"][0], [2, [1, 1], visits])

    def test_missing_slot_and_failed_check_are_distinct(self):
        for r in self.rows:
            a, b = r["labels"]
            for mode, scans in r["scans"].items():
                if mode == "facing" and r["distance"] == 2:
                    continue
                empty, blocked = scans[1:3]
                self.assertEqual(empty[1], [1, 1])
                self.assertEqual(blocked[1], [0, 1])
                self.assertIn(["slot", a], empty[2])
                self.assertNotIn(["slot", a], blocked[2])
                for events in (empty[2], blocked[2]):
                    self.assertEqual([n for k, n in events if k == "boundary"], [b])

    def test_turning_away_or_two_cell_stand_excludes_directional_list(self):
        miss = [2, [], [["slot", 0]]]
        for r in self.rows:
            area, facing = r["scans"]["area"], r["scans"]["facing"]
            self.assertEqual(area[3], area[0])
            self.assertEqual(facing[3], miss)
            if r["distance"] == 2:
                self.assertEqual(facing, [miss]*4)

    def test_counts_and_scope(self):
        self.assertEqual([self.data[k] for k in ("trials", "checks", "passed", "boundaries")],
                         [112, 184, 158, 132])
        self.assertEqual(self.data["trials_by_boundary_count"], [20, 52, 40])
        self.assertIsNone(self.data["selected"])
        self.assertFalse(any(self.data["limits"].values()))
        self.assertNotIn(order.overlap.TALK, order._Dispatch.native_functions)

    def test_altered_event_order_check_results_or_claim_rejected(self):
        prior = order.overlap.report()
        for fault in ("stop", "reverse", "check", "claim"):
            rows = deepcopy(self.rows)
            _, results, events = rows[0]["scans"]["area"][0]
            if fault == "stop":
                del events[5:]
            elif fault == "reverse":
                events[4], events[5] = events[5], events[4]
            elif fault == "check":
                results[0] = 0
            else:
                rows[0]["selected"] = 1
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                order._check(rows, prior)

    def test_missing_inputs_or_changed_speech_domain_rejected(self):
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            order.report(td)
        with patch.object(order, "MODES", {"area": b"a"}), self.assertRaises(ValueError):
            order.report()
