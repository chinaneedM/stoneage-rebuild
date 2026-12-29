import json
import unittest
from dataclasses import replace
from hashlib import sha1
from pathlib import Path
from unittest.mock import patch
from tools.stoneage_quest_courier_reference import contract,INDEX
from tools.stoneage_quest_courier_runtime import bind_runtime,quote,accept,submit,describe,PARCEL_ROWS,LATER_ITEM_ROWS
from tools.stoneage_quest_request_courier_roundtrip import bind_fixture,parcel_fixture
from tools.stoneage_singleplayer_domain import MapPosition,PlayerState,PersistentPlayerState,InventoryItem,InventorySlot,ItemTemplateId,PetSlot,PetActor,PetTemplateId,EnemyVariantId
from tools.stoneage_singleplayer_domain import RuntimeObjectId
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState,encode_local_runtime_session,decode_local_runtime_session
ROOT=Path(__file__).resolve().parents[1]/"research/recovered"

def fixture(row,stage):
    level=stage["source_level_literal_range"][0]
    state=PersistentPlayerState(character=PlayerState({"level":level,"transmigrations":0,"gold":100,"exp":0}))
    if "source_required_ITEM" in stage:
        item=stage["source_required_ITEM"]
        view=parcel_fixture(item) if stage["talkevent"]==4 else dict(source_row_sha256=LATER_ITEM_ROWS[item])
        for i in (2,3):
            slot=InventorySlot(i)
            state.inventory[slot]=InventoryItem(slot,ItemTemplateId(item),dict(view))
    else:
        slot=PetSlot(4);pid=int(stage["source_required_PET_literal"].split("-")[1])
        state.pets[slot]=PetActor(slot,EnemyVariantId(999),PetTemplateId(pid),None,{"level":1},())
        state.default_pet_slot=slot
    return LocalRuntimeSessionState("fixture","recovered25",1,MapPosition(row["floor"],row["x"]+1,row["y"]),state)

class CourierRuntime(unittest.TestCase):
    def test_submit_checks_live_pet_binding_but_does_not_persist_it(self):
        ready,_=contract(ROOT/INDEX)
        key,row=next(iter(ready.items()))
        pack=bind_fixture()
        bind_runtime(pack,ROOT/INDEX)
        s=fixture(row,row["stages"][0])
        slot=PetSlot(3)
        pet=PetActor(slot,EnemyVariantId(99),PetTemplateId(1),RuntimeObjectId(0),{"level":2},())
        s.player_state.pets[slot]=pet
        accepted,status=accept(pack,key,s,{key},confirmed=True,expected=quote(pack,key,s,{key}))
        self.assertEqual(status,"accepted")
        q=quote(pack,key,accepted,{key})
        before=encode_local_runtime_session(accepted)
        accepted.player_state.pets[slot]=replace(pet,runtime_object_id=RuntimeObjectId(8))
        self.assertEqual(encode_local_runtime_session(accepted),before)
        same,status=submit(pack,key,accepted,{key},confirmed=True,expected=q)
        self.assertIs(same,accepted)
        self.assertEqual(status,"stale_or_unavailable")
        accepted.player_state.pets[slot]=pet
        done,status=submit(pack,key,accepted,{key},confirmed=True,expected=q)
        self.assertEqual(status,"completed")
        self.assertEqual(encode_local_runtime_session(accepted),before)
        self.assertEqual(done.player_state.pets[slot],pet)
        self.assertIsNot(done.player_state.pets,accepted.player_state.pets)
        restored=decode_local_runtime_session(encode_local_runtime_session(done))
        self.assertIsNone(restored.player_state.pets[slot].runtime_object_id)
        self.assertEqual(quote(pack,key,restored,{key}).status,"completed")

    def test_all_twelve_atomic_stage_roundtrips(self):
        ready,_=contract(ROOT/INDEX)
        pack=bind_fixture()
        self.assertEqual(bind_runtime(pack,ROOT/INDEX),4)
        for key,row in ready.items():
            for stage in row["stages"]:
                with self.subTest(key=key,stage=stage["talkevent"]):
                    s=fixture(row,stage);v={key};before=encode_local_runtime_session(s)
                    q=quote(pack,key,s,v);self.assertEqual(q.status,"available")
                    self.assertIs(accept(pack,key,s,v,confirmed=False,expected=q)[0],s)
                    accepted,status=accept(pack,key,s,v,confirmed=True,expected=q)
                    self.assertEqual(status,"accepted")
                    self.assertEqual(encode_local_runtime_session(s),before)
                    loaded=decode_local_runtime_session(encode_local_runtime_session(accepted),expected_contract_id="fixture",expected_world_profile="recovered25")
                    q2=quote(pack,key,loaded,v);self.assertEqual(q2.status,"ready")
                    self.assertIs(submit(pack,key,loaded,v,confirmed=False,expected=q2)[0],loaded)
                    self.assertIs(submit(pack,key,loaded,set(),confirmed=True,expected=q2)[0],loaded)
                    changed=replace(loaded,world_flags=loaded.world_flags|{"other"})
                    self.assertIs(submit(pack,key,changed,v,confirmed=True,expected=q2)[0],changed)
                    done,status=submit(pack,key,loaded,v,confirmed=True,expected=q2)
                    self.assertEqual(status,"completed")
                    self.assertEqual(done.player_state.character.fields["gold"],100+stage["AddGold_literal"])
                    self.assertEqual(done.player_state.character.fields["exp"],0)
                    self.assertEqual(done.player_state.pets,loaded.player_state.pets)
                    self.assertEqual(len(done.player_state.inventory),len(loaded.player_state.inventory)-(q2.required_item is not None))
                    if q2.required_item is not None:
                        self.assertEqual(q2.carried_slot,2)
                        self.assertEqual(done.player_state.inventory,{InventorySlot(3):loaded.player_state.inventory[InventorySlot(3)]})
                    restored=decode_local_runtime_session(encode_local_runtime_session(done),expected_contract_id="fixture",expected_world_profile="recovered25")
                    q3=quote(pack,key,restored,v);self.assertEqual(q3.status,"completed")
                    self.assertIs(submit(pack,key,restored,v,confirmed=True,expected=q3)[0],restored)
                    self.assertEqual(encode_local_runtime_session(s),before)
    def test_negative_conditions(self):
        ready,_=contract(ROOT/INDEX);key,row=next(iter(ready.items()));pack=bind_fixture()
        bind_runtime(pack,ROOT/INDEX);s=fixture(row,row["stages"][0]);v={key}
        q=quote(pack,key,s,v);s,_=accept(pack,key,s,v,confirmed=True,expected=q)
        empty=replace(s,player_state=replace(s.player_state,inventory={}))
        self.assertEqual(quote(pack,key,empty,v).status,"missing_requirement")
        over=replace(s,player_state=replace(s.player_state,character=PlayerState({**s.player_state.character.fields,"gold":1000000})))
        self.assertEqual(quote(pack,key,over,v).status,"wallet_cap")
        for f in ({"level":30},{"transmigrations":1}):
            changed=replace(s,player_state=replace(s.player_state,character=PlayerState({**s.player_state.character.fields,**f})))
            self.assertIsNone(quote(pack,key,changed,v))
        pack.source_present=lambda k:False
        self.assertIsNone(quote(pack,key,s,v))

    def test_unit_rows_match_accepted_source_metadata(self):
        def pinned(name,blob):
            raw=(ROOT/name).read_bytes()
            self.assertEqual(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),blob)
            return json.loads(raw)
        source=pinned("item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-02-R1.json",
                      "b91bc8335db508998f4595144ce371979ea8c849")
        self.assertEqual({r[0]:(r[1],r[3]) for r in source["rows"] if r[0] in range(2622,2626)},PARCEL_ROWS)
        for r in source["rows"]:
            if r[0] in PARCEL_ROWS:
                self.assertEqual((r[1],r[3]),(r[2],r[4]))
                self.assertEqual(r[6:8],["16","0"])
        later=pinned("STONEAGE-QUEST-COURIER-LATER-ACQUISITION-CI-20261225.json",
                     "2744edd8b97cec1f6e567f7ee45f12cf3b3ec415")
        self.assertEqual({r["item"]:r["source_row_sha256"] for r in later["result"]["items"]
                          if not r["has_init"]},LATER_ITEM_ROWS)

    def test_bad_first_matching_slot_does_not_skip_debit_or_reward(self):
        pack=bind_fixture()
        for key,row in pack.quest_references.items():
            for stage in row["stages"][:2]:
                initial=fixture(row,stage)
                pending,_=accept(pack,key,initial,{key},confirmed=True,expected=quote(pack,key,initial,{key}))
                original=quote(pack,key,pending,{key})
                self.assertEqual(original.status,"ready")
                slot=InventorySlot(2)
                first=pending.player_state.inventory[slot]
                views=[{},dict(first.view,quantity=5),dict(first.view,unknown=1),
                       dict(first.view,source_row_sha256="0"*64),dict(first.view,fixture=True)]
                if original.stage==4:
                    views.extend([dict(first.view,name="changed"),dict(first.view,courier_reference_only=1),
                                  dict(first.view,raw_level=False),dict(first.view,image_alias=123),
                                  dict(source_row_sha256=first.view["source_row_sha256"])])
                for view in views:
                    with self.subTest(key=key,stage=original.stage,view=view):
                        inventory=dict(pending.player_state.inventory)
                        inventory[slot]=replace(first,view=view)
                        changed=replace(pending,player_state=replace(pending.player_state,inventory=inventory))
                        before=encode_local_runtime_session(changed)
                        restored=decode_local_runtime_session(before)
                        blocked=quote(pack,key,restored,{key})
                        self.assertEqual(blocked.status,"invalid_item")
                        self.assertIsNone(blocked.carried_slot)
                        self.assertIn("暂停交付",describe(blocked))
                        for expected,reason in ((original,"stale_or_unavailable"),(blocked,"invalid_item")):
                            same,result=submit(pack,key,restored,{key},confirmed=True,expected=expected)
                            self.assertIs(same,restored)
                            self.assertEqual(result,reason)
                            self.assertEqual(encode_local_runtime_session(same),before)

    def test_recheck_unique_issuer_and_bound_view_after_confirmation(self):
        pack=bind_fixture()
        for key,row in pack.quest_references.items():
            s=fixture(row,row["stages"][0])
            pending,_=accept(pack,key,s,{key},confirmed=True,expected=quote(pack,key,s,{key}))
            original=quote(pack,key,pending,{key})
            self.assertEqual(original.status,"ready")
            before=encode_local_runtime_session(pending)
            issuer,=[v for v in pack.quest_grants.values() if v["item"]==original.required_item]
            ik=issuer["key"]
            for grants in ({},{ik:issuer,("duplicate",1):issuer},{("wrong-key",1):issuer},
                           {("other",1):dict(issuer,key=("other",1))},
                           {ik:dict(issuer,script_sha256="0"*64)},
                           {ik:dict(issuer,item_view=None)},
                           {ik:dict(issuer,item_view=dict(issuer["item_view"],name="changed"))}):
                with patch.dict(pack.quest_grants,grants,clear=True):
                    self.assertEqual(quote(pack,key,pending,{key}).status,"invalid_item")
                    same,reason=submit(pack,key,pending,{key},confirmed=True,expected=original)
                    self.assertIs(same,pending)
                    self.assertEqual(reason,"stale_or_unavailable")
                    self.assertEqual(encode_local_runtime_session(same),before)
            self.assertEqual(quote(pack,key,pending,{key}),original)

if __name__=="__main__":unittest.main()
