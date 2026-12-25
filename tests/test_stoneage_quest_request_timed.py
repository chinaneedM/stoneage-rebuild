"""Check raw direction, timing and price operands without enabling travel."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_timed as timed


class TimedSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = timed.source_scope()
        cls.entries = cls.report["timed"]
        cls.returns = cls.report["returns"]
        cls.paid = cls.report["paid"]

    def test_time_field_and_warp_tail_are_distinct(self):
        self.assertEqual([(s["placement"], s["tail"], s["source"]) for s in self.entries], [
            (2786, "A", [400, 97, 119]), (2788, "M", [400, 98, 119]),
            (2789, "M", [400, 97, 120]), (2791, "M", [400, 96, 119]),
            (2843, "N", [400, 87, 101])])
        self.assertEqual([s["target"] for s in self.entries], [[41, 11, 8]] * 4 + [[42, 11, 8]])
        self.assertEqual([s["time"] for s in self.entries + self.returns + self.paid], [0] * 10)

    def test_two_return_directions_keep_both_identical_41_records(self):
        self.assertEqual([s["placement"] for s in self.returns], [2787, 2790, 2844])
        self.assertTrue(all(s["tail"] is None for s in self.returns))
        self.assertEqual([s["source"] for s in self.returns], [[41, 11, 8]] * 2 + [[42, 11, 8]])
        self.assertEqual([s["target"] for s in self.returns], [[400, 97, 120]] * 2 + [[400, 87, 101]])
        first, duplicate, _ = self.returns
        self.assertNotEqual(first["key"], duplicate["key"])
        self.assertEqual(first["block_sha256"], duplicate["block_sha256"])

    def test_empty_free_field_does_not_erase_price(self):
        self.assertEqual([s["source"] for s in self.paid], [[40, 12, 18], [40, 1, 8]])
        self.assertEqual([s["target"] for s in self.paid], [[31501, 32, 2], [31401, 92, 27]])
        self.assertEqual([s["key"][1] for s in self.paid], [2, 0])
        self.assertEqual([s["path"] for s in self.paid], list(timed.PAID))
        for site in self.paid:
            self.assertEqual(site["money"], 300)
            self.assertTrue(site["free_empty"] and site["confirmation_required"])
            self.assertEqual(site["template"], 11)

    def test_projection_rejects_drift_even_for_another_observed_letter(self):
        for index, field, value in ((0, "tail", "M"), (1, "time", 1), (6, "tail", "A"),
                                    (7, "target", [400, 97, 120]), (8, "money", 99), (9, "free_empty", False)):
            rows = deepcopy(self.entries + self.returns + self.paid)
            rows[index][field] = value
            with self.assertRaisesRegex(ValueError, "projection"):
                timed._projection(rows)

    def test_reject_overstated_return_time(self):
        wrong = (2787, timed.FIRST, 1, "A")
        with patch.object(timed, "RETURNS", (wrong, *timed.RETURNS[1:])), self.assertRaisesRegex(ValueError, "direction"):
            timed.source_scope()

    def test_private_numeric_filter_rejects_missing_or_changed_terms(self):
        sample = b"WARP:123,4,5\nMONEY:300\nFREE:\n"
        self.assertEqual(timed._paid_fields(sample), dict(target=[123, 4, 5], money=300, free_empty=True))
        for changed in (sample.replace(b"300", b"99"), sample.replace(b"FREE:", b"FREE:1"),
                        sample.replace(b"FREE:\n", b""), sample + b"FREE:"):
            with self.assertRaises(ValueError):
                timed._paid_fields(changed)

    def test_public_report_has_no_clock_or_execution_claim(self):
        self.assertEqual(self.report, json.loads(json.dumps(self.report)))
        self.assertFalse(any(self.report["limits"].values()))
        self.assertEqual(self.report["projection_sha256"], timed.PROJECTION_SHA256)


if __name__ == "__main__":
    unittest.main()
