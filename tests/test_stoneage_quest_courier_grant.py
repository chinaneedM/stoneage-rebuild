import unittest
from unittest.mock import patch
from dataclasses import replace
from types import SimpleNamespace
from tools.stoneage_quest_courier_grant import source_contract,quote,receive,describe,IDS,ROOT
from tools.stoneage_quest_courier_reference import contract,INDEX
from tools.stoneage_singleplayer_domain import MapPosition,PlayerState,PersistentPlayerState,InventorySlot,InventoryItem,ItemTemplateId
from tools.stoneage_singleplayer_domain import PetSlot,PetActor,PetTemplateId,EnemyVariantId,RuntimeObjectId
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState,encode_local_runtime_session,decode_local_runtime_session

class CourierGrant(unittest.TestCase):
    def test_view_snapshot_and_live_bindings(self):
        key=("fixture",1)
        view={"name":"shown","source_row_sha256":"a"*64}
        row=dict(floor=100,x=3,y=4,item=min(IDS),item_view=view)
        pack=SimpleNamespace(quest_runtime_enabled=True,source_present=lambda k:True,quest_grants={key:row},
            quest_references=contract(ROOT/INDEX)[0])
        slot=PetSlot(3)
        pet=PetActor(slot,EnemyVariantId(99),PetTemplateId(1),RuntimeObjectId(7),{"level":2},())
        player=PersistentPlayerState(character=PlayerState({"level":1,"transmigrations":0,"gold":100}),
                                     pets={slot:pet},default_pet_slot=slot)
        session=LocalRuntimeSessionState("fixture","recovered25",1,MapPosition(100,2,4),player)
        before=encode_local_runtime_session(session)
        q=quote(pack,key,session,{key})
        for field,value in (("name","swapped"),("source_row_sha256","b"*64),
                            ("nonfinite",float("nan")),("lossy",{7:"bad key"})):
            with self.subTest(field=field),patch.dict(view,{field:value}):
                self.assertIn("shown",describe(pack,q))
                if field in ("nonfinite","lossy"):
                    self.assertIsNone(quote(pack,key,session,{key}))
                same,status=receive(pack,key,session,{key},confirmed=True,expected=q)
                self.assertIs(same,session)
                self.assertEqual(status,"stale_or_unavailable")
        player.pets[slot]=replace(pet,runtime_object_id=None)
        self.assertIs(receive(pack,key,session,{key},confirmed=True,expected=q)[0],session)
        player.pets[slot]=pet
        done,status=receive(pack,key,session,{key},confirmed=True,expected=q)
        self.assertEqual(status,"received")
        self.assertEqual(done.player_state.pets[slot],pet)
        self.assertEqual(encode_local_runtime_session(session),before)
        view["name"]="after"
        self.assertEqual(done.player_state.inventory[InventorySlot(q.slot)].view["name"],"shown")
        restored=decode_local_runtime_session(encode_local_runtime_session(done))
        self.assertIsNone(restored.player_state.pets[slot].runtime_object_id)
        self.assertEqual(restored.player_state.default_pet_slot,slot)

    def test_source_and_all_four_grants(self):
        rows,held=source_contract();self.assertEqual(len(held),4)
        self.assertEqual({v["item"] for v in rows.values()},IDS)
        pack=SimpleNamespace(quest_runtime_enabled=True,source_present=lambda k:True,
            quest_references=contract(ROOT/INDEX)[0],
            quest_grants={k:dict(v,item_view={"name":"fixture"}) for k,v in rows.items()})
        for key,row in rows.items():
            p=MapPosition(row["floor"],row["x"]+1,row["y"])
            s=LocalRuntimeSessionState("fixture","recovered25",1,p,PersistentPlayerState(character=PlayerState({"level":1,"transmigrations":0,"gold":100,"exp":0})))
            q=quote(pack,key,s,{key});self.assertEqual(q.status,"available")
            self.assertIs(receive(pack,key,s,{key},confirmed=False,expected=q)[0],s)
            self.assertIs(receive(pack,key,s,set(),confirmed=True,expected=q)[0],s)
            before=encode_local_runtime_session(s)
            done,why=receive(pack,key,s,{key},confirmed=True,expected=q)
            self.assertEqual(why,"received");self.assertEqual(done.player_state.inventory[InventorySlot(0)].template_id.value,row["item"])
            self.assertEqual(encode_local_runtime_session(s),before)
            self.assertEqual(done.player_state.character,s.player_state.character)
            restored=decode_local_runtime_session(encode_local_runtime_session(done))
            self.assertEqual(quote(pack,key,restored,{key}).status,"already_holds_item")
            self.assertIs(receive(pack,key,restored,{key},confirmed=True,expected=q)[0],restored)
            for i in IDS:
                inv={InventorySlot(0):InventoryItem(InventorySlot(0),ItemTemplateId(i),{})}
                t=replace(s,player_state=replace(s.player_state,inventory=inv))
                self.assertEqual(quote(pack,key,t,{key}).status,"already_holds_item")
            full={InventorySlot(i):InventoryItem(InventorySlot(i),ItemTemplateId(1),{}) for i in range(15)}
            t=replace(s,player_state=replace(s.player_state,inventory=full))
            self.assertEqual(quote(pack,key,t,{key}).status,"full")
            for f in ({"level":10},{"transmigrations":1}):
                t=replace(s,player_state=replace(s.player_state,character=PlayerState({**s.player_state.character.fields,**f})))
                self.assertEqual(quote(pack,key,t,{key}).status,"level_or_trans")
if __name__=="__main__":unittest.main()
