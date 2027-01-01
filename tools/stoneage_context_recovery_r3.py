"""Read-only, bounded governance recovery receipt for StoneAge's multi-repo layout.

A historical module pin is not a live module HEAD or CI receipt. No network or
checkout mutations. The caller must independently resolve live refs and CI.
"""
import argparse
import json
import re
import subprocess

LOCK = "research/recovered/STONEAGE-REPOSITORY-DEPENDENCY-LOCK-R1.json"
ARCHIVE = "docs/CURRENT-STATE.md"
R1 = "docs/PROJECT-CONTINUITY-PROTOCOL-R1.md"
R2 = "docs/PROJECT-CONTINUITY-PROTOCOL-R2.md"
MAIN = "chinaneedM/stoneage-rebuild"
PET = "chinaneedM/stoneage-pet"
ASSETS = "chinaneedM/stoneage-assets"
ARCHIVE_SIZE = 2709173
ARCHIVE_BLOB = "c89e0e33537990aa2132b47c40fef49a985a935c"
ENTRY_END = "<!-- STONEAGE-ACTIVE-GOVERNANCE-END -->"
MODE_PREFIX = "<!-- STONEAGE-WORK-MODE:"
MODE_LINE = MODE_PREFIX + " GOVERNANCE_ONLY -->"
RESUME_LINE = MODE_PREFIX + " RESTORATION_ALLOWED -->"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def git(root, *args):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(root), *args],
        stderr=subprocess.PIPE,
    )


def sha(value):
    require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value),
            "full SHA required")
    return value


def tree(root, head):
    sha(head)
    require(git(root, "rev-parse", head + "^{commit}").decode().strip() == head,
            "exact commit required")
    return sha(git(root, "rev-parse", head + "^{tree}").decode().strip())


def blob(root, head, path):
    row = git(root, "ls-tree", "-z", head, "--", path)
    require(row.count(b"\0") == 1, "required unique blob missing: " + path)
    meta, name = row[:-1].split(b"\t", 1)
    mode, kind, oid = meta.decode().split()
    require(name.decode() == path and kind == "blob" and mode in ("100644", "100755"),
            "invalid regular blob: " + path)
    return sha(oid)


def pin(row, expected_repo):
    require(row.get("repository") == expected_repo, "repository identity mismatch")
    return {"repository": expected_repo, "commit": sha(row["commit"]),
            "tree": sha(row["tree"]), "scope": "HISTORICAL_LOCK_NOT_LIVE_HEAD"}


def active_entry(raw):
    """Preserve the frozen R1 prefix and display exactly the marked current R2 section."""
    lines = raw.decode("utf-8").splitlines(keepends=True)
    ends = [i for i, line in enumerate(lines) if line.rstrip("\r\n") == ENTRY_END]
    require(len(ends) == 1, "missing or ambiguous active entry")
    section = "".join(lines[:ends[0] + 1])
    require(len(section.encode("utf-8")) <= 4096, "review active entry growth")
    require(all(term in section for term in ("专项", "暂缓", "PET", "NPC",
                                             "精确", "历史", "回退")),
            "review governance gates")
    return section


def work_gate(entry, requested=None):
    """Current committed owner directive; absence/ambiguity fails closed."""
    modes = [line for line in entry.splitlines() if MODE_PREFIX in line]
    require(modes in ([MODE_LINE], [RESUME_LINE]), "missing, ambiguous or unsupported work mode")
    require(requested in (None, "governance", "restoration"), "unknown requested work scope")
    allowed = modes == [RESUME_LINE]
    require(allowed or requested != "restoration", "restoration paused by owner directive")
    return {"mode": "RESTORATION_ALLOWED" if allowed else "GOVERNANCE_ONLY",
            "restoration_allowed": allowed, "requested_scope": requested,
            "resume_requires_explicit_owner_decision": not allowed}


def module_authority(lock):
    # Ownership of the frozen PET archive is distinct from active development.
    tr = lock["pet"]["authority_transition"]
    require(tr["state"] == "ACTIVE" and
            tr["current_writer"] == PET, "authority or module gate differs: reconcile before resume")
    stage = lock.get("active_module_transition")
    freeze = lock.get("npc_stage_freeze")
    quest = lock.get("quest_story_activation")
    if quest is not None:
        require(freeze is not None, "quest requires frozen NPC receipt")
        previous=dict(lock); del previous["quest_story_activation"]
        prior,writer,checkpoint=module_authority(previous)
        require(prior=="NPC_STAGE_FROZEN" and writer==MAIN and
                quest["schema"]=="stoneage.quest_story.stage_activation.r1" and
                quest["active_module"]=="QUEST_STORY" and quest["active_writer"]==MAIN and
                quest["owner_authorization_kind"]=="EXPLICIT_OWNER_QUEST_ACTIVATION" and
                bool(quest["owner_authorization"]) and quest["npc_locked"] is True and
                quest["quest_locked"] is False and quest["allow_content_writes"] is True and
                quest["combat_locked"] is True and quest["quest_complete"] is False and
                quest["npc_complete"] is False and quest["actual_user_pc_verified"] is False and
                quest["actual_full_map_scene_verified"] is False and
                quest["npc_checkpoint"]==freeze["npc_checkpoint"] and
                quest["npc_freeze_receipt_blob"]==freeze["receipt_blob"], "invalid quest activation or promoted acceptance")
        sha(quest["prior_main_commit"]); sha(quest["prior_main_tree"])
        return "QUEST_STORY", MAIN, checkpoint
    if freeze is not None:
        require(freeze["schema"]=="stoneage.npc_stage_freeze_hold.r1" and
                freeze["status"]=="FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE" and
                freeze["active_module"]=="NPC_STAGE_FROZEN" and freeze["active_writer"]==MAIN and
                freeze["owner_authorization_kind"]=="EXPLICIT_OWNER_FREEZE_WITHOUT_QUEST_ACTIVATION" and
                bool(freeze["owner_authorization"]) and freeze["next_module"]=="QUEST_STORY" and
                lock["npc_locked"] is True and freeze["npc_locked"] is True and freeze["quest_locked"] is True and
                freeze["allow_content_writes"] is False and freeze["npc_complete"] is False and
                freeze["actual_user_pc_verified"] is False and freeze["actual_full_map_scene_verified"] is False and
                freeze["receipt_path"]=="research/recovered/STONEAGE-CHARACTER-NPC-STAGE-FREEZE-RECEIPT-20261225.json" and
                stage["active_module"]=="CHARACTER_NPC" and stage["npc_locked"] is False,
                "NPC freeze hold lacks explicit stage authorization or promotes completion")
        require(freeze["npc_checkpoint"]["status"]=="FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE","NPC freeze checkpoint scope")
        pin(freeze["npc_checkpoint"],MAIN);sha(freeze["receipt_blob"])
        historical=dict(lock,npc_locked=False);del historical["npc_stage_freeze"]
        previous,writer,checkpoint=module_authority(historical)
        require(previous=="CHARACTER_NPC" and writer==MAIN,"invalid prior active NPC transition")
        return "NPC_STAGE_FROZEN",MAIN,checkpoint
    if stage is None:
        require(lock["pet_active"] is True and lock["npc_locked"] is True, "module gate: missing active module transition")
        return "PET", PET, None
    require(stage["schema"] == "stoneage.module_stage_transition.r1" and
            lock["pet_active"] is False and stage["active_module"] in ("MAP_WORLD","CHARACTER_NPC","ITEM_EQUIPMENT_SHOP") and
            stage["active_writer"] == MAIN and
            stage["private_pet_runtime_verified"] is False and stage["pet_complete"] is False,
            "inconsistent active module transition")
    module = stage["active_module"]
    require(lock["npc_locked"] is (module != "CHARACTER_NPC") and
            stage["npc_locked"] is lock["npc_locked"], "NPC lock differs from active module")
    prepared = lock.get("prepared_next_module_transition")
    if prepared is not None:
        # A stage review is not permission to change writers. A separate
        # accepted transition is needed; do not infer activation from a plan.
        require(prepared["schema"] == "stoneage.module_stage_review.r1" and
                prepared["status"] == "PREPARED_NOT_ACTIVE" and
                prepared["current_module"] == "MAP_WORLD" and
                prepared["proposed_next"] == "CHARACTER_NPC" and
                prepared["proposed_writer"] == MAIN and
                prepared["owner_explicit_next_module_approval_recorded"] is False and
                prepared["map_complete"] is False and
                prepared["current_private_windows_joint_verified"] is False and
                prepared["user_local_latest_launch_verified"] is False,
                "prepared module review cannot unlock NPC or promote final acceptance")
        pin(prepared["map_checkpoint"], MAIN)
        require(pin(prepared["pet_checkpoint"], PET) == pin(stage["pet_checkpoint"], PET),
                "prepared stage PET checkpoint differs")
    full_npc = (module == "CHARACTER_NPC" and
                stage.get("owner_authorization_kind") == "EXPLICIT_OWNER_SEQUENCE_AND_CONTEXTUAL_CONTINUE")
    if full_npc:
        prior=lock.get("prior_map_world_expansion_transition_20261217")
        require(prior is not None and prior["active_module"]=="MAP_WORLD" and
                prior["map_expansion"] is True and bool(stage["owner_authorization"]) and
                stage["map_stage_resource_acceptance"] is True and
                stage["full_1067_joint_private_acceptance"] is True and
                stage["source_qualified_maps"]==1067 and
                stage["map_resource_receipt"]=="research/recovered/STONEAGE-MAP-WORLD-1067-OWNER-JOINT-ACCEPTANCE-20261222.json" and
                stage["quest_locked"] is True and stage["quest_requires_npc_acceptance"] is True and
                stage["map_expansion"] is False and stage["map_complete"] is False and
                stage["npc_complete"] is False and stage["item_complete"] is False and
                stage["actual_all_map_walkability_verified"] is False and
                stage["held_map_147_default_selected"] is False and
                stage["current_private_windows_joint_verified"] is False and
                stage["user_local_latest_launch_verified"] is False and
                stage["map_checkpoint"]["status"]=="FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE" and
                stage["npc_checkpoint"]["status"]=="HISTORICAL_FIRST_STAGE_CHECKPOINT_REOPENED" and
                pin(stage["pet_checkpoint"],PET)==pin(prior["pet_checkpoint"],PET) and
                pin(stage["npc_checkpoint"],MAIN)==pin(prior["npc_checkpoint"],MAIN) and
                stage["item_checkpoint"]==prior["item_checkpoint"],
                "full NPC activation lacks accepted map-stage scope or promotes final acceptance")
        pin(stage["map_checkpoint"],MAIN)
        require(stage["map_checkpoint"]["commit"]==sha(stage["prepared_review_commit"]) and
                stage["map_checkpoint"]["tree"]==sha(stage["prepared_review_tree"]),
                "full NPC map checkpoint differs")
        module_authority(dict(lock,active_module_transition=prior,npc_locked=True))
    elif module in ("CHARACTER_NPC", "ITEM_EQUIPMENT_SHOP"):
        require(prepared is not None and
                stage["owner_authorization_kind"] == "CONTEXTUAL_CONTINUE_AFTER_STAGE_PROPOSAL" and
                bool(stage["owner_authorization"]) and
                stage["map_checkpoint"]["status"] == "FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE" and
                pin(stage["map_checkpoint"], MAIN) == pin(prepared["map_checkpoint"], MAIN) and
                stage["map_complete"] is False and
                stage["current_private_windows_joint_verified"] is False and
                stage["user_local_latest_launch_verified"] is False,
                "NPC activation lacks accepted stage review or promotes final acceptance")
        sha(stage["prepared_review_commit"])
        sha(stage["prepared_review_tree"])
    item_review = lock.get("prepared_item_stage_transition")
    if module == "ITEM_EQUIPMENT_SHOP":
        require(item_review is not None and
                item_review["schema"] == "stoneage.module_stage_review.r1" and
                item_review["status"] == "PREPARED_NOT_ACTIVE" and
                item_review["current_module"] == "CHARACTER_NPC" and
                item_review["proposed_next"] == module and
                item_review["proposed_writer"] == MAIN and
                item_review["prior_actual_npc_stage_verified"] is True and
                item_review["owner_explicit_next_module_approval_recorded"] is False and
                item_review["npc_complete"] is False and stage["npc_complete"] is False and
                item_review["current_private_windows_joint_verified"] is False and
                item_review["user_local_latest_launch_verified"] is False and
                stage["npc_checkpoint"]["status"] == "FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE" and
                pin(stage["npc_checkpoint"], MAIN) == pin(item_review["npc_checkpoint"], MAIN) and
                pin(stage["map_checkpoint"], MAIN) == pin(item_review["map_checkpoint"], MAIN) and
                pin(stage["pet_checkpoint"], PET) == pin(item_review["pet_checkpoint"], PET),
                "item activation lacks accepted NPC stage review or promotes final acceptance")
    elif module=="MAP_WORLD" and stage.get("map_expansion") is True:
        prior=lock.get("prior_item_module_transition_20261215")
        require(prior is not None and item_review is not None and
                prior["active_module"]=="ITEM_EQUIPMENT_SHOP" and
                stage["owner_authorization_kind"]=="EXPLICIT_OWNER_MAP_EXPANSION_BEFORE_QUEST" and
                bool(stage["owner_authorization"]) and stage["quest_locked"] is True and
                stage["map_complete"] is False and stage["npc_complete"] is False and
                stage["item_complete"] is False and
                stage["current_private_windows_joint_verified"] is False and
                stage["user_local_latest_launch_verified"] is False and
                stage["map_checkpoint"]["status"]=="HISTORICAL_FIRST_STAGE_CHECKPOINT_REOPENED" and
                stage["item_checkpoint"]["status"]=="FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE" and
                pin(stage["map_checkpoint"],MAIN)==pin(prior["map_checkpoint"],MAIN) and
                pin(stage["npc_checkpoint"],MAIN)==pin(prior["npc_checkpoint"],MAIN) and
                pin(stage["pet_checkpoint"],PET)==pin(prior["pet_checkpoint"],PET),
                "map expansion lacks owner authorization or promotes final acceptance")
        pin(stage["item_checkpoint"],MAIN)
        require(stage["item_checkpoint"]["commit"]==stage["prepared_review_commit"] and
                stage["item_checkpoint"]["tree"]==stage["prepared_review_tree"],
                "map expansion item checkpoint differs")
        # Validate the historical transition using the original strict gate.
        module_authority(dict(lock,active_module_transition=prior))
    elif not full_npc:
        require(item_review is None, "item stage review cannot change active module")
    checkpoint = stage["pet_checkpoint"]
    require(checkpoint["status"] == "FROZEN_STAGE_REFERENCE_PRIVATE_ACCEPTANCE_DEFERRED",
            "invalid PET stage checkpoint")
    return module, MAIN, pin(checkpoint, PET)


def receipt(root, head, pet_root=None, pet_head=None, *, startup=False, work_scope=None):
    require(work_scope is None or startup, "work scope requires startup receipt")
    t = tree(root, head)
    bindings = {p: blob(root, head, p) for p in (LOCK, ARCHIVE, R1, R2)}
    lock = json.loads(git(root, "cat-file", "blob", bindings[LOCK]))
    require(lock["schema"] == "stoneage.repository_dependency_lock.r1", "lock schema")
    require(lock["governance"]["repository"] == MAIN, "governance identity")
    archive_size = int(git(root, "cat-file", "-s", bindings[ARCHIVE]))
    require(bindings[ARCHIVE] == lock["governance"]["current_archive_blob"] ==
            ARCHIVE_BLOB and archive_size == ARCHIVE_SIZE, "historical archive mismatch")
    pp = pin(lock["pet"], PET)
    ap = pin(lock["assets"], ASSETS)
    module, writer, frozen_pet = module_authority(lock)
    stage=lock.get("active_module_transition",{})
    if module in ("CHARACTER_NPC","NPC_STAGE_FROZEN","QUEST_STORY") and stage.get("full_1067_joint_private_acceptance") is True:
        evidence=json.loads(git(root,"cat-file","blob",blob(root,head,stage["map_resource_receipt"])))
        report=evidence["report"]
        require(evidence["schema"]=="stoneage.map-world.1067-owner-joint-acceptance-receipt.r1" and
                report["requested_floor_count"]==report["passed_floor_count"]==1067 and
                report["failed_floor_count"]==0 and report["all_canonical_floors_sampled"] is True and
                report["all_floor_walkability_verified"] is False and report["held_147_default_selected"] is False and
                report["player_state_or_saves_modified"] is False,
                "full NPC activation map acceptance receipt mismatch")
    if module in ("NPC_STAGE_FROZEN","QUEST_STORY"):
        freeze=lock["npc_stage_freeze"]
        require(blob(root,head,freeze["receipt_path"])==freeze["receipt_blob"],"NPC stage receipt identity mismatch")
        proof=json.loads(git(root,"cat-file","blob",freeze["receipt_blob"]))
        try:
            from tools.stoneage_npc_stage_freeze_gate import validate
        except ModuleNotFoundError as exc:
            if exc.name!="tools":raise
            from stoneage_npc_stage_freeze_gate import validate
        checkpoint=validate(proof)
        require(pin(checkpoint,MAIN)==pin(freeze["npc_checkpoint"],MAIN),"NPC stage receipt checkpoint mismatch")
        expected_mode="GOVERNANCE_ONLY" if module=="NPC_STAGE_FROZEN" else "RESTORATION_ALLOWED"
        require(work_gate(active_entry(git(root,"cat-file","blob",bindings[R2])))["mode"]==expected_mode,
                "active stage and restoration mode mismatch")
    result = {"schema": "STONEAGE-R3-GOVERNANCE-RECOVERY-V1",
              "head": head, "tree": t, "bindings": bindings,
              "archive_bytes": archive_size, "archive_identity": "PASS",
              "pet_writer": PET, "npc_locked": lock["npc_locked"],
              "active_module": module, "active_writer": writer,
              "pet_historical_pin": pp, "assets_historical_pin": ap,
              "pet_live": {"status": "NOT_VERIFIED"},
              "ci": "NOT_VERIFIED_BY_LOCAL_RECEIPT",
              "scope": "GOVERNANCE_ARCHIVE_AND_AUTHORITY_ONLY", "result": "PASS"}
    require((pet_root is None) == (pet_head is None), "both PET arguments required")
    if pet_root is not None:
        pt = tree(pet_root, pet_head)
        origin = git(pet_root, "config", "--get", "remote.origin.url").decode().strip()
        require(origin.removesuffix(".git") in (
            "https://github.com/" + PET, "git@github.com:" + PET,
            "ssh://git@github.com/" + PET), "PET checkout identity mismatch")
        require(tree(pet_root, pp["commit"]) == pp["tree"], "PET historical pin tree mismatch")
        git(pet_root, "merge-base", "--is-ancestor", pp["commit"], pet_head)
        if frozen_pet is not None:
            require(pet_head == frozen_pet["commit"] and pt == frozen_pet["tree"],
                    "frozen PET checkpoint changed; reconcile before resume")
        result["pet_live"] = {"status": "EXPLICIT_CHECKOUT_ONLY",
                              "head": pet_head, "tree": pt,
                              "historical_pin_ancestor": True,
                              "remote_ref_and_ci": "EXTERNAL_VERIFICATION_REQUIRED"}
    if startup:
        entry = active_entry(git(root, "cat-file", "blob", bindings[R2]))
        result = {"schema": "STONEAGE-R3-STARTUP-V1", "verification": result,
                  "work_gate": work_gate(entry, work_scope), "entry": entry}
    raw = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    require(len(raw) + 1 <= 3000 and len(raw.encode("utf-8")) + 1 <= 4096, "receipt too large")
    return raw


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", default=".")
    p.add_argument("--head", required=True)
    p.add_argument("--pet-root")
    p.add_argument("--pet-head")
    p.add_argument("--startup", action="store_true", help="include the exact bounded R2 entry")
    p.add_argument("--work-scope", choices=("governance", "restoration"))
    a = p.parse_args()
    try:
        print(receipt(a.root, a.head, a.pet_root, a.pet_head, startup=a.startup,
                      work_scope=a.work_scope))
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        p.exit(1, "RECOVERY_UNVERIFIED " + type(exc).__name__ + ": " + str(exc) + "\n")
