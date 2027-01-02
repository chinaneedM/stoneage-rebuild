import unittest

from tools import stoneage_quest_nonstation_request_accept_semantics_crosswalk as audit
from tools.stoneage_quest_request_probe import digest


class NonstationRequestAcceptSemanticsCrosswalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {row["opening_index"]: row for row in cls.doc["entries"]}

    def test_all_27_pending_openings_bind_to_exact_accept_index_rows(self):
        self.assertEqual(len(self.rows), 27)
        self.assertEqual(list(self.rows), [
            7, 8, 9, 10, 11, 12, 14, 15, 24, 31, 32, 36, 37, 38,
            39, 40, 41, 47, 51, 52, 53, 54, 55, 57, 58, 59, 60,
        ])
        for row in self.rows.values():
            request = row["request_pair"]["request"]
            if request is not None:
                self.assertEqual(row["number"], request["event_number"])
            self.assertEqual(len(row["source_file_sha256"]), 64)
            self.assertEqual(len(row["section_sha256"]), 64)
            self.assertEqual(len(row["condition_sha256"]), 64)
            self.assertTrue(row["npc_create_owners"])
            self.assertEqual(row["direct_reply_witnesses"], 0)

    def test_condition_groups_and_request_pairing_remain_explicit(self):
        for row in self.rows.values():
            group_sizes = row["group_sizes"]
            if group_sizes:
                self.assertGreaterEqual(row["group"], 1)
                self.assertLessEqual(row["group"], len(group_sizes))
            pair = row["request_pair"]
            if pair["status"] == "one_each":
                self.assertIsNotNone(pair["request"])
                if pair["selected_accept_condition"] is not None:
                    self.assertIsInstance(pair["selected_accept_condition"], list)
            else:
                self.assertIsNone(pair["request"])

    def test_number_only_collisions_preserve_all_request_candidates_without_false_pairing(self):
        groups = [row["numbered_request_group"] for row in self.rows.values()]
        multiple = [row for row in self.rows.values()
                    if row["numbered_request_group"]["status"] == "multiple"]
        unique = [row for row in self.rows.values()
                  if row["numbered_request_group"]["status"] == "one_each"]
        self.assertEqual((len(unique), len(multiple)), (12, 15))
        self.assertEqual(
            {count: sum(row["numbered_request_group"]["number_only_cartesian_candidate_count"] == count
                        for row in multiple) for count in (2, 4, 6)},
            {2: 3, 4: 5, 6: 7},
        )
        # Counts are per ACCEPT opening/group, so repeated condition groups retain
        # their own Cartesian candidates; this is not the 26-row structural matrix.
        self.assertEqual(sum(row["numbered_request_group"]["number_only_cartesian_candidate_count"]
                             for row in multiple), 68)
        for row in multiple:
            group = row["numbered_request_group"]
            candidates = group["request_candidates"]
            self.assertEqual(len(candidates), len(group["request_keys"]))
            self.assertEqual([[candidate["path"], candidate["ordinal"]]
                              for candidate in candidates], group["request_keys"])
            self.assertGreater(len(group["accept_keys"]), 1)
            self.assertIsNone(row["request_pair"]["request"])
            self.assertTrue(group["number_only_candidates_are_not_identity_proof"])
            same_script = [candidate for candidate in candidates
                           if candidate["path"] == row["script"]]
            self.assertEqual(group["same_script_candidate_count"], len(same_script))
            self.assertEqual(group["same_script_candidates"],
                             [{"path": candidate["path"], "ordinal": candidate["ordinal"],
                               "ordinal_delta": row["ordinal"] - candidate["ordinal"]}
                              for candidate in same_script])
            self.assertTrue(group["same_script_match_is_not_identity_proof"])
            for candidate in candidates:
                self.assertRegex(candidate["section_sha256"], "^[0-9a-f]{64}$")
                self.assertRegex(candidate["condition_sha256"], "^[0-9a-f]{64}$")
                self.assertIsInstance(candidate["conditions"], list)
                self.assertIsInstance(candidate["item_refs"], dict)
                self.assertIsInstance(candidate["operations"], dict)
        for row in unique:
            group = row["numbered_request_group"]
            self.assertEqual(group["number_only_cartesian_candidate_count"], 1)
            self.assertEqual(len(group["request_candidates"]), 1)
            candidate = group["request_candidates"][0]
            request = row["request_pair"]["request"]
            self.assertEqual((candidate["path"], candidate["ordinal"]),
                             (request["path"], request["ordinal"]))

    def test_same_script_request_candidates_are_only_structural_hints(self):
        multiple = [row for row in self.rows.values()
                    if row["numbered_request_group"]["status"] == "multiple"]
        distribution = {}
        for row in multiple:
            count = row["numbered_request_group"]["same_script_candidate_count"]
            distribution[count] = distribution.get(count, 0) + 1
        self.assertEqual(distribution, {0: 7, 1: 4, 2: 4})
        for row in multiple:
            group = row["numbered_request_group"]
            self.assertEqual(group["same_script_candidate_count"],
                             sum(candidate["path"] == row["script"]
                                 for candidate in group["request_candidates"]))
            self.assertTrue(group["same_script_match_is_not_identity_proof"])
            self.assertIsNone(row["request_pair"]["request"])

    def test_summary_reports_same_script_candidate_distribution(self):
        self.assertEqual(self.doc["summary"]["same_script_request_candidate_count_distribution"],
                         {"0": 13, "1": 10, "2": 4})
        self.assertTrue(self.doc["summary"]["same_script_matches_are_structural_only"])

    def test_all_accept_condition_groups_and_operations_bind_to_original_source(self):
        for row in self.rows.values():
            groups = row["accept_condition_groups"]
            if groups is None:
                self.assertEqual(row["accept_condition_source_status"],
                                 "literal_not_in_prior_condition_ledger")
            else:
                self.assertEqual(row["accept_condition_source_status"],
                                 "extracted_and_hash_bound")
                self.assertEqual(len(groups), len(row["group_sizes"]))
                self.assertEqual([len(group) for group in groups], row["group_sizes"])
            self.assertIsInstance(row["accept_item_refs"], dict)
            self.assertIsInstance(row["accept_end_flags"], list)
            self.assertIsInstance(row["accept_operations"], dict)
            selected = row["request_pair"]["selected_accept_condition"]
            if selected is not None and groups is not None:
                self.assertEqual(selected, groups[row["group"] - 1])
            self.assertEqual(row["direct_reply_witnesses"], 0)
            self.assertFalse(row["task_completion_proven"])

    def test_source_semantics_are_not_promoted_to_execution(self):
        self.assertEqual(self.doc["summary"]["pending_openings"], 27)
        self.assertEqual(self.doc["summary"]["direct_reply_witnesses"], 0)
        self.assertFalse(self.doc["limits"]["source_metadata_is_runtime_execution"])
        self.assertFalse(self.doc["limits"]["request_accept_number_match_is_completion"])
        self.assertFalse(self.doc["limits"]["item_reference_is_item_transfer"])
        self.assertFalse(self.doc["limits"]["native_runtime_execution_proven"])
        self.assertFalse(self.doc["limits"]["player_save_read_or_write"])
        self.assertFalse(self.doc["limits"]["gameplay_enabled"])
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))


if __name__ == "__main__":
    unittest.main()
