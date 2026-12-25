"""Protect project-wide two-axis policy against silent cross-conversation task drift."""
import json
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DOC=ROOT/"docs"
JSON=ROOT/"research/recovered/STONEAGE-RESTORATION-TWO-AXIS-GOVERNANCE-R1.json"

class TwoAxisGovernance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=json.loads(JSON.read_text(encoding="utf-8"))
        cls.protocol=(DOC/"PROJECT-CONTINUITY-PROTOCOL-R1.md").read_text(encoding="utf-8")
        cls.design=(DOC/"DESIGN-DECISIONS.md").read_text(encoding="utf-8")
        cls.module=(DOC/"RESTORATION-MODULE-FIRST-20261102.md").read_text(encoding="utf-8")
        cls.pet=(DOC/"STONEAGE-PET-CHRONOLOGICAL-RESTORATION-ORDER-R1.md").read_text(encoding="utf-8")

    def test_startup_reads_and_precedence(self):
        d=self.d
        self.assertIn("## 22. Project-wide two-axis",self.protocol)
        self.assertIn("## DD-033 —",self.design)
        for p in d["startup_required_reads"]:
            self.assertIn(p,self.protocol, p)
        self.assertIn("PET-OFFICIAL-CHRONOLOGY-01",self.protocol)
        self.assertIn("explicit user",self.protocol)
        self.assertEqual(d["source_of_truth"],"CURRENT_REMOTE_GITHUB_MAIN_AND_VERSIONED_PROTOCOL")

    def test_single_active_module_and_order(self):
        d=self.d; modules=d["modules_in_order"]
        self.assertEqual(len(modules),7)
        self.assertEqual([x["module"] for x in modules],
                ["PET","MAP_WORLD","CHARACTER_NPC","ITEM_EQUIPMENT_SHOP","QUEST_STORY","GAMEPLAY_SYSTEM","CROSS_MODULE_REVIEW"])
        lock=json.loads((ROOT/"research/recovered/STONEAGE-REPOSITORY-DEPENDENCY-LOCK-R1.json").read_text(encoding="utf-8"))
        freeze=lock.get("npc_stage_freeze")
        quest=lock.get("quest_story_activation")
        if quest is not None:
            from tools.stoneage_context_recovery_r3 import module_authority,MAIN
            from tools.stoneage_npc_stage_freeze_gate import validate
            self.assertEqual([x["status"] for x in modules],["FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE"]*4+["ACTIVE","LOCKED_NOT_ACTIVE","LOCKED_NOT_ACTIVE"])
            self.assertEqual(d["architecture"]["current_active_module"],"QUEST_STORY")
            self.assertEqual(d["quest_story_activation_20261225"],quest)
            self.assertEqual(d["character_npc_stage_freeze_20261225"],freeze)
            self.assertEqual(d["character_npc_full_reactivation_20261222"],lock["active_module_transition"])
            self.assertEqual(module_authority(lock)[:2],("QUEST_STORY",MAIN))
            receipt=json.loads((ROOT/freeze["receipt_path"]).read_text(encoding="utf-8"))
            self.assertEqual(validate(receipt),{k:v for k,v in freeze["npc_checkpoint"].items() if k!="status"})
            entry=(DOC/"PROJECT-CONTINUITY-PROTOCOL-R2.md").read_text(encoding="utf-8").split("<!-- STONEAGE-ACTIVE-GOVERNANCE-END -->",1)[0]
            self.assertIn("RESTORATION_ALLOWED",entry);self.assertIn("QUEST_STORY 唯一活跃",entry)
            return
        if freeze is not None:
            from tools.stoneage_context_recovery_r3 import module_authority,MAIN
            from tools.stoneage_npc_stage_freeze_gate import validate
            self.assertEqual([x["status"] for x in modules].count("ACTIVE"),0)
            self.assertTrue(all(x["status"]=="FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE" for x in modules[:4]))
            self.assertTrue(all(x["status"]=="LOCKED_NOT_ACTIVE" for x in modules[4:]))
            self.assertEqual(d["architecture"]["current_active_module"],"NPC_STAGE_FROZEN")
            self.assertEqual(d["architecture"]["next_frontier"],"AWAIT_EXPLICIT_QUEST_STAGE_ACTIVATION")
            self.assertEqual(d["character_npc_stage_freeze_20261225"],freeze)
            self.assertEqual(d["character_npc_full_reactivation_20261222"],lock["active_module_transition"])
            self.assertEqual(module_authority(lock)[:2],("NPC_STAGE_FROZEN",MAIN))
            receipt=json.loads((ROOT/freeze["receipt_path"]).read_text(encoding="utf-8"))
            self.assertEqual(validate(receipt),{k:v for k,v in freeze["npc_checkpoint"].items() if k!="status"})
            self.assertFalse(lock["pet_active"]);self.assertTrue(lock["npc_locked"])
            self.assertEqual(d["map_npc_quest_owner_order_20261221"]["required_sequence"],["MAP_WORLD","CHARACTER_NPC","QUEST_STORY"])
            entry=(DOC/"PROJECT-CONTINUITY-PROTOCOL-R2.md").read_text(encoding="utf-8").split("<!-- STONEAGE-ACTIVE-GOVERNANCE-END -->",1)[0]
            self.assertIn("GOVERNANCE_ONLY",entry);self.assertIn("QUEST_STORY锁定",entry)
            return
        self.assertEqual([x["status"] for x in modules].count("ACTIVE"),1)
        self.assertEqual(modules[0]["status"],"FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE")
        self.assertEqual(modules[1]["status"],"FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE")
        self.assertEqual(modules[2]["status"],"ACTIVE")
        self.assertEqual(modules[3]["status"],"FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE")
        self.assertTrue(all(x["status"]=="LOCKED_NOT_ACTIVE" for x in modules[4:]))
        self.assertEqual(d["architecture"]["current_active_module"],"CHARACTER_NPC")
        self.assertEqual(d["architecture"]["next_frontier"],"BATCH_ALL_SOURCE_QUALIFIED_NPC_PLACEMENTS_VISUALS_AND_DIALOGUE_BEFORE_QUEST")
        lock=json.loads((ROOT/"research/recovered/STONEAGE-REPOSITORY-DEPENDENCY-LOCK-R1.json").read_text(encoding="utf-8"))
        self.assertEqual(d["item_equipment_shop_stage_transition_20261215"],lock["prior_item_module_transition_20261215"])
        self.assertEqual(d["map_world_expansion_reactivation_20261217"],lock["prior_map_world_expansion_transition_20261217"])
        self.assertEqual(d["character_npc_full_reactivation_20261222"],lock["active_module_transition"])
        self.assertEqual(d["map_stage_transition_20261215"]["active_module"],"MAP_WORLD")
        self.assertFalse(lock["pet_active"])
        self.assertFalse(lock["active_module_transition"]["private_pet_runtime_verified"])
        self.assertFalse(lock["active_module_transition"]["pet_complete"])
        self.assertFalse(lock["npc_locked"])
        active=lock["active_module_transition"]
        self.assertEqual(active["active_module"],"CHARACTER_NPC")
        self.assertTrue(active["quest_locked"])
        self.assertFalse(active["item_complete"])
        self.assertEqual(active["item_checkpoint"]["status"],"FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE")
        self.assertFalse(active["npc_complete"])
        self.assertEqual(active["npc_checkpoint"]["status"],"HISTORICAL_FIRST_STAGE_CHECKPOINT_REOPENED")
        self.assertEqual(active["map_checkpoint"]["status"],"FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE")
        self.assertEqual(active["map_checkpoint"]["commit"],"caad1a6007c69997d62ffbb6153c7d7efa5a843f")
        self.assertTrue(active["map_stage_resource_acceptance"])
        self.assertTrue(active["full_1067_joint_private_acceptance"])
        self.assertFalse(active["actual_all_map_walkability_verified"])
        self.assertTrue(active["quest_requires_npc_acceptance"])
        self.assertEqual(active["source_qualified_maps"],1067)
        receipt=json.loads((ROOT/active["map_resource_receipt"]).read_text(encoding="utf-8"))
        self.assertEqual(receipt["report"]["passed_floor_count"],1067)
        self.assertEqual(receipt["report"]["failed_floor_count"],0)
        self.assertTrue(receipt["report"]["all_canonical_floors_sampled"])
        self.assertEqual(d["character_npc_stage_transition_20261215"]["active_module"],"CHARACTER_NPC")
        item_review=d["npc_to_item_stage_review_20261215"]
        self.assertEqual(item_review,lock["prepared_item_stage_transition"])
        self.assertEqual(item_review["status"],"PREPARED_NOT_ACTIVE")
        self.assertTrue(item_review["prior_actual_npc_stage_verified"])
        self.assertFalse(item_review["owner_explicit_next_module_approval_recorded"])
        self.assertEqual(item_review["npc_checkpoint"]["commit"],active["npc_checkpoint"]["commit"])
        self.assertEqual(active["active_writer"],"chinaneedM/stoneage-rebuild")
        self.assertFalse(active["map_complete"])
        self.assertFalse(active["current_private_windows_joint_verified"])
        self.assertFalse(active["user_local_latest_launch_verified"])
        review=d["map_to_npc_stage_review_20261215"]
        self.assertEqual(review,lock["prepared_next_module_transition"])
        self.assertEqual(review["status"],"PREPARED_NOT_ACTIVE")
        self.assertEqual(review["current_module"],"MAP_WORLD")
        self.assertEqual(review["proposed_next"],"CHARACTER_NPC")
        self.assertTrue(review["prior_actual_map_stage_verified"])
        for key in ("current_private_windows_joint_verified","user_local_latest_launch_verified",
                    "map_complete","owner_explicit_next_module_approval_recorded"):
            self.assertIs(review[key],False)
        self.assertIn("单一",self.module)
        order=d["map_npc_quest_owner_order_20261221"]
        self.assertEqual(order["required_sequence"],["MAP_WORLD","CHARACTER_NPC","QUEST_STORY"])
        self.assertEqual(order["active_module"],"MAP_WORLD")
        self.assertEqual(order["next_module_after_map_acceptance"],"CHARACTER_NPC")
        self.assertTrue(order["quest_requires_npc_acceptance"])
        self.assertFalse(order["stage_transition_now"])
        self.assertTrue(order["existing_item_checkpoint_unchanged"])
        entry=(DOC/"PROJECT-CONTINUITY-PROTOCOL-R2.md").read_text(encoding="utf-8").split("<!-- STONEAGE-ACTIVE-GOVERNANCE-END -->",1)[0]
        self.assertIn("全地图还原→NPC全量还原→任务",entry)
        self.assertIn("NPC验收前QUEST_STORY锁定",entry)

    def test_actual_restoration_gate_not_bounded_review(self):
        d=self.d
        gate=d["pet_actual_restoration_gate_20261126"]
        self.assertIn("## 29. Actual complete pet restoration",self.protocol)
        self.assertEqual(d["architecture"]["work_axis"],"ONE_ACTIVE_CONTENT_MODULE_WITH_EXPLICIT_OWNER_STAGE_TRANSITION_AND_DEFERRED_FINAL_ACCEPTANCE")
        self.assertEqual(d["module_switch_gate"],"OWNER_AUTHORIZED_STAGE_TRANSITION_WITH_EXPLICIT_DEFERRED_GAPS_AND_FINAL_INTEGRATED_ACCEPTANCE")
        for key in ("source_bounded_review_is_not_completion","prior_closure_request_withdrawn","missing_fields_are_not_complete","explicit_user_acceptance_and_switch_required","source_bounded_delivery_receipts_retained"):
            self.assertIs(gate[key],True,key)
        self.assertIs(gate["npc_unlocked"],False)
        self.assertIsNone(gate["official_species_count"])
        self.assertEqual(gate["active_module"],"PET")
        self.assertEqual(gate["required_deliverable"],"INTEGRATED_PRIVATE_OFFLINE_VISUAL_PER_PET_ATLAS")
        self.assertEqual(set(gate["required_fields"]),{
            "identity_and_version","family","elements","initial_hp_attack_defense_agility_ranges",
            "individual_and_total_growth_ranges","innate_and_learnable_skills",
            "capture_locations_coordinates_levels","all_acquisition_methods","encyclopedia_text",
            "portrait_model_actions_directions","evolution_fusion_rebirth_riding_relations",
            "provenance_conflicts_missing_vs_not_applicable"})
        constitution=(DOC/"STONEAGE-GLOBAL-TWO-AXIS-RESTORATION-CONSTITUTION-R1.md").read_text(encoding="utf-8")
        self.assertIn("2026-11-26 实际完整复原验收",constitution)

    def test_year_axis_is_not_one_module_frontier(self):
        d=self.d
        self.assertEqual(d["architecture"]["current_research_frontier_year_provisional"],1999)
        self.assertIn("each later module restarts its own earliest year",d["architecture"]["independence"])
        self.assertIn("NOT_YEAR_AUDITED",d["unstudied_year_status"])
        self.assertIn("SOURCE_BOUNDED_REVIEWED",d["completed_year_status"])
        self.assertIn("未来",self.pet)

    def test_version_key_and_source_status(self):
        d=self.d
        self.assertEqual(d["version_identity_required_fields"],[
            "product_line_id","region_code","official_operator","server_or_service_era",
            "official_version_or_build_or_unknown","effective_date_or_interval_or_unknown"
        ])
        self.assertIn("source_locator_or_sha",d["cross_module_event_required_fields"])
        self.assertIn("reopen_trigger",d["cross_module_event_required_fields"])
        self.assertIn("DISPUTED_SOURCE",d["source_status_values"])
        self.assertIn("IN_WORLD_SOURCE_CHRONOLOGY",d["time_semantics"])

    def test_world_lore_does_not_inherit_release_date(self):
        d=self.d
        self.assertIn("actual_operator_release",d["timeline_strata"])
        self.assertIn("actual_in_world_lore",d["timeline_strata"])
        self.assertIn("marketing_or_developer_design_intent",d["timeline_strata"])
        self.assertIn("future_reconstruction_design",d["timeline_strata"])
        self.assertIn("do not prove relationship",d["history_to_gameplay_causality"])
        self.assertIn("without independent",d["identity_merge_requirements"].lower())
        self.assertTrue(d["cannot_reinterpret_as_runtime_proof"])

    def test_old_current_and_phase_unchanged(self):
        d=self.d
        self.assertEqual(d["current_state_complete_historical_git_blob_unmodified"],
                         "c89e0e33537990aa2132b47c40fef49a985a935c")
        self.assertEqual(d["stage_A"],"7_PARTIAL_2_OPEN")
        self.assertEqual(d["stage_B_wiki"],"GATED")
        self.assertEqual(d["r79"],"PAUSED_NON_BLOCKING")
        self.assertIsNone(d["overall_completion_percent"])


    def test_stage_a_frozen_historical_prefix_survives_module_policy_updates(self):
        import hashlib
        from tools.stoneage_stage_a_review_packet import DEFAULT
        manifest=json.loads(DEFAULT.read_text(encoding="utf-8"))
        pin=next(x for x in manifest["preserved_historical_prefixes"]
                 if x["path"]=="docs/PROJECT-CONTINUITY-PROTOCOL-R1.md")
        body=(ROOT/pin["path"]).read_bytes()
        self.assertGreaterEqual(len(body),pin["bytes"])
        self.assertEqual(hashlib.sha256(body[:pin["bytes"]]).hexdigest(),pin["sha256"])

if __name__=="__main__":
    unittest.main()
