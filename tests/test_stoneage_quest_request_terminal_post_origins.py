import unittest

from tools import stoneage_quest_request_terminal_post_origins as audit


class TerminalPostOriginsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.summary = cls.doc["summary"]

    def test_endpoint_and_request_denominators_remain_distinct(self):
        self.assertEqual(self.summary["request_segments"], 5)
        self.assertEqual(self.summary["request_samples"], 16)
        self.assertEqual(self.summary["terminal_inputs"], 12)
        self.assertEqual(self.summary["terminal_statuses"], {
            "changed": 1,
            "opening_only": 4,
            "service_stop": 7,
        })

    def test_search_scope_covers_all_pinned_explicit_posts(self):
        self.assertEqual(self.summary["source_files"], 87)
        self.assertEqual(self.summary["explicit_post_rows"], 2032)
        self.assertEqual(len(self.doc["terminal_inputs"]), 12)
        self.assertEqual(self.summary["unique_source_positions"],
                         len(self.doc["unique_source_positions"]))
        self.assertEqual(self.summary["target_post_match_links"],
                         sum(len(row["matches"]) for row in self.doc["terminal_inputs"]))

    def test_every_reported_match_is_exact_in_all_five_fields(self):
        for target in self.doc["terminal_inputs"]:
            for match in target["matches"]:
                self.assertIn(match["source_file"], {
                    row["source_file"] for row in self.doc["unique_source_positions"]
                })
                self.assertIsInstance(match["position"], list)
                self.assertTrue(match["position"])
                self.assertEqual(len(match["post_sha256"]), 64)
                self.assertEqual(len(match["source_trace_sha256"]), 64)

    def test_shared_source_positions_are_not_counted_as_independent(self):
        links = self.summary["target_post_match_links"]
        unique = self.summary["unique_source_positions"]
        self.assertGreaterEqual(links, unique)
        self.assertEqual(
            self.summary["shared_source_positions"],
            sum(row["target_count"] > 1 for row in self.doc["unique_source_positions"]),
        )
        for row in self.doc["unique_source_positions"]:
            self.assertEqual(row["target_count"], len(set(row["target_indices"])))

    def test_item_origin_classification_never_exceeds_target_inventory(self):
        for row in self.doc["unique_source_positions"]:
            for key in (
                "same_slot_preexisting",
                "current_step_inserted",
                "unclassified_target_slots",
            ):
                self.assertLessEqual(len(row[key]), 15)
            self.assertTrue(row["source_blob"])
            self.assertEqual(len(row["source_trace_sha256"]), 64)

    def test_a_post_match_does_not_claim_a_direct_reply_or_continuous_session(self):
        self.assertEqual(self.summary["new_direct_target_replies"], 0)
        self.assertFalse(self.doc["limits"]["post_match_is_direct_reply"])
        self.assertFalse(self.doc["limits"]["continuous_player_session_proven"])
        self.assertFalse(self.doc["limits"]["source_save_readback_proven"])
        self.assertFalse(self.doc["limits"]["service_return_inferred"])
        self.assertFalse(self.doc["limits"]["new_direct_target_reply_created"])
        self.assertFalse(self.doc["limits"]["player_write"])
        self.assertFalse(self.doc["limits"]["gameplay_enabled"])


if __name__ == "__main__":
    unittest.main()
