"""Validate the evidence boundary for an NPC stage freeze, not final completion.

A receipt must identify the accepted exact candidate and the same frozen
Windows build's joint run, installer and code-only artifact. This module
does not change the lock, make a release, or activate QUEST_STORY.
"""
import re

SCHEMA="stoneage.character-npc.stage-freeze-receipt.r1"
STATUS="FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE"
REQUIRED_CHECKS={"MAP World Windows portable","CHARACTER_NPC unified original interactions",
                 "MAP World actual recovered25 start","Verify StoneAge bounded governance recovery",
                 "PET governance write authority"}

def require(ok,msg):
    if not ok:raise ValueError(msg)

def hexsha(v,n):
    require(isinstance(v,str) and re.fullmatch("[0-9a-f]{"+str(n)+"}",v) is not None,"exact SHA required")
    return v

def positive(v):
    return type(v) is int and v>0

def validate(r):
    require(r["schema"]==SCHEMA and r["status"]==STATUS and r["module"]=="CHARACTER_NPC","NPC stage receipt identity")
    require(r["owner_authorized_stage_freeze"] is True and r["quest_locked"] is True
            and r["npc_complete"] is False and r["actual_user_pc_verified"] is False
            and r["actual_full_map_scene_verified"] is False and r["all_npc_walk_routes_verified"] is False,
            "stage-only authorization and retained final boundaries")
    require(r["checkpoint"]["repository"]=="chinaneedM/stoneage-rebuild","exact repository")
    for k in ("commit","tree"):hexsha(r["checkpoint"][k],40)
    hexsha(r["candidate_head"],40)
    require(hexsha(r["candidate_tree"],40)==r["checkpoint"]["tree"],"accepted candidate tree")
    require(positive(r["pull_request"]),"exact PR")
    checks=r["ci_runs"];ids=[x["id"] for x in checks];names=[x["name"] for x in checks]
    require(len(checks)>=len(REQUIRED_CHECKS) and len(ids)==len(set(ids)) and all(positive(i) for i in ids)
            and REQUIRED_CHECKS<=set(names) and all(x["conclusion"]=="success" for x in checks),"all exact candidate CI")
    require(r["all_candidate_checks_passed"] is True and r["ci_run_count"]==len(checks),"complete checked candidate")
    w=r["windows"]
    require(positive(w["run_id"]) and positive(w["job_id"])
            and any(x["id"]==w["run_id"] and x["name"]=="MAP World Windows portable" for x in checks),"Windows job bound to CI")
    j=w["joint"]
    exact={"actual_live_visuals":2017,"combined_reference_visuals":2031,"combined_reference_entities":4318,
           "actual_canvas_registered_tags":1906,"actual_tk_function_windows":1313,
           "actual_animation_frames":312,"actual_preview_wraps":12,"actual_shared_draws":20,
           "actual_birth_walk_save_round_trips":4,"actual_combined_birth_save_round_trips":4}
    require(all(type(j.get(k)) is int and j[k]==v for k,v in exact.items()),"full frozen joint scope")
    require(j["frozen_windows"] is True and j["actual_private_source_joint_reference"] is True
            and all(j[k] is False for k in ("actual_full_map_scene_verified","all_npc_walk_routes_verified",
                "original_client_launched","quest_unlocked","combat_enabled","raw_assets_published")),"frozen joint boundaries")
    install=w["install"]
    require(all(install[k] is True for k in ("frozen_windows","complete_owner_install_reuse","all_three_stages_verified",
                "missing_input_rejected","old_resources_and_saves_unchanged")) and install["raw_assets_published"] is False,
                "same-build complete installer acceptance")
    delivery=w["delivery"]
    require(delivery["schema"]=="stoneage.character-npc.owner-delivery.r1" and delivery["combined_reference_visuals"]==2031
            and all(delivery[k] is True for k in ("code_and_derived_only","private_source_joint_verified","full_install_reuse_verified"))
            and all(delivery[k] is False for k in ("actual_user_pc_verified","actual_full_map_scene_verified","quest_unlocked","raw_assets_published")),
                "same-build owner delivery boundary")
    a=w["artifact"]
    require(a["name"]=="stoneage-npc-full-owner-windows-code" and positive(a["id"]) and positive(a["size_in_bytes"])
            and a["run_id"]==w["run_id"] and a["expired"] is False and bool(a["expires_at"]),"accepted code-only artifact")
    require(r["deferred_gap_ledger"]=="research/recovered/STONEAGE-CHARACTER-NPC-RESIDUAL-CLOSURE-LEDGER-20261225.json","exact residual ledger")
    return r["checkpoint"]
