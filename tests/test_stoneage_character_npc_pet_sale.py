import unittest
from dataclasses import replace
from tools.stoneage_character_npc_pet_sale import price,source_config,PINS,quote,sell
from tools.stoneage_singleplayer_domain import PetActor,PetSlot,EnemyVariantId,PetTemplateId,MapPosition,PlayerState,PersistentPlayerState
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState

def fixture():
    pet=PetActor(PetSlot(0),EnemyVariantId(4),PetTemplateId(9),None,
        dict(graphic_id=20,max_skill_slots=3,hp=10,level=10,capture_level=5,
             fixed_loyalty=60,family_guardian=False,transmigrations=0),())
    session=LocalRuntimeSessionState("fixture","recovered25",1,MapPosition(1000,1,1),
        PersistentPlayerState(character=PlayerState(dict(gold=100,transmigrations=0,
            fixed_charm=40,battle_mode=0,ride_pet_slot=-1)),pets={pet.slot:pet},default_pet_slot=pet.slot))
    row=dict(role="PetShop",petshop_config=dict(normal_rate_milli=600),
             pet_sale_sources={4:(9,20,3,1)})
    return session,row

class PetSaleTests(unittest.TestCase):
    def test_price(self):
        self.assertEqual(price(10,5,1,600,40,60),1275)
        self.assertEqual(price(1,1,0,1000,0,0),1)
        self.assertIsNone(price(10,None,1,600,40,60))
    def test_source(self):
        self.assertEqual(len(PINS),16)
        for a,b,f,g,rate,pool,fee in PINS:
            self.assertEqual(source_config(a,b,f,g)["normal_rate_milli"],rate)
            self.assertIsNone(source_config(a,b,f,g+1))
    def test_sale(self):
        s,row=fixture()
        self.assertEqual(quote(s,row,0),("available",1275))
        self.assertIs(sell(s,row,0,confirmed=False,expected_price=1275)[0],s)
        self.assertIs(sell(s,row,0,confirmed=True,expected_price=1274)[0],s)
        t,why=sell(s,row,0,confirmed=True,expected_price=1275)
        self.assertEqual(why,"sold")
        self.assertEqual(t.player_state.character.fields["gold"],1375)
        self.assertFalse(t.player_state.pets);self.assertIsNone(t.player_state.default_pet_slot)
        self.assertTrue(s.player_state.pets);self.assertEqual(t.player_position,s.player_position)
        p=s.player_state.pets[PetSlot(0)]
        for fields,reason in (({"family_guardian":True},"protected_pet"),({"capture_level":None},"unknown_price_inputs")):
            held=replace(s,player_state=replace(s.player_state,pets={p.slot:replace(p,state={**p.state,**fields})}))
            self.assertEqual(quote(held,row,0)[0],reason)
if __name__=="__main__":unittest.main()
