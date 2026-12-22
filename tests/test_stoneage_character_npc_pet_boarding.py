import unittest
from dataclasses import replace
from tools.stoneage_character_npc_pet_boarding import (
    BoardingPolicy,CONFIG_LITERAL,DESCENDANT,FIELD,fee,deposit_quote,deposit,retrieval_quote,retrieve,
)
from tools.stoneage_singleplayer_domain import (
    PetActor,PetSlot,EnemyVariantId,PetTemplateId,PetSkill,MapPosition,PlayerState,PersistentPlayerState,
)
from tools.stoneage_singleplayer_persistence import encode_persistent_state,decode_persistent_state
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState

def fixture(gold=1000):
    p=PetActor(PetSlot(0),EnemyVariantId(4),PetTemplateId(9),None,
        dict(graphic_id=20,max_skill_slots=3,hp=10,level=10,exp=7,family_guardian=False),
        (PetSkill(1,dict(name="fixture",cost=15)),))
    s=LocalRuntimeSessionState("fixture","recovered25",1,MapPosition(1000,1,1),
        PersistentPlayerState(character=PlayerState(dict(gold=gold,level=10,battle_mode=0,ride_pet_slot=-1)),
                              pets={p.slot:p},default_pet_slot=p.slot),frozenset({"existing"}))
    row=dict(role="PetShop",petshop_config=dict(pool_flag=True,pool_cost_literal=200),
             pet_boarding_sources={4:(9,20,3)})
    return s,row

class BoardingTests(unittest.TestCase):
    def test_explicit_fee_and_capacity_alternatives(self):
        _,r=fixture()
        self.assertEqual(fee(r["petshop_config"],10,BoardingPolicy(CONFIG_LITERAL,10)),200)
        self.assertEqual(fee(r["petshop_config"],10,BoardingPolicy(DESCENDANT,15)),90)
        with self.assertRaises(ValueError):BoardingPolicy("guess",10)
        with self.assertRaises(ValueError):BoardingPolicy(DESCENDANT,5)

    def test_roundtrip_under_both_policies(self):
        for policy,charge in ((BoardingPolicy(CONFIG_LITERAL,10),200),(BoardingPolicy(DESCENDANT,15),90)):
            s,r=fixture();p=s.player_state.pets[PetSlot(0)]
            self.assertEqual(deposit_quote(s,r,0,policy=policy),("available",charge))
            self.assertIs(deposit(s,r,0,policy=policy,confirmed=False,expected_fee=charge)[0],s)
            self.assertIs(deposit(s,r,0,policy=policy,confirmed=True,expected_fee=charge+1)[0],s)
            b,reason=deposit(s,r,0,policy=policy,confirmed=True,expected_fee=charge)
            self.assertEqual(reason,"boarded");self.assertFalse(b.player_state.pets)
            self.assertIsNone(b.player_state.default_pet_slot)
            self.assertEqual(b.player_state.character.fields["gold"],1000-charge)
            self.assertTrue(s.player_state.pets)
            b=replace(b,player_state=decode_persistent_state(encode_persistent_state(b.player_state)))
            self.assertEqual(retrieval_quote(b,r,0,policy=policy),("available",0))
            self.assertIs(retrieve(b,r,0,policy=policy,confirmed=False,expected_slot=0)[0],b)
            self.assertIs(retrieve(b,r,0,policy=policy,confirmed=True,expected_slot=1)[0],b)
            c,reason=retrieve(b,r,0,policy=policy,confirmed=True,expected_slot=0)
            self.assertEqual(reason,"retrieved");self.assertEqual(c.player_state.pets[PetSlot(0)],p)
            self.assertEqual(c.player_state.character.fields["gold"],1000-charge)
            self.assertNotIn(FIELD,c.player_state.character.fields)
            self.assertEqual(c.player_position,s.player_position);self.assertEqual(c.world_flags,s.world_flags)
            self.assertEqual(retrieval_quote(c,r,0,policy=policy)[0],"no_boarded_pet")

    def test_denials(self):
        policy=BoardingPolicy(CONFIG_LITERAL,10)
        s,r=fixture(gold=199)
        self.assertEqual(deposit_quote(s,r,0,policy=policy),("not_enough_gold",200))
        s,r=fixture();p=s.player_state.pets[PetSlot(0)]
        for fields in (dict(ride_pet_slot=0),dict(battle_mode=1),dict(ride_pet_slot=None)):
            held=replace(s,player_state=replace(s.player_state,character=PlayerState({**s.player_state.character.fields,**fields})))
            self.assertNotEqual(deposit_quote(held,r,0,policy=policy)[0],"available")
        bad=replace(s,player_state=replace(s.player_state,pets={p.slot:replace(p,state={**p.state,"family_guardian":True})}))
        self.assertEqual(deposit_quote(bad,r,0,policy=policy)[0],"protected_pet")
        self.assertEqual(deposit_quote(s,dict(r,petshop_config=dict(pool_flag=False)),0,policy=policy)[0],"unqualified")
        b,_=deposit(s,r,0,policy=policy,confirmed=True,expected_fee=200)
        self.assertEqual(retrieval_quote(b,r,0,policy=BoardingPolicy(DESCENDANT,10))[0],"unknown_state")
        full=replace(b,player_state=replace(b.player_state,pets={PetSlot(i):replace(p,slot=PetSlot(i)) for i in range(5)}))
        self.assertEqual(retrieval_quote(full,r,0,policy=policy)[0],"carried_full")
        data=b.player_state.character.fields[FIELD]
        pooled=replace(s,player_state=replace(s.player_state,character=PlayerState({**s.player_state.character.fields,
            FIELD:{**data,"pets":data["pets"]*10}})))
        self.assertEqual(deposit_quote(pooled,r,0,policy=policy)[0],"pool_full")
        corrupt=replace(b,player_state=replace(b.player_state,character=PlayerState({**b.player_state.character.fields,
            FIELD:{**data,"pets":["invalid JSON"]}})))
        self.assertEqual(retrieval_quote(corrupt,r,0,policy=policy)[0],"unknown_state")

if __name__=="__main__":unittest.main()
