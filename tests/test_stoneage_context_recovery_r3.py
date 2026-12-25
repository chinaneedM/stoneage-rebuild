"""Synthetic negative and positive controls; no commercial assets or network."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "recovery", Path(__file__).resolve().parents[1] / "tools/stoneage_context_recovery_r3.py")
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
                                   stderr=subprocess.PIPE).decode().strip()


def write(root, name, content):
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def commit(root):
    git(root, "add", ".")
    git(root, "commit", "-m", "fixture")
    return git(root, "rev-parse", "HEAD")


class Recovery(unittest.TestCase):
    def test_exact_entry_boundaries(self):
        policy = "专项 暂缓 PET NPC 精确 历史 回退\r\n" + r.ENTRY_END + "\r\n"
        self.assertEqual(r.active_entry((policy + "历史档案" * 30000).encode()), policy)
        for text in (policy + policy, policy.replace("暂缓", ""), policy.replace("NPC", ""),
                     policy.replace(r.ENTRY_END, "正文内 " + r.ENTRY_END),
                     "𠮷" * 1025 + policy, policy.replace(r.ENTRY_END, "")):
            with self.assertRaises(ValueError):
                r.active_entry(text.encode())
        with self.assertRaises(UnicodeDecodeError):
            r.active_entry(b"\xff")

    def test_work_mode_fail_closed(self):
        self.assertEqual(r.work_gate(r.MODE_LINE, "governance")["mode"], "GOVERNANCE_ONLY")
        for bad in ("", r.MODE_LINE + "\n" + r.MODE_LINE,
                    r.MODE_LINE.replace("GOVERNANCE_ONLY", "UNKNOWN"),
                    r.MODE_LINE + "\n" + r.RESUME_LINE,
                    r.RESUME_LINE + "\n" + r.RESUME_LINE,
                    "not standalone " + r.MODE_LINE,
                    r.MODE_LINE + "\n" + r.MODE_PREFIX + " OTHER -->"):
            with self.assertRaisesRegex(ValueError, "work mode"):
                r.work_gate(bad)
        with self.assertRaisesRegex(ValueError, "restoration paused"):
            r.work_gate(r.MODE_LINE, "restoration")
        with self.assertRaisesRegex(ValueError, "unknown"):
            r.work_gate(r.MODE_LINE, "unspecified")

    def test_owner_resume_scope(self):
        for scope in ("governance", "restoration", None):
            gate = r.work_gate(r.RESUME_LINE, scope)
            self.assertEqual(gate["mode"], "RESTORATION_ALLOWED")
            self.assertTrue(gate["restoration_allowed"])
            self.assertEqual(gate["requested_scope"], scope)
            self.assertFalse(gate["resume_requires_explicit_owner_decision"])
        with self.assertRaisesRegex(ValueError, "unknown"):
            r.work_gate(r.RESUME_LINE, "npc")

    def test_map_transition_preserves_pet_freeze(self):
        lock = {"pet": {"authority_transition": {"state": "ACTIVE", "current_writer": r.PET}},
                "npc_locked": True, "pet_active": False}
        stage = dict(schema="stoneage.module_stage_transition.r1", active_module="MAP_WORLD",
                     active_writer=r.MAIN, npc_locked=True, private_pet_runtime_verified=False,
                     pet_complete=False, pet_checkpoint=dict(repository=r.PET,commit="a"*40,
                     tree="b"*40,status="FROZEN_STAGE_REFERENCE_PRIVATE_ACCEPTANCE_DEFERRED"))
        with self.assertRaises(ValueError):
            r.module_authority(lock)
        lock["active_module_transition"] = stage
        module,writer,checkpoint = r.module_authority(lock)
        self.assertEqual((module,writer,checkpoint["commit"]),("MAP_WORLD",r.MAIN,"a"*40))
        for field, bad in (("active_module","NPC"),("active_writer",r.PET),
                           ("private_pet_runtime_verified",True),("pet_complete",True),("npc_locked",False)):
            with self.assertRaises(ValueError):
                r.module_authority(dict(lock,active_module_transition=dict(stage,**{field:bad})))
        with self.assertRaises(ValueError):
            r.module_authority(dict(lock,pet_active=True))
        review=dict(schema="stoneage.module_stage_review.r1",status="PREPARED_NOT_ACTIVE",
                    current_module="MAP_WORLD",proposed_next="CHARACTER_NPC",
                    proposed_writer=r.MAIN,owner_explicit_next_module_approval_recorded=False,
                    map_complete=False,current_private_windows_joint_verified=False,
                    user_local_latest_launch_verified=False,
                    map_checkpoint=dict(repository=r.MAIN,commit="c"*40,tree="d"*40),
                    pet_checkpoint=dict(repository=r.PET,commit="a"*40,tree="b"*40))
        self.assertEqual(r.module_authority(dict(lock,prepared_next_module_transition=review)),
                         (module,writer,checkpoint))
        for key,bad in (("status","ACTIVE"),("proposed_next","GAMEPLAY_SYSTEM"),
                        ("owner_explicit_next_module_approval_recorded",True),
                        ("map_complete",True),("current_private_windows_joint_verified",True)):
            with self.assertRaises(ValueError):
                r.module_authority(dict(lock,prepared_next_module_transition=dict(review,**{key:bad})))
        with self.assertRaises(ValueError):
            r.module_authority(dict(lock,prepared_next_module_transition=dict(review,
                pet_checkpoint=dict(repository=r.PET,commit="e"*40,tree="b"*40))))

    def test_npc_transition_requires_separate_activation_and_frozen_map(self):
        checkpoint=dict(repository=r.PET,commit="a"*40,tree="b"*40,
                        status="FROZEN_STAGE_REFERENCE_PRIVATE_ACCEPTANCE_DEFERRED")
        map_pin=dict(repository=r.MAIN,commit="c"*40,tree="d"*40,
                     status="STAGE_REFERENCE_CANDIDATE_NOT_FINAL_ACCEPTANCE")
        prepared=dict(schema="stoneage.module_stage_review.r1",status="PREPARED_NOT_ACTIVE",
                      current_module="MAP_WORLD",proposed_next="CHARACTER_NPC",
                      proposed_writer=r.MAIN,owner_explicit_next_module_approval_recorded=False,
                      map_complete=False,current_private_windows_joint_verified=False,
                      user_local_latest_launch_verified=False,map_checkpoint=map_pin,
                      pet_checkpoint=checkpoint)
        stage=dict(schema="stoneage.module_stage_transition.r1",active_module="CHARACTER_NPC",
                   active_writer=r.MAIN,npc_locked=False,private_pet_runtime_verified=False,
                   pet_complete=False,pet_checkpoint=checkpoint,
                   map_checkpoint=dict(map_pin,status="FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE"),
                   owner_authorization_kind="CONTEXTUAL_CONTINUE_AFTER_STAGE_PROPOSAL",
                   owner_authorization="contextual approval",prepared_review_commit="e"*40,
                   prepared_review_tree="f"*40,map_complete=False,
                   current_private_windows_joint_verified=False,user_local_latest_launch_verified=False)
        lock=dict(pet={"authority_transition":{"state":"ACTIVE","current_writer":r.PET}},
                  npc_locked=False,pet_active=False,active_module_transition=stage,
                  prepared_next_module_transition=prepared)
        self.assertEqual(r.module_authority(lock),("CHARACTER_NPC",r.MAIN,r.pin(checkpoint,r.PET)))
        for field,bad in (("active_module","QUEST_STORY"),("npc_locked",True),
                          ("map_complete",True),("current_private_windows_joint_verified",True),
                          ("owner_authorization_kind",""),("prepared_review_commit","short")):
            with self.subTest(field=field),self.assertRaises(ValueError):
                r.module_authority(dict(lock,active_module_transition=dict(stage,**{field:bad})))
        with self.assertRaises(ValueError):
            r.module_authority(dict(lock,prepared_next_module_transition=None))
        with self.assertRaises(ValueError):
            r.module_authority(dict(lock,active_module_transition=dict(stage,map_checkpoint=dict(
                stage["map_checkpoint"],commit="0"*40))))
        with self.assertRaises(ValueError):
            r.module_authority(dict(lock,npc_locked=True))

    def test_item_transition_preserves_all_three_stage_checkpoints(self):
        from copy import deepcopy
        root = Path(__file__).resolve().parents[1]
        lock = json.loads((root / r.LOCK).read_text(encoding="utf-8"))
        lock.pop("quest_story_activation",None)
        lock.pop("npc_stage_freeze",None)
        lock["active_module_transition"]=lock["prior_item_module_transition_20261215"]
        lock["npc_locked"]=True
        stage = lock["active_module_transition"]
        self.assertEqual(r.module_authority(lock),
                         ("ITEM_EQUIPMENT_SHOP", r.MAIN, r.pin(stage["pet_checkpoint"], r.PET)))
        for key, value in (("npc_complete", True), ("pet_complete", True),
                           ("map_complete", True), ("npc_locked", False),
                           ("current_private_windows_joint_verified", True),
                           ("user_local_latest_launch_verified", True),
                           ("owner_authorization_kind", ""), ("prepared_review_commit", "short")):
            bad = deepcopy(lock)
            bad["active_module_transition"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                r.module_authority(bad)
        for key, value in (("prior_actual_npc_stage_verified", False),
                           ("status", "ACTIVE"), ("proposed_next", "QUEST_STORY"),
                           ("npc_complete", True), ("owner_explicit_next_module_approval_recorded", True)):
            bad = deepcopy(lock)
            bad["prepared_item_stage_transition"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                r.module_authority(bad)
        for key in ("npc_checkpoint", "map_checkpoint", "pet_checkpoint"):
            bad = deepcopy(lock)
            bad["prepared_item_stage_transition"][key]["commit"] = "0" * 40
            with self.subTest(key=key), self.assertRaises(ValueError):
                r.module_authority(bad)
        bad = deepcopy(lock)
        del bad["prepared_item_stage_transition"]
        with self.assertRaises(ValueError):
            r.module_authority(bad)

    def test_map_expansion_reactivation_requires_owner_and_retains_checkpoints(self):
        from copy import deepcopy
        root=Path(__file__).resolve().parents[1]
        lock=json.loads((root/r.LOCK).read_text(encoding="utf-8"))
        lock.pop("quest_story_activation",None)
        lock.pop("npc_stage_freeze",None)
        lock["active_module_transition"]=lock["prior_map_world_expansion_transition_20261217"]
        lock["npc_locked"]=True
        stage=lock["active_module_transition"]
        self.assertEqual(r.module_authority(lock),("MAP_WORLD",r.MAIN,r.pin(stage["pet_checkpoint"],r.PET)))
        for key,value in (("owner_authorization_kind",""),("quest_locked",False),
                          ("item_complete",True),("map_complete",True),
                          ("npc_complete",True),("current_private_windows_joint_verified",True),
                          ("map_expansion",False),("prepared_review_commit","0"*40)):
            bad=deepcopy(lock)
            bad["active_module_transition"][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                r.module_authority(bad)
        bad=deepcopy(lock)
        del bad["prior_item_module_transition_20261215"]
        with self.assertRaises(ValueError):
            r.module_authority(bad)

    def test_full_npc_reactivation_preserves_map_scope_and_quest_lock(self):
        from copy import deepcopy
        root=Path(__file__).resolve().parents[1]
        lock=json.loads((root/r.LOCK).read_text(encoding="utf-8"))
        lock.pop("quest_story_activation",None)
        lock.pop("npc_stage_freeze",None);lock["npc_locked"]=False
        stage=lock["active_module_transition"]
        self.assertEqual(r.module_authority(lock),("CHARACTER_NPC",r.MAIN,r.pin(stage["pet_checkpoint"],r.PET)))
        for field,bad in (("quest_locked",False),("quest_requires_npc_acceptance",False),
                          ("full_1067_joint_private_acceptance",False),("source_qualified_maps",1068),
                          ("actual_all_map_walkability_verified",True),("map_complete",True),
                          ("npc_complete",True),("item_complete",True),("held_map_147_default_selected",True),
                          ("current_private_windows_joint_verified",True),("user_local_latest_launch_verified",True),
                          ("prepared_review_commit","0"*40),("map_resource_receipt","wrong.json")):
            mutated=deepcopy(lock);mutated["active_module_transition"][field]=bad
            with self.subTest(field=field),self.assertRaises(ValueError):r.module_authority(mutated)
        for key in ("map_checkpoint","npc_checkpoint","item_checkpoint","pet_checkpoint"):
            mutated=deepcopy(lock);mutated["active_module_transition"][key]["commit"]="0"*40
            with self.subTest(key=key),self.assertRaises(ValueError):r.module_authority(mutated)
        mutated=deepcopy(lock);del mutated["prior_map_world_expansion_transition_20261217"]
        with self.assertRaises(ValueError):r.module_authority(mutated)

    def test_npc_freeze_hold_rejects_content_activation(self):
        from copy import deepcopy
        root=Path(__file__).resolve().parents[1]
        lock=json.loads((root/r.LOCK).read_text(encoding="utf-8"))
        lock.pop("quest_story_activation",None)
        stage=lock["active_module_transition"]
        self.assertEqual(stage["active_module"],"CHARACTER_NPC")
        lock["npc_locked"]=True
        lock["npc_stage_freeze"]=dict(schema="stoneage.npc_stage_freeze_hold.r1",
            status="FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE",active_module="NPC_STAGE_FROZEN",active_writer=r.MAIN,
            owner_authorization_kind="EXPLICIT_OWNER_FREEZE_WITHOUT_QUEST_ACTIVATION",owner_authorization="fixture",
            next_module="QUEST_STORY",npc_locked=True,quest_locked=True,allow_content_writes=False,npc_complete=False,
            actual_user_pc_verified=False,actual_full_map_scene_verified=False,
            receipt_path="research/recovered/STONEAGE-CHARACTER-NPC-STAGE-FREEZE-RECEIPT-20261225.json",receipt_blob="a"*40,
            npc_checkpoint=dict(repository=r.MAIN,commit="b"*40,tree="c"*40,status="FROZEN_STAGE_REFERENCE_PENDING_FINAL_ACCEPTANCE"))
        self.assertEqual(r.module_authority(lock),("NPC_STAGE_FROZEN",r.MAIN,r.pin(stage["pet_checkpoint"],r.PET)))
        for key,bad in (("quest_locked",False),("allow_content_writes",True),("npc_complete",True),("actual_user_pc_verified",True),
                        ("active_module","QUEST_STORY"),("receipt_blob","short"),("owner_authorization","")):
            mutated=deepcopy(lock);mutated["npc_stage_freeze"][key]=bad
            with self.subTest(key=key),self.assertRaises(ValueError):r.module_authority(mutated)
        mutated=deepcopy(lock);mutated["npc_locked"]=False
        with self.assertRaises(ValueError):r.module_authority(mutated)

    def test_quest_activation_retains_npc_freeze_and_negative_gates(self):
        from copy import deepcopy
        root=Path(__file__).resolve().parents[1]
        lock=json.loads((root/r.LOCK).read_text(encoding="utf-8"))
        quest=lock["quest_story_activation"]
        self.assertEqual(r.module_authority(lock)[:2],("QUEST_STORY",r.MAIN))
        for key,bad in (("owner_authorization_kind",""),("owner_authorization",""),("quest_locked",True),("npc_locked",False),("combat_locked",False),("npc_complete",True),("quest_complete",True),("actual_user_pc_verified",True),("npc_freeze_receipt_blob","0"*40)):
            mutated=deepcopy(lock);mutated["quest_story_activation"][key]=bad
            with self.subTest(key=key),self.assertRaises(ValueError):r.module_authority(mutated)
        mutated=deepcopy(lock);del mutated["npc_stage_freeze"]
        with self.assertRaises(ValueError):r.module_authority(mutated)
        del lock["quest_story_activation"]
        self.assertEqual(r.module_authority(lock)[:2],("NPC_STAGE_FROZEN",r.MAIN))

    def test_distinct_pet_pin_and_live_commit(self):
        with tempfile.TemporaryDirectory() as d:
            main, pet = Path(d) / "main", Path(d) / "module"
            for path in (main, pet):
                path.mkdir()
                git(path, "init", "-q")
                git(path, "config", "user.name", "Test")
                git(path, "config", "user.email", "test@example.invalid")
            write(pet, "item", "old\n")
            old = commit(pet)
            old_tree = git(pet, "rev-parse", old + "^{tree}")
            write(pet, "item", "current\n")
            current = commit(pet)
            git(pet, "remote", "add", "origin", "https://github.com/" + r.PET + ".git")
            write(main, r.ARCHIVE, "archive\n")
            write(main, r.R1, "immutable\n")
            write(main, r.R2, "专项 暂缓 PET NPC 精确 历史 回退\n" + r.MODE_LINE + "\n" + r.ENTRY_END + "\nold\n")
            archive = git(main, "hash-object", r.ARCHIVE)
            lock = {"schema": "stoneage.repository_dependency_lock.r1",
                    "governance": {"repository": r.MAIN, "current_archive_blob": archive},
                    "pet": {"repository": r.PET, "commit": old, "tree": old_tree,
                            "authority_transition": {"state": "ACTIVE", "current_writer": r.PET}},
                    "assets": {"repository": r.ASSETS, "commit": "3"*40, "tree": "4"*40},
                    "pet_active": True, "npc_locked": True}
            write(main, r.LOCK, json.dumps(lock))
            h = commit(main)
            with patch.object(r, "ARCHIVE_BLOB", archive), patch.object(r, "ARCHIVE_SIZE", 8):
                # A changed worktree must not change the receipt for a committed tree.
                write(main, r.R2, "uncommitted\n")
                result = json.loads(r.receipt(main, h, pet, current, startup=True))
                self.assertNotIn("old", result["entry"])
                self.assertFalse(result["work_gate"]["restoration_allowed"])
                self.assertEqual(json.loads(r.receipt(main, h, pet, current, startup=True,
                    work_scope="governance"))["work_gate"]["requested_scope"], "governance")
                with self.assertRaisesRegex(ValueError, "restoration paused"):
                    r.receipt(main, h, pet, current, startup=True, work_scope="restoration")
                with self.assertRaisesRegex(ValueError, "requires startup"):
                    r.receipt(main, h, work_scope="governance")
                verified = result["verification"]
                self.assertEqual(verified, json.loads(r.receipt(main, h, pet, current)))
                self.assertEqual(verified["pet_historical_pin"]["commit"], old)
                self.assertEqual(verified["pet_live"]["head"], current)
                self.assertEqual(verified["pet_live"]["remote_ref_and_ci"], "EXTERNAL_VERIFICATION_REQUIRED")
                git(pet, "remote", "set-url", "origin", "https://github.com/" + r.ASSETS)
                with self.assertRaisesRegex(ValueError, "identity mismatch"):
                    r.receipt(main, h, pet, current, startup=True)

    def test_controls(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            git(root, "init", "-q")
            git(root, "config", "user.name", "Test")
            git(root, "config", "user.email", "test@example.invalid")
            write(root, r.ARCHIVE, "archive\n")
            write(root, r.R1, "r1\n")
            write(root, r.R2, "r2\n")
            archive = git(root, "hash-object", r.ARCHIVE)
            lock = {"schema": "stoneage.repository_dependency_lock.r1",
                    "governance": {"repository": r.MAIN, "current_archive_blob": archive},
                    "pet": {"repository": r.PET, "commit": "1"*40, "tree": "2"*40,
                            "authority_transition": {"state": "ACTIVE", "current_writer": r.PET}},
                    "assets": {"repository": r.ASSETS, "commit": "3"*40, "tree": "4"*40},
                    "pet_active": True, "npc_locked": True}
            write(root, r.LOCK, json.dumps(lock))
            h = commit(root)
            with patch.object(r, "ARCHIVE_BLOB", archive), patch.object(r, "ARCHIVE_SIZE", 8):
                receipt = json.loads(r.receipt(root, h))
                self.assertEqual(receipt["archive_identity"], "PASS")
                self.assertEqual(receipt["pet_live"]["status"], "NOT_VERIFIED")
                self.assertEqual(receipt["ci"], "NOT_VERIFIED_BY_LOCAL_RECEIPT")
                with self.assertRaises(ValueError):
                    r.receipt(root, "HEAD")
                with self.assertRaises(ValueError):
                    r.receipt(root, h, pet_root=root)
                lock["npc_locked"] = False
                write(root, r.LOCK, json.dumps(lock))
                h2 = commit(root)
                with self.assertRaisesRegex(ValueError, "module gate"):
                    r.receipt(root, h2)
                lock["npc_locked"] = True
                write(root, r.LOCK, json.dumps(lock))
                write(root, r.ARCHIVE, "changed\n")
                h3 = commit(root)
                with self.assertRaisesRegex(ValueError, "archive mismatch"):
                    r.receipt(root, h3)


if __name__ == "__main__":
    unittest.main()
