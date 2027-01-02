import unittest

from tools import stoneage_quest_source_observer_exact_byte_flag_write_census as audit


class SourceObserverExactByteFlagWriteCensusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.verify()

    def test_exact_source_reconstruction_denominators(self):
        summary = self.doc["summary"]
        self.assertEqual(summary["reconstructed_script_files"], 295)
        self.assertEqual(summary["exact_script_file_size_and_sha256_matches"], 295)
        self.assertEqual(summary["reconstructed_event_blocks"], 1349)
        self.assertEqual(summary["exact_event_section_sha256_matches"], 1349)
        self.assertEqual(summary["exact_condition_sha256_matches"], 1349)
        self.assertEqual(summary["mismatches"], 0)

    def test_complete_endsetflg_census_and_parser_gap(self):
        summary = self.doc["summary"]
        self.assertEqual(summary["end_set_flg_blocks"], 76)
        self.assertEqual(summary["end_set_flg_blocks_by_type"],
                         {"REQUEST": 1, "ACCEPT": 75, "MESSAGE": 0, "CLEAN": 0})
        self.assertEqual(summary["accept_blocks_with_single_numeric_flag"], 72)
        self.assertEqual(summary["accept_blocks_with_two_numeric_flags"], 3)
        self.assertEqual(summary["total_numeric_end_set_flg_values"], 79)
        self.assertEqual(len(self.doc["flag_list_parser_exceptions"]), 3)
        self.assertTrue(all(row["catalogue_misclassified_as_noninteger"]
                            for row in self.doc["flag_list_parser_exceptions"]))

    def test_only_request_side_endsetflg_exception_is_preserved(self):
        summary = self.doc["summary"]
        self.assertEqual(summary["request_blocks_with_end_set_flg"], 1)
        row = self.doc["sole_request_flag_write"]
        self.assertEqual(row["script"], "extra/event/marju01")
        self.assertEqual(row["event_number"], 38)
        self.assertEqual(row["end_set_flags"], [37])
        self.assertEqual(row["item_numeric_refs"]["DelItem"], [2687])
        self.assertEqual(row["item_numeric_refs"]["GetItem"], [2697])

    def test_marju_cross_npc_chain_is_static_and_source_bound(self):
        rows = self.doc["marju_cross_npc_flag_chain"]
        self.assertEqual([row["floor_id"] for row in rows], [1300, 1300, 119, 119, 119, 122])
        self.assertEqual([row["type"] for row in rows],
                         ["REQUEST", "ACCEPT", "REQUEST", "MESSAGE", "ACCEPT", "ACCEPT"])
        self.assertEqual(rows[2]["end_set_flags"], [37])
        self.assertEqual(rows[2]["condition"], "NOWEV=37&LV>49&ITEM=2687&ITEM!=2697")

    def test_ten_priority_pairs_have_no_request_side_flag_write(self):
        summary = self.doc["summary"]
        self.assertEqual(summary["priority_request_blocks"], 10)
        self.assertEqual(summary["priority_requests_with_end_set_flg"], 0)
        self.assertEqual(summary["priority_accept_blocks_with_end_set_flg"], 10)
        self.assertEqual(summary["priority_accept_nowev_predicates"], 8)
        self.assertEqual(summary["priority_accept_endev_predicates"], 2)

    def test_eventno_minus_one_and_cross_event_flag_write_classes(self):
        classes = self.doc["flag_write_semantic_classes"]
        self.assertEqual(classes["summary"], {
            "total_blocks": 76, "total_numeric_operands": 79,
            "eventno_minus_one_blocks": 14, "eventno_minus_one_operands": 15,
            "positive_event_blocks": 62, "positive_event_operands": 64,
            "same_number_operands": 58, "cross_number_operands": 21,
            "positive_cross_only_blocks": 4, "positive_mixed_blocks": 2,
        })
        self.assertEqual(len(classes["event_number_minus_one"]), 14)
        self.assertEqual(len(classes["positive_cross_only"]), 4)
        self.assertEqual(len(classes["positive_mixed"]), 2)
        self.assertFalse(classes["fixed_descendant_comparison"]["mixed25_deployment_semantics_proven"])

    def test_existing_flag_writer_index_and_flag37_cross_domain_overlap(self):
        writer = self.doc["flag_writer_observation_crosswalk"]
        self.assertEqual(writer["summary"]["writers"], 76)
        self.assertEqual(writer["summary"]["operands"], 79)
        self.assertEqual(writer["summary"]["distinct_flags"], 61)
        row = writer["sole_request_writer"]
        self.assertEqual((row["flag"], row["event_number"], row["boundary"]), (37, 38, "conflicting_return"))
        self.assertEqual(row["overlap_between_now_and_end_flags"], [37])
        self.assertFalse(row["historical_player_reply"])
        self.assertFalse(row["live_server_execution"])

    def test_no_native_dispatch_or_runtime_promotion(self):
        limits = self.doc["limits"]
        self.assertFalse(limits["mixed25_native_request_dispatch_proven"])
        self.assertFalse(limits["mixed25_automatic_event_flag_lifecycle_proven"])
        self.assertFalse(limits["service_returns_proven"])
        self.assertFalse(limits["task_completions_proven"])
        self.assertFalse(limits["player_save_read_or_write"])
        self.assertFalse(limits["gameplay_enabled"])


if __name__ == "__main__":
    unittest.main()
