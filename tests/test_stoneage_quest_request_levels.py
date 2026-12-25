"""Numeric receipts only. No live map, task location or traversal is inferred."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_levels as levels


class LevelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline = levels._reference()
        cls.data = levels._projection()

    def test_summary_and_private_receipt_digest_without_originals(self):
        with patch.object(levels, "sources", side_effect=AssertionError("private input")), \
                patch.object(levels.entry, "EntranceProbe", side_effect=AssertionError("unexpected execution")):
            summary = levels.verify_private(json.loads(json.dumps(self.data)))
        self.assertEqual(levels.digest(self.data), "8131974be27cd39e0f95c9938d4710fb15e1a35b68f2b65714fbc068caee5d54")
        self.assertEqual(summary, dict(levels=[69, 70], orders=2, runs=4, baseline=30, steps=44, windows=124,
                                       declines=44, other_differences=0, final_end=[4, 32, 33, 34, 41, 42],
                                       final_field17=22))

    def test_both_levels_preserve_distinct_physical_slots_and_intermediate_flags(self):
        runs = self.data["runs"]
        self.assertEqual([(r["level"], r["first_after_4"]) for r in runs], [(69, 41), (69, 32), (70, 41), (70, 32)])
        for field in ("trace_sha256", "compact_sha256"):
            self.assertEqual(len({r[field] for r in runs}), 4)
        for run in runs:
            level, first = run["level"], run["first_after_4"]
            name = "interlock_first" if first == 41 else "relay_first"
            items = [2735, 2606, 2605, 2604] if first == 41 else [2606, 2605, 2604, 2735]
            self.assertEqual(run["final"], [[[i, n] for i, n in enumerate(items, 5)],
                                           [], [4, 32, 33, 34, 41, 42], level, 22])
            rows = deepcopy(self.baseline[name])
            for row in rows:
                self.assertEqual(row["post"][3], 30)
                row["post"][3] = level
            self.assertEqual(rows[0]["post"], [[], [], [4], level, 20])
            self.assertEqual(rows[2 if first == 41 else 8]["post"][1], [41, 42])
            self.assertEqual(run["compact_sha256"], levels.digest(rows))
            self.assertEqual((run["steps"], run["windows"], run["declines"]), (11, 31, 11))

    def test_equal_terminal_state_cannot_hide_changed_intermediate_rows(self):
        name = "relay_first"
        baseline = self.baseline[name]
        for key, val in (("decline", 1), ("replies", [4, 1]), ("inserted", [19]), ("changes", []),
                         ("cleared", [6]), ("requested", [2604]), ("selected", []), ("headers", [])):
            rows = deepcopy([levels._at_level(row, 70) for row in baseline])
            rows[1][key] = val
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "step 2"):
                levels._record(name, 70, baseline, rows, levels.TRACE[70, 32])
        with self.assertRaises(ValueError):
            levels._at_level(levels._at_level(baseline[0], 69), 70)

    def test_incomplete_reordered_or_modified_receipts_are_rejected(self):
        with patch.object(levels, "_reference", return_value=self.baseline):
            for key in ("source", "missing", "swapped", "slot", "level", "final_level", "trace", "compact", "count"):
                data = deepcopy(self.data)
                runs = data["runs"]
                if key == "source":
                    data["previous_blob"] = "0" * 40
                elif key == "missing":
                    runs.pop()
                elif key == "swapped":
                    runs.reverse()
                elif key == "slot":
                    runs[0]["final"][0][1][0] = 5
                elif key == "level":
                    runs[0]["level"] = 69.0
                elif key == "final_level":
                    runs[0]["final"][3] = 70
                elif key in ("trace", "compact"):
                    runs[0][key + "_sha256"] = runs[2][key + "_sha256"]
                else:
                    runs[0]["declines"] = 10
                with self.subTest(key=key), self.assertRaises(ValueError):
                    levels.verify_private(data)
