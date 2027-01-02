import unittest

from tools import stoneage_quest_nonstation_reply_gap_priority as audit
from tools.stoneage_quest_request_probe import digest


class NonstationReplyGapPriorityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.summary = cls.doc["summary"]
        cls.rows = {row["index"]: row for row in cls.doc["entries"]}

    def test_exact_priority_partition_of_27_pending_openings(self):
        self.assertEqual(self.summary["pending_openings"], 27)
        self.assertEqual(self.summary["min_ordinary_field_distribution"],
                         {"1": 16, "2": 1, "3": 3, "4": 1, "5": 2, "none": 4})
        self.assertEqual(self.summary["one_top_level_field_inputs"],
                         [8, 10, 11, 12, 24, 32, 36, 38, 39, 40, 41, 47, 57, 58, 59, 60])
        self.assertEqual(self.summary["nonmatching_selection_only_inputs"],
                         [31, 37, 53, 54])
        self.assertEqual(self.summary["expectation_inputs"], [47])
        self.assertEqual(self.summary["total_expectations"], 41)

    def test_one_field_candidates_are_not_witnesses(self):
        for index in self.summary["one_top_level_field_inputs"]:
            row = self.rows[index]
            self.assertEqual(row["priority"], "one_top_level_input_field_difference")
            self.assertTrue(row["nearest_comparisons"])
            self.assertEqual(row["direct_reply_witnesses"], 0)
            self.assertEqual(row["status"], "opening_only")
        self.assertEqual(self.doc["summary"]["direct_reply_witnesses"], 0)

    def test_expectations_and_nonmatching_selections_stay_separate(self):
        self.assertEqual(self.rows[47]["expectation_count"], 41)
        self.assertFalse(self.rows[47]["expectations"] == [])
        for index in (31, 37, 53, 54):
            self.assertEqual(self.rows[index]["priority"], "nonmatching_selections_only")
            self.assertGreater(self.rows[index]["other_selection_count"], 0)
            self.assertEqual(self.rows[index]["nearest_comparisons"], [])

    def test_scope_and_digest_boundaries(self):
        self.assertFalse(self.doc["limits"]["comparison_is_direct_witness"])
        self.assertFalse(self.doc["limits"]["expectation_is_observation"])
        self.assertFalse(self.doc["limits"]["nonmatching_selection_is_target_reply"])
        self.assertFalse(self.doc["limits"]["native_runtime_execution_proven"])
        self.assertFalse(self.doc["limits"]["player_save_read_or_write"])
        self.assertFalse(self.doc["limits"]["gameplay_enabled"])
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))


if __name__ == "__main__":
    unittest.main()
