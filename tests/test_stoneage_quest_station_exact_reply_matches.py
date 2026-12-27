import unittest

from tools import stoneage_quest_station_exact_reply_matches as audit
from tools.stoneage_quest_request_probe import digest


class StationExactReplyMatchesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.verify()
        cls.summary = cls.doc["summary"]
        cls.targets = cls.doc["targets"]

    def test_exact_45_station_opening_only_scope(self):
        self.assertEqual(len(self.targets), 45)
        station_indices = set(range(2, 7)) | set(range(62, 178))
        self.assertTrue(all(row["index"] in station_indices for row in self.targets))
        self.assertTrue(all(row["status"] == "opening_only" for row in self.targets))
        self.assertTrue(all(not row["witnesses"] for row in self.targets))

    def test_curated_source_positions_are_unique_and_pinned(self):
        self.assertGreater(self.summary["curated_reply_source_positions"], 0)
        self.assertEqual(self.summary["curated_reply_source_positions"],
                         self.summary["unique_reply_source_positions"])
        self.assertEqual(self.summary["source_files"],
                         len(self.doc["sources"]["reply_source_manifest"]))
        self.assertEqual(self.doc["sources"]["reply_source_manifest_sha256"],
                         digest(self.doc["sources"]["reply_source_manifest"]))

    def test_candidate_links_are_not_direct_replies(self):
        for row in self.doc["matches"]:
            self.assertTrue(row["same_five_fields"])
            if row["exact_target_input_identity"]:
                for field in ("same_script", "same_ordinal", "same_group",
                              "same_header", "same_section", "same_field30"):
                    self.assertTrue(row[field])
            if row["direct_input_response"]:
                self.assertTrue(row["exact_target_input_identity"])
                self.assertNotEqual(row["reply_class"], "none")
            if row["direct_accept_response"]:
                self.assertTrue(row["exact_target_input_identity"])
                self.assertEqual(row["reply_class"], "accepted_sequence")
            if row["direct_decline_response"]:
                self.assertTrue(row["exact_target_input_identity"])
                self.assertEqual(row["reply_class"], "decline")

    def test_no_cross_trial_or_service_stop_promotion(self):
        self.assertTrue(self.doc["limits"]["five_field_state_match_is_not_direct_reply"])
        self.assertTrue(self.doc["limits"]["cross_script_state_match_is_not_direct_reply"])
        self.assertTrue(self.doc["limits"]["independent_trial_is_not_continuous_player_session"])
        self.assertTrue(self.doc["limits"]["service_stop_is_not_successful_response"])
        self.assertFalse(self.doc["limits"]["direct_accept_response_created"])
        self.assertFalse(self.doc["limits"]["service_return_inferred"])
        self.assertFalse(self.doc["limits"]["player_write"])
        self.assertFalse(self.doc["limits"]["gameplay_enabled"])

    def test_report_digest_is_stable(self):
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))


if __name__ == "__main__":
    unittest.main()
