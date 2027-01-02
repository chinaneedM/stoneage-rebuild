import unittest

from tools import stoneage_quest_nonstation_request_accept_npc_source_bindings as audit


class RequestAcceptNpcSourceBindingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.verify()
        cls.edges = cls.doc["edges"]

    def _edge(self, target, request_script, request_ordinal):
        rows = [row for row in self.edges if row["target_index"] == target
                and row["request_script"] == request_script
                and row["request_ordinal"] == request_ordinal]
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_binding_census_and_floor_distribution(self):
        self.assertEqual(self.doc["summary"]["relation_edges"], 64)
        self.assertEqual(self.doc["summary"]["request_accept_binding_pairs"], 72)
        self.assertEqual(self.doc["summary"]["unique_request_scripts"], 24)
        self.assertEqual(self.doc["summary"]["unique_target_scripts"], 20)
        self.assertEqual(self.doc["summary"]["target_create_bindings"], 21)
        self.assertEqual(self.doc["summary"]["same_create_identity"], 14)
        self.assertEqual(self.doc["summary"]["same_floor"], 15)
        self.assertEqual(self.doc["summary"]["different_floor"], 57)
        self.assertEqual(self.doc["summary"]["same_spawn_coordinate"], 14)
        self.assertEqual(self.doc["summary"]["unresolved_binding_pairs"], 0)

    def test_garuna_cross_letter_pair_is_bound_to_different_floors(self):
        row = self._edge(7, "giiru/event/garunaev4", 3)
        self.assertEqual(row["request_npc_source_binding"]["floor_id"], 31003)
        self.assertEqual(row["target_npc_source_binding"]["floor_id"], 31103)
        self.assertFalse(row["same_floor"])
        self.assertEqual(row["item_reference_intersections"]["request_get_vs_accept_predicate"], [2502])

    def test_quest26_cross_station_pair_is_bound_to_original_stations(self):
        row = self._edge(47, "sainasu/event/event02_2", 2)
        self.assertEqual(row["request_npc_source_binding"]["floor_id"], 1000)
        self.assertEqual(row["target_npc_source_binding"]["floor_id"], 2000)
        self.assertFalse(row["same_floor"])
        self.assertTrue(row["same_event_number"])

    def test_same_npc_and_same_floor_are_not_conflated(self):
        same_npc = self._edge(57, "sainasu/event/event13_1", 2)
        self.assertTrue(same_npc["same_create_identity"])
        self.assertTrue(same_npc["same_floor"])
        self.assertTrue(same_npc["same_spawn_coordinate"])
        same_floor_other_npc = self._edge(12, "giiru/event/giruev2_1", 3)
        self.assertFalse(same_floor_other_npc["same_create_identity"])
        self.assertTrue(same_floor_other_npc["same_floor"])
        self.assertNotEqual(same_floor_other_npc["request_npc_source_binding"]["spawn_coordinate"],
                            same_floor_other_npc["target_npc_source_binding"]["spawn_coordinate"])

    def test_source_bindings_do_not_prove_interaction_or_walkability(self):
        limits = self.doc["limits"]
        self.assertTrue(limits["create_binding_is_static_source_reference"])
        self.assertTrue(limits["floor_and_coordinate_are_not_walkability_or_collision_proof"])
        self.assertTrue(limits["same_floor_does_not_prove_npc_interaction_or_request_dispatch"])
        self.assertFalse(limits["native_dispatch_proven"])
        self.assertFalse(limits["service_return_proven"])
        self.assertFalse(limits["task_completion_proven"])
        self.assertFalse(limits["gameplay_enabled"])


if __name__ == "__main__":
    unittest.main()
