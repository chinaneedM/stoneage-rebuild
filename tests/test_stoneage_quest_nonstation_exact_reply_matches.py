import unittest

from tools import stoneage_quest_nonstation_exact_reply_matches as audit
from tools.stoneage_quest_request_probe import digest


class NonstationExactReplyIdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.verify()
        cls.summary = cls.doc["summary"]
        cls.targets = cls.doc["targets"]

    def test_all_23_targets_remain_opening_only_without_exact_identity(self):
        self.assertEqual(len(self.targets), 23)
        self.assertEqual(self.summary["target_count"], 23)
        self.assertEqual(self.summary["opening_only_count"], 23)
        self.assertEqual(self.summary["exact_input_identity_match_count"], 0)
        self.assertEqual(self.summary["direct_witness_count"], 0)
        self.assertTrue(all(row["exact_input_identity_match_count"] == 0 for row in self.targets))
        self.assertTrue(all(row["direct_witness_count"] == 0 for row in self.targets))

    def test_candidate_classes_remain_separate(self):
        self.assertGreater(self.summary["comparison_count"], 0)
        self.assertGreaterEqual(self.summary["expectation_count"], 0)
        self.assertGreaterEqual(self.summary["other_selection_count"], 0)
        self.assertEqual(
            self.summary["source_reference_occurrences"],
            self.summary["unique_source_positions"] + self.summary["repeated_source_position_occurrences"],
        )
        self.assertFalse(self.doc["limits"]["comparison_is_direct_witness"])
        self.assertFalse(self.doc["limits"]["expectation_is_observation"])
        self.assertFalse(self.doc["limits"]["other_selection_is_target_reply"])

    def test_exact_identity_uses_all_required_input_dimensions(self):
        self.assertTrue(self.doc["limits"]["exact_identity_requires_script_block_group_header_and_all_six_state_fields"])
        for row in self.targets:
            self.assertGreaterEqual(row["comparison_count"], 0)
            self.assertGreaterEqual(row["expectation_count"], 0)
            self.assertGreaterEqual(row["other_selection_count"], 0)
            for ref in row["source_references"]:
                self.assertIsInstance(ref["source"], str)
                self.assertIsInstance(ref["position"], list)

    def test_no_runtime_or_player_completion_claims(self):
        for key in (
            "service_stop_is_success",
            "cross_trial_state_is_continuous_session",
            "native_dispatch_or_service_return_proven",
            "player_save_read_or_write",
            "gameplay_enabled",
        ):
            self.assertFalse(self.doc["limits"][key])

    def test_report_digest_is_stable(self):
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))


if __name__ == "__main__":
    unittest.main()
