import json
import unittest

from tools import stoneage_quest_nonstation_14_target_followup as followup


class NonstationFourteenTargetFollowup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = followup.report()

    def test_source_identity_and_candidate_denominators(self):
        r = self.report
        self.assertEqual(r["sources"]["relation_report_git_blob"], followup.RELATION_BLOB)
        self.assertEqual(r["sources"]["npc_binding_report_git_blob"], followup.NPC_BLOB)
        self.assertEqual(r["sources"]["catalogue_git_blob"], followup.CATALOGUE_BLOB)
        self.assertEqual(r["sources"]["private_npc_zip_bytes"], 995176)
        self.assertEqual(r["sources"]["private_npc_zip_crc_verified"], 2205)
        self.assertEqual(r["summary"]["target_indices"], list(followup.TARGETS))
        self.assertEqual((r["summary"]["targets"], r["summary"]["candidate_edges"]), (14, 30))
        self.assertEqual((r["summary"]["unique_accept_scripts"],
                          r["summary"]["unique_request_scripts"]), (12, 16))
        self.assertEqual(r["summary"]["relation_classes"], {
            "same_script_same_event": 10,
            "cross_script_same_event": 12,
            "request_event_minus_one": 7,
            "other_candidate": 1,
        })
        self.assertEqual(r["summary"]["edges_with_item_reference_intersections"], 8)

    def test_all_edges_bind_exact_script_and_section_hashes(self):
        r = self.report
        self.assertEqual(len(r["edges"]), 30)
        self.assertEqual(len({(e["target_index"], e["target_script"], e["target_ordinal"],
                               e["request_script"], e["request_ordinal"]) for e in r["edges"]}), 30)
        for edge in r["edges"]:
            self.assertEqual(len(edge["target_file_sha256"]), 64)
            self.assertEqual(len(edge["target_section_sha256"]), 64)
            self.assertEqual(len(edge["request_file_sha256"]), 64)
            self.assertEqual(len(edge["request_section_sha256"]), 64)
            self.assertIn(edge["relation_class"], r["summary"]["relation_classes"])
            self.assertIn(edge["target_condition_status"],
                          {"supported_atom", "supported_and", "supported_or",
                           "unsupported", "empty", "missing_detail"})
            self.assertIn(edge["request_condition_status"],
                          {"supported_atom", "supported_and", "supported_or",
                           "unsupported", "missing_detail"})
            self.assertIsInstance(edge["target_action_commands"], list)
            self.assertIsInstance(edge["request_action_commands"], list)

    def test_npc_create_bindings_remain_partial_and_origin_unresolved(self):
        r = self.report
        self.assertEqual(r["summary"]["npc_binding_edges"], 30)
        self.assertEqual(r["summary"]["partial_create_bindings"], 30)
        self.assertEqual(r["summary"]["origin_unresolved"], 30)
        self.assertEqual(len(r["targets"]), 14)
        for target in r["targets"]:
            create = target["target_create"]
            self.assertEqual(target["create_binding_scope"],
                             "PARTIAL_SOURCE_CREATE_REFERENCE_ORIGIN_UNRESOLVED")
            self.assertEqual(create["origin_class"], "UNRESOLVED")
            self.assertTrue(create["path"].endswith(".create"))
            self.assertGreaterEqual(create["floor_id"], 0)
            self.assertEqual(len(create["coordinate"]), 2)
            self.assertEqual(len(create["block_sha256"]), 64)
            self.assertEqual(len(create["file_sha256"]), 64)

    def test_no_dispatch_service_or_player_state_claims(self):
        limits = self.report["limits"]
        self.assertTrue(limits["relation_is_candidate_not_unique_task_chain"])
        self.assertTrue(limits["same_event_number_does_not_prove_dispatch"])
        self.assertTrue(limits["item_reference_intersection_does_not_prove_transfer"])
        self.assertTrue(limits["npc_create_binding_is_static_source_reference"])
        self.assertFalse(limits["native_dispatch_proven"])
        self.assertFalse(limits["npc_interaction_proven"])
        self.assertEqual(limits["service_return_proven"], 0)
        self.assertEqual(limits["player_state_writes_proven"], 0)
        self.assertEqual(limits["save_reload_proven"], 0)
        self.assertEqual(limits["task_completion_proven"], 0)
        self.assertFalse(limits["player_save_read_or_write"])
        self.assertFalse(limits["gameplay_enabled"])
        serialized = json.dumps(self.report, ensure_ascii=False)
        self.assertNotIn("raw_condition", serialized)
        self.assertNotIn("raw_operand", serialized)
        self.assertNotIn("source_text", serialized)


if __name__ == "__main__":
    unittest.main()
