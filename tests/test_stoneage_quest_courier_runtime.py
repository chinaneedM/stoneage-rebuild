import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from tools.stoneage_quest_courier_reference import contract,INDEX
from tools.stoneage_quest_courier_runtime import bind_runtime,quote,accept,submit
from tools.stoneage_singleplayer_domain import MapPosition,PlayerState,PersistentPlayerState,InventoryItem,InventorySlot,ItemTemplateId,PetSlot,PetActor,PetTemplateId,EnemyVariantId
from tools.stoneage_singleplayer_domain import RuntimeObjectId
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState,encode_local_runtime_session,decode_local_runtime_session
ROOT=Path(__file__).resolve().parents[1]/"research/recovered"

def fixture(row,stage):
    level=stage["source_level_literal_range"][0]
    state=PersistentPlayerState(character=PlayerState({"level":level,"transmigrations":0,"gold":100,"exp":0}))
    if "source_required_ITEM" in stage:
        slot=InventorySlot(2);state.inventory[slot]=InventoryItem(slot,ItemTemplateId(stage["source_required_ITEM"]),{"name":"fixture"})
        other=InventorySlot(3);state.inventory[other]=InventoryItem(other,ItemTemplateId(stage["source_required_ITEM"]),{"name":"fixture 2"})
    else:
        slot=PetSlot(4);pid=int(stage["source_required_PET_literal"].split("-")[1])
        state.pets[slot]=PetActor(slot,EnemyVariantId(999),PetTemplateId(pid),None,{"level":1},())
        state.default_pet_slot=slot
    return LocalRuntimeSessionState("fixture","recovered25",1,MapPosition(row["floor"],row["x"]+1,row["y"]),state)

class CourierRuntime(unittest.TestCase):
    def test_submit_checks_live_pet_binding_but_does_not_persist_it(self):
        ready,_=contract(ROOT/INDEX)
        key,row=next(iter(ready.items()))
        pack=SimpleNamespace(quest_references=ready,source_present=lambda k:True,live_gate=object())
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
        pack=SimpleNamespace(quest_references=ready,source_present=lambda k:True,live_gate=object())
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
                    restored=decode_local_runtime_session(encode_local_runtime_session(done),expected_contract_id="fixture",expected_world_profile="recovered25")
                    q3=quote(pack,key,restored,v);self.assertEqual(q3.status,"completed")
                    self.assertIs(submit(pack,key,restored,v,confirmed=True,expected=q3)[0],restored)
                    self.assertEqual(encode_local_runtime_session(s),before)
    def test_negative_conditions(self):
        ready,_=contract(ROOT/INDEX);key,row=next(iter(ready.items()));pack=SimpleNamespace(quest_references=ready,source_present=lambda k:True,live_gate=object())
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

if __name__=="__main__":unittest.main()
