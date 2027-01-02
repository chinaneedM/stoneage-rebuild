import unittest

from tools import stoneage_quest_nonstation_request_accept_source_relation_candidates as audit


class RequestAcceptSourceRelationCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.edges = cls.doc["edges"]

    def _edge(self, target, request_script, ordinal):
        rows = [row for row in self.edges if row["target_index"] == target
                and row["request_script"] == request_script
                and row["request_ordinal"] == ordinal]
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_candidate_matrix_denominators_and_classifications(self):
        self.assertEqual(self.doc["summary"]["candidate_edges"], 64)
        self.assertEqual(self.doc["summary"]["unique_request_sections"], 36)
        self.assertEqual(self.doc["summary"]["target_openings_with_candidates"], 23)
        self.assertEqual(self.doc["summary"]["same_event_number_edges"], 32)
        self.assertEqual(self.doc["summary"]["same_script_edges"], 14)
        self.assertEqual(self.doc["summary"]["edges_with_item_intersections"], 42)
        self.assertEqual(self.doc["summary"]["source_catalogue_request_sections"], 81)
        self.assertEqual(self.doc["summary"]["source_catalogue_script_files"], 295)
        self.assertEqual(self.doc["summary"]["source_catalogue_event_blocks"], 1349)

    def test_reciprocal_garuna_cross_letter_item_edges(self):
        a = self._edge(7, "giiru/event/garunaev4", 3)
        self.assertEqual(a["item_reference_intersections"]["request_get_vs_accept_predicate"], [2502])
        self.assertEqual(a["item_reference_intersections"]["request_get_vs_accept_delete"], [2502])
        b = self._edge(9, "giiru/event/garunaev1", 3)
        self.assertEqual(b["item_reference_intersections"]["request_get_vs_accept_predicate"], [2501])
        self.assertEqual(b["item_reference_intersections"]["request_get_vs_accept_delete"], [2501])

    def test_quest26_cross_station_and_quest13_request_item_edges(self):
        q26 = self._edge(47, "sainasu/event/event02_2", 2)
        self.assertTrue(q26["same_event_number"])
        self.assertEqual(q26["item_reference_intersections"]["request_get_vs_accept_predicate"], [2415])
        self.assertEqual(q26["item_reference_intersections"]["request_get_vs_accept_delete"], [2415])
        q13 = self._edge(57, "sainasu/event/event13_1", 2)
        self.assertTrue(q13["same_event_number"])
        self.assertEqual(q13["item_reference_intersections"]["request_get_vs_accept_delete"], [2431])
        self.assertEqual(q13["item_reference_intersections"]["request_get_vs_accept_predicate"], [])

    def test_seimu_shared_item_and_event_number_edges(self):
        q34 = self._edge(59, "seimu/event/event01_1", 0)
        q33 = self._edge(60, "seimu/event/event01_1", 1)
        self.assertTrue(q34["same_event_number"])
        self.assertTrue(q33["same_event_number"])
        self.assertEqual(q34["item_reference_intersections"]["request_get_vs_accept_predicate"], [2603])
        self.assertEqual(q33["item_reference_intersections"]["request_get_vs_accept_delete"], [2603])

    def test_candidates_do_not_prove_runtime_or_completion(self):
        limits = self.doc["limits"]
        self.assertTrue(limits["same_event_number_does_not_prove_same_dispatch"])
        self.assertTrue(limits["numeric_item_intersection_does_not_prove_item_transfer"])
        self.assertFalse(limits["native_dispatch_proven"])
        self.assertFalse(limits["service_return_proven"])
        self.assertFalse(limits["task_completion_proven"])
        self.assertFalse(limits["player_save_read_or_write"])
        self.assertFalse(limits["gameplay_enabled"])


if __name__ == "__main__":
    unittest.main()
