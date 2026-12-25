import unittest
from copy import deepcopy
from tools.stoneage_npc_stage_freeze_gate import validate,SCHEMA,STATUS,REQUIRED_CHECKS

def fixture():
    names=sorted(REQUIRED_CHECKS);checks=[dict(id=i+1,name=n,conclusion="success") for i,n in enumerate(names)]
    run=next(x["id"] for x in checks if x["name"]=="MAP World Windows portable")
    return dict(schema=SCHEMA,status=STATUS,module="CHARACTER_NPC",owner_authorized_stage_freeze=True,
        quest_locked=True,npc_complete=False,actual_user_pc_verified=False,actual_full_map_scene_verified=False,all_npc_walk_routes_verified=False,
        checkpoint=dict(repository="chinaneedM/stoneage-rebuild",commit="a"*40,tree="b"*40),candidate_head="c"*40,candidate_tree="b"*40,
        pull_request=1316,all_candidate_checks_passed=True,ci_run_count=len(checks),ci_runs=checks,
        deferred_gap_ledger="research/recovered/STONEAGE-CHARACTER-NPC-RESIDUAL-CLOSURE-LEDGER-20261225.json",
        windows=dict(run_id=run,job_id=3,joint=dict(frozen_windows=True,actual_private_source_joint_reference=True,
            actual_live_visuals=2017,combined_reference_visuals=2031,combined_reference_entities=4318,
            actual_canvas_registered_tags=1906,actual_tk_function_windows=1313,actual_animation_frames=312,
            actual_preview_wraps=12,actual_shared_draws=20,actual_birth_walk_save_round_trips=4,
            actual_combined_birth_save_round_trips=4,actual_full_map_scene_verified=False,all_npc_walk_routes_verified=False,
            original_client_launched=False,quest_unlocked=False,combat_enabled=False,raw_assets_published=False),
            install=dict(frozen_windows=True,complete_owner_install_reuse=True,all_three_stages_verified=True,
                missing_input_rejected=True,old_resources_and_saves_unchanged=True,raw_assets_published=False),
            delivery=dict(schema="stoneage.character-npc.owner-delivery.r1",combined_reference_visuals=2031,
                code_and_derived_only=True,private_source_joint_verified=True,full_install_reuse_verified=True,
                actual_user_pc_verified=False,actual_full_map_scene_verified=False,quest_unlocked=False,raw_assets_published=False),
            artifact=dict(name="stoneage-npc-full-owner-windows-code",id=4,size_in_bytes=5,run_id=run,expired=False,expires_at="2027-01-24T00:00:00Z")))

class StageFreezeGate(unittest.TestCase):
    def test_complete_stage_receipt_only(self):
        self.assertEqual(validate(fixture())["tree"],"b"*40)
    def test_missing_or_promoted_gate_rejected(self):
        for path,bad in ((("quest_locked",),False),(("npc_complete",),True),(("actual_user_pc_verified",),True),
                         (("candidate_tree",),"a"*40),(("all_candidate_checks_passed",),False),
                         (("windows","joint","combined_reference_visuals"),2030),(("windows","joint","actual_private_source_joint_reference"),False),
                         (("windows","install","all_three_stages_verified"),False),(("windows","delivery","code_and_derived_only"),False),
                         (("windows","artifact","expired"),True)):
            r=fixture();obj=r
            for key in path[:-1]:obj=obj[key]
            obj[path[-1]]=bad
            with self.subTest(path=path),self.assertRaises(ValueError):validate(r)
        r=fixture();r["ci_runs"][0]["conclusion"]="failure"
        with self.assertRaises(ValueError):validate(r)
