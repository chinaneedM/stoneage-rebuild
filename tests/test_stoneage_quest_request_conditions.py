"""The public comparison is finite and has no WarpMan side effects."""
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_conditions as conditions


class RequestConditionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = conditions.source_scope()
        cls.gates = cls.report["gates"]
        cls.cases = {(r["level"], r["end4"], r["item2758"]): r["free_match"]
                     for r in cls.report["cases"]}

    def test_exact_sites_and_destinations(self):
        self.assertEqual(json.loads(json.dumps(self.report)), self.report)
        self.assertEqual([g["key"] for g in self.gates], [
            ["genout/genou.create", 54], ["genout/genou.create", 59], ["genout/11100npc.create", 6]])
        self.assertEqual([g["source"] for g in self.gates], [[100, 278, 325], [11206, 5, 42], [100, 443, 127]])
        self.assertEqual([g["target"] for g in self.gates], [[11201, 29, 79], [11206, 5, 34], [11101, 33, 29]])
        self.assertFalse(any(self.report["limits"].values()))

    def test_exclusive_level_and_event_boundaries(self):
        self.assertEqual(len(self.cases), 20)
        for end4 in (False, True):
            for item in (False, True):
                self.assertEqual(self.cases[0, end4, item], [False, False, False])
                for level in (1, 30, 69):
                    self.assertEqual(self.cases[level, end4, item], [False, False, True])
                self.assertEqual(self.cases[70, end4, item], [end4, True, True])

    def test_item_deletion_field_is_separate(self):
        self.assertEqual([g["money"] for g in self.gates], [-1, -1, None])
        self.assertEqual([g["del_item"] for g in self.gates], [None, 2758, None])
        self.assertEqual([g["condition_items"] for g in self.gates], [[], [], []])
        for (level, end4, item), result in self.cases.items():
            self.assertEqual(result, self.cases[level, end4, not item])

    def test_public_hash_rejects_lower_bound_drift(self):
        first, *rest = conditions.GATES
        changed = (*first[:3], 68, *first[4:])
        with patch.object(conditions, "GATES", (changed, *rest)), self.assertRaisesRegex(ValueError, "projection"):
            conditions.source_scope()

    def test_different_source_cannot_rebind_destination(self):
        first, *rest = conditions.GATES
        changed = (*first[:2], (11215, 9, 16), *first[3:])
        with patch.object(conditions, "GATES", (changed, *rest)), self.assertRaisesRegex(ValueError, "projection"):
            conditions.source_scope()

    def test_numeric_filter_uses_only_the_single_exact_comparison(self):
        # Invented operands exercise the private parser without any source file.
        gate = dict(level_gt=7, end_event=9, free_sha256=conditions._free_digest(7, 9),
                    target=[123, 45, 6], money=None, del_item=78)
        sample = b"FREE:LV>7&ENDEV=9\r\nWARP:123,45,6\r\nDelItem:78\r\n"
        conditions._verify_script(sample, gate)
        for forged in (sample.replace(b">", b">="), sample.replace(b"&", b"|"),
                       sample.replace(b"=9", b"=8"), sample.replace(b"78", b"79"),
                       sample.replace(b"45", b"54"), sample + b"DelItem:78", sample + b"MONEY:0"):
            with self.assertRaises(ValueError):
                conditions._verify_script(forged, gate)


if __name__ == "__main__":
    unittest.main()
