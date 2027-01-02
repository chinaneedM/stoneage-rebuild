import unittest

from tools import stoneage_quest_nonstation_predicate_reply_source_relation_crosswalk as audit


class PredicateReplySourceRelationCrosswalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]

    def _row(self, index):
        rows = [row for row in self.rows if row["target_index"] == index]
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_controlled_trace_and_source_relation_denominators(self):
        self.assertEqual(self.doc["summary"]["predicate_equivalent_groups"], 7)
        self.assertEqual(self.doc["summary"]["active_predicate_equivalent_groups"], 6)
        self.assertEqual(self.doc["summary"]["terminal_predicate_equivalent_groups"], 1)
        self.assertEqual(self.doc["summary"]["controlled_response_traces"], 7)
        self.assertEqual(self.doc["summary"]["controlled_source_positions"], 11)
        self.assertEqual(self.doc["summary"]["joined_request_accept_candidate_edges"], 20)
        self.assertEqual(self.doc["summary"]["direct_reply_witnesses"], 0)
        self.assertEqual(self.doc["summary"]["task_completions_proven"], 0)

    def test_four_active_groups_overlap_the_ten_high_priority_edges(self):
        self.assertEqual(self.doc["summary"]["active_groups_in_ten_priority_raw_condition_pairs"], 4)
        for index in (8, 10, 47, 57):
            self.assertGreater(self._row(index)["candidate_edge_count"], 0)
            self.assertGreater(self._row(index)["same_event_and_item_edges"], 0)

    def test_giruev_and_genou_are_weaker_relation_shapes(self):
        giruev = self._row(12)
        self.assertEqual(giruev["same_event_and_item_edges"], 0)
        self.assertGreater(giruev["edges_with_item_intersections"], 0)
        genou = self._row(58)
        self.assertEqual(genou["same_event_and_item_edges"], 0)
        self.assertEqual(genou["edges_with_item_intersections"], 0)
        self.assertEqual(genou["same_event_number_edges"], 1)

    def test_terminal_group_has_no_active_request_accept_edges(self):
        terminal = self._row(11)
        self.assertFalse(terminal["active_source_target"])
        self.assertEqual(terminal["candidate_edge_count"], 0)
        self.assertEqual(terminal["controlled_trace_count"], 1)

    def test_evidence_boundaries_are_preserved(self):
        limits = self.doc["limits"]
        self.assertTrue(limits["controlled_response_is_not_historical_player_reply"])
        self.assertTrue(limits["predicate_equivalence_is_not_exact_full_state_match"])
        self.assertTrue(limits["request_accept_edge_is_not_dispatch_proof"])
        self.assertFalse(limits["service_return_proven"])
        self.assertFalse(limits["task_completion_proven"])
        self.assertFalse(limits["gameplay_enabled"])


if __name__ == "__main__":
    unittest.main()
