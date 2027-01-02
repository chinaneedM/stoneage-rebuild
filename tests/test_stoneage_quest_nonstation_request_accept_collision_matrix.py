import unittest

from tools import stoneage_quest_nonstation_request_accept_collision_matrix as audit
from tools.stoneage_quest_request_probe import digest


class RequestAcceptCollisionMatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]

    def test_matrix_covers_all_15_collisions_and_each_pending_request_candidate(self):
        self.assertEqual(self.doc["summary"]["collision_openings"], 15)
        self.assertEqual(self.doc["summary"]["pending_opening_request_candidate_comparisons"], 26)
        self.assertEqual(self.doc["summary"]["request_candidates_per_opening"],
                         {"1": 7, "2": 5, "3": 3})
        self.assertEqual(len({row["opening_index"] for row in self.rows}), 15)

    def test_candidate_comparison_fields_are_source_bound_and_non_promoting(self):
        for row in self.rows:
            self.assertRegex(row["accept_script"], r"^[a-z0-9_./-]+$")
            self.assertRegex(row["request_script"], r"^[a-z0-9_./-]+$")
            self.assertRegex(row["accept_source_file_sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(row["accept_section_sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(row["accept_condition_sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(row["request_source_file_sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(row["request_section_sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(row["request_condition_sha256"], r"^[0-9a-f]{64}$")
            self.assertIn(row["accept_condition_source_status"], (
                "extracted_and_hash_bound", "literal_not_in_prior_condition_ledger",
            ))
            self.assertIsInstance(row["same_script"], bool)
            self.assertIn(row["condition_comparison_status"], (
                "both_literal_extracted", "accept_literal_not_extracted",
                "request_literal_not_extracted",
            ))
            if row["condition_comparison_status"] == "both_literal_extracted":
                self.assertIsInstance(row["exact_shared_condition_terms"], list)
                self.assertIsInstance(row["distinct_request_condition_terms"], int)
                self.assertIsInstance(row["distinct_accept_condition_terms"], int)
                self.assertIsInstance(row["request_condition_term_occurrences"], int)
                self.assertIsInstance(row["accept_condition_term_occurrences"], int)
                self.assertIsInstance(row["request_condition_group_count"], int)
                self.assertIsInstance(row["accept_condition_group_count"], int)
                expected_group_pairs = (
                    row["request_condition_group_count"] * row["accept_condition_group_count"]
                )
                self.assertEqual(len(row["condition_group_comparisons"]), expected_group_pairs)
                self.assertEqual(len(row["flag_group_comparisons"]), expected_group_pairs)
                for comparison in row["condition_group_comparisons"]:
                    self.assertGreaterEqual(comparison["request_group"], 1)
                    self.assertGreaterEqual(comparison["accept_group"], 1)
                    self.assertIsInstance(comparison["shared_terms"], list)
                for comparison in row["flag_group_comparisons"]:
                    self.assertGreaterEqual(comparison["request_group"], 1)
                    self.assertGreaterEqual(comparison["accept_group"], 1)
                    for field in ("request_endev_reads", "request_nowev_reads",
                                  "accept_endev_reads", "accept_nowev_reads"):
                        self.assertIsInstance(comparison[field], list)
                        self.assertTrue(all(
                            len(term) == 3
                            and term[0] in ("ENDEV", "NOWEV")
                            and term[1] in ("=", "!=", ">", "<", ">=", "<=")
                            and type(term[2]) is int
                            for term in comparison[field]
                        ))
                    for field in ("request_endflag_vs_accept_endev_numbers",
                                  "request_endflag_vs_accept_nowev_numbers",
                                  "accept_endflag_vs_request_endev_numbers",
                                  "accept_endflag_vs_request_nowev_numbers"):
                        self.assertIsInstance(comparison[field], list)
            else:
                self.assertIsNone(row["condition_group_comparisons"])
                self.assertIsNone(row["flag_group_comparisons"])
                self.assertIsNone(row["request_condition_group_count"])
                self.assertIsNone(row["accept_condition_group_count"])
                self.assertIsNone(row["exact_shared_condition_terms"])
                self.assertIsNone(row["request_condition_term_occurrences"]
                                  if row["condition_comparison_status"] == "request_literal_not_extracted"
                                  else row["accept_condition_term_occurrences"])
            if row["accept_condition_source_status"] == "literal_not_in_prior_condition_ledger":
                self.assertIsNone(row["accept_endev_tests"])
                self.assertIsNone(row["accept_nowev_tests"])
            else:
                self.assertIsInstance(row["accept_endev_tests"], list)
                self.assertIsInstance(row["accept_nowev_tests"], list)
            for field in (
                "request_getitem_vs_accept_predicate_overlap",
                "request_getitem_vs_accept_delitem_overlap",
                "request_delitem_vs_accept_predicate_overlap",
                "request_delitem_vs_accept_getitem_overlap",
                "request_predicate_vs_accept_getitem_overlap",
                "request_predicate_vs_accept_delitem_overlap",
            ):
                self.assertIsInstance(row[field], list)
            self.assertIsInstance(row["request_delitem_ids"], list)
            self.assertIsInstance(row["request_flag_writers"], list)
            self.assertIsInstance(row["shared_written_flags"], list)
            if row["request_condition_term_occurrences"] is None:
                for field in ("request_endev_tests", "request_nowev_tests",
                              "accept_endflag_endev_numeric_overlap",
                              "accept_endflag_nowev_numeric_overlap"):
                    self.assertIsNone(row[field])
            else:
                for field in ("request_endev_tests", "request_nowev_tests"):
                    self.assertIsInstance(row[field], list)
                    self.assertTrue(all(type(flag) is int for flag in row[field]))
                for field in ("accept_endflag_endev_numeric_overlap",
                              "accept_endflag_nowev_numeric_overlap"):
                    self.assertIsInstance(row[field], list)
            if row["accept_condition_source_status"] == "literal_not_in_prior_condition_ledger":
                for field in ("accept_endev_tests", "accept_nowev_tests",
                              "request_endflag_endev_numeric_overlap",
                              "request_endflag_nowev_numeric_overlap"):
                    self.assertIsNone(row[field])
            else:
                for field in ("accept_endev_tests", "accept_nowev_tests"):
                    self.assertIsInstance(row[field], list)
                    self.assertTrue(all(type(flag) is int for flag in row[field]))
                for field in ("request_endflag_endev_numeric_overlap",
                              "request_endflag_nowev_numeric_overlap"):
                    self.assertIsInstance(row[field], list)
            self.assertFalse(row["candidate_is_unique_identity"])
            self.assertFalse(row["direct_reply_witness"])
            self.assertFalse(row["service_return_observed"])
            self.assertFalse(row["task_completion_proven"])

    def test_flag_group_summary_matches_branch_level_evidence(self):
        known = [row for row in self.rows if row["flag_group_comparisons"] is not None]
        all_pairs = [pair for row in known for pair in row["flag_group_comparisons"]]
        self.assertEqual(self.doc["summary"]["flag_group_pair_comparisons"], len(all_pairs))
        self.assertEqual(
            self.doc["summary"]["flag_group_pairs_request_endflag_vs_accept_endev"],
            sum(bool(pair["request_endflag_vs_accept_endev_numbers"]) for pair in all_pairs),
        )
        self.assertEqual(
            self.doc["summary"]["flag_group_pairs_request_endflag_vs_accept_nowev"],
            sum(bool(pair["request_endflag_vs_accept_nowev_numbers"]) for pair in all_pairs),
        )
        self.assertEqual(
            self.doc["summary"]["flag_group_pairs_accept_endflag_vs_request_endev"],
            sum(bool(pair["accept_endflag_vs_request_endev_numbers"]) for pair in all_pairs),
        )
        self.assertEqual(
            self.doc["summary"]["flag_group_pairs_accept_endflag_vs_request_nowev"],
            sum(bool(pair["accept_endflag_vs_request_nowev_numbers"]) for pair in all_pairs),
        )

    def test_flag_fields_remain_distinct_and_unknowns_are_not_counted_as_nonmatches(self):
        self.assertEqual(
            self.doc["summary"]["request_flag_read_fields_unavailable"],
            sum(row["request_endev_tests"] is None for row in self.rows),
        )
        self.assertEqual(
            self.doc["summary"]["accept_flag_read_fields_unavailable"],
            sum(row["accept_endev_tests"] is None for row in self.rows),
        )
        self.assertEqual(
            self.doc["summary"]["request_endflag_endev_numeric_overlaps"],
            sum(bool(row["request_endflag_endev_numeric_overlap"])
                for row in self.rows if row["request_endflag_endev_numeric_overlap"] is not None),
        )
        self.assertEqual(
            self.doc["summary"]["request_endflag_nowev_numeric_overlaps"],
            sum(bool(row["request_endflag_nowev_numeric_overlap"])
                for row in self.rows if row["request_endflag_nowev_numeric_overlap"] is not None),
        )
        self.assertEqual(
            self.doc["summary"]["accept_endflag_endev_numeric_overlaps"],
            sum(bool(row["accept_endflag_endev_numeric_overlap"])
                for row in self.rows if row["accept_endflag_endev_numeric_overlap"] is not None),
        )
        self.assertEqual(
            self.doc["summary"]["accept_endflag_nowev_numeric_overlaps"],
            sum(bool(row["accept_endflag_nowev_numeric_overlap"])
                for row in self.rows if row["accept_endflag_nowev_numeric_overlap"] is not None),
        )

    def test_same_script_and_shared_metadata_are_not_runtime_proof(self):
        self.assertGreater(self.doc["summary"]["same_script_pairs"], 0)
        self.assertGreaterEqual(self.doc["summary"]["pairs_with_unavailable_condition_text"], 0)
        self.assertFalse(self.doc["limits"]["same_script_is_identity_proof"])
        self.assertFalse(self.doc["limits"]["ordinal_proximity_is_identity_proof"])
        self.assertFalse(self.doc["limits"]["shared_condition_is_execution_proof"])
        self.assertFalse(self.doc["limits"]["item_reference_is_transfer"])
        self.assertFalse(self.doc["limits"]["flag_reference_is_runtime_state"])
        self.assertEqual(self.doc["summary"]["direct_reply_witnesses"], 0)
        self.assertEqual(self.doc["summary"]["service_returns"], 0)
        self.assertEqual(self.doc["summary"]["task_completions"], 0)

    def test_item_reference_overlap_identifies_source_level_handoff_candidates_without_pairing(self):
        q13 = [row for row in self.rows if row["opening_index"] == 24]
        self.assertEqual(len(q13), 1)
        self.assertEqual(q13[0]["request_script"], "jaruga/event/event07_1")
        self.assertEqual(q13[0]["request_getitem_vs_accept_delitem_overlap"], [2425])
        q26 = [row for row in self.rows if row["opening_index"] == 47]
        self.assertEqual(len(q26), 2)
        q26_by_request = {row["request_script"]: row for row in q26}
        self.assertEqual(
            q26_by_request["sainasu/event/event02_2"]["request_getitem_vs_accept_predicate_overlap"],
            [2415],
        )
        self.assertEqual(
            q26_by_request["sainasu/event/event02_2"]["request_getitem_vs_accept_delitem_overlap"],
            [2415],
        )
        self.assertEqual(
            q26_by_request["sainasu/event/event02_1"]["request_getitem_vs_accept_predicate_overlap"],
            [],
        )
        self.assertTrue(all(not row["candidate_is_unique_identity"] for row in q26))

    def test_document_digest(self):
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))


if __name__ == "__main__":
    unittest.main()
