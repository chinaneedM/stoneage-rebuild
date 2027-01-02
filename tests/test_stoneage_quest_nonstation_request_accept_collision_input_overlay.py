import unittest

from tools import stoneage_quest_nonstation_opening_coverage as coverage
from tools import stoneage_quest_nonstation_request_accept_collision_input_overlay as audit
from tools.stoneage_quest_request_probe import digest


class RequestAcceptCollisionInputOverlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {row["opening_index"]: row for row in cls.doc["entries"]}

    def test_all_collision_openings_bind_to_their_own_controlled_input_receipts(self):
        self.assertEqual(len(self.rows), 15)
        self.assertEqual(self.doc["summary"]["request_accept_candidate_pairs"], 26)
        base = coverage.verify()
        pending = {row["index"]: row for row in base["entries"]}
        for index, row in self.rows.items():
            source = pending[index]
            gap = source["reply_gap_review"]
            self.assertEqual(row["section_sha256"], source["section"])
            self.assertEqual(row["observed_comparison_count"], len(gap["comparison_rows"]))
            self.assertEqual(row["expectation_count"], len(gap["expectation_rows"]))
            self.assertEqual(row["other_selection_count"], len(gap["other_selection_rows"]))
            self.assertEqual(row["request_candidate_count"], len(row["request_candidates"]))
            self.assertTrue(all(candidate["pairing_status"] == "candidate_only"
                                and candidate["observation_assignment"] == "not_assigned"
                                for candidate in row["request_candidates"]))
            for candidate in row["request_candidates"]:
                self.assertIsInstance(candidate["request_operations"], dict)
                self.assertIsInstance(candidate["accept_operations"], dict)
                self.assertIsInstance(candidate["request_flag_tests"], list)
                self.assertIsInstance(candidate["accept_flag_tests"], list)
                self.assertEqual(set(candidate["flag_and_item_relations"]), {
                    "request_writes_accept_tests", "accept_writes_request_tests",
                    "shared_written_flags", "shared_tested_flags",
                    "request_getitem_vs_accept_predicate", "request_getitem_vs_accept_debit",
                })

    def test_observed_comparisons_expectations_and_other_selections_stay_separate(self):
        for row in self.rows.values():
            for item in row["observed_comparisons"]:
                self.assertIn("source", item)
                self.assertIn("position", item)
                self.assertRegex(item["trace"], r"^[0-9a-f]{64}$")
            for item in row["expectations"]:
                self.assertIn("source", item)
                self.assertRegex(item["trace"], r"^[0-9a-f]{64}$")
            for item in row["other_selections"]:
                self.assertIn("source", item)
                self.assertRegex(item["trace"], r"^[0-9a-f]{64}$")

    def test_no_candidate_is_assigned_and_no_execution_claim_is_added(self):
        summary = self.doc["summary"]
        self.assertEqual(summary["controlled_inputs_assigned_to_request_candidates"], 0)
        self.assertEqual(summary["direct_reply_witnesses"], 0)
        self.assertEqual(summary["service_returns"], 0)
        self.assertEqual(summary["task_completions"], 0)
        self.assertFalse(self.doc["limits"]["observed_input_comparison_is_request_pairing"])
        self.assertFalse(self.doc["limits"]["expectation_is_observation"])
        self.assertFalse(self.doc["limits"]["nonmatching_selection_is_target_reply"])
        self.assertFalse(self.doc["limits"]["observation_is_assigned_to_candidate"])
        self.assertFalse(self.doc["limits"]["direct_reply_witnesses_added"])
        self.assertFalse(self.doc["limits"]["service_return_observed"])
        self.assertFalse(self.doc["limits"]["task_completion_proven"])
        self.assertFalse(self.doc["limits"]["player_save_read_or_write"])
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))


if __name__ == "__main__":
    unittest.main()
