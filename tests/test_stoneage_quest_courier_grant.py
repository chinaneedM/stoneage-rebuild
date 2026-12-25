import unittest
from dataclasses import replace
from types import SimpleNamespace
from tools.stoneage_quest_courier_grant import source_contract,quote,receive,IDS
from tools.stoneage_singleplayer_domain import MapPosition,PlayerState,PersistentPlayerState,InventorySlot,InventoryItem,ItemTemplateId
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState,encode_local_runtime_session,decode_local_runtime_session

class CourierGrant(unittest.TestCase):
    def test_source_and_all_four_grants(self):
        rows,held=source_contract();self.assertEqual(len(held),4)
        self.assertEqual({v["item"] for v in rows.values()},IDS)
        pack=SimpleNamespace(quest_runtime_enabled=True,source_present=lambda k:True,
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
