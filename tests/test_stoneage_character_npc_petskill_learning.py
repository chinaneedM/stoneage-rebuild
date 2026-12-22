import unittest
from tools.stoneage_character_npc_petskill_learning import parse_skillshop,quote,learn,learning_table
from tools.stoneage_recovered25_petskill_runtime import Recovered25PetSkillRuntime,Recovered25PetSkillEntry
from tools.stoneage_singleplayer_domain import MapPosition,PlayerState,PersistentPlayerState,PetActor,PetSlot,EnemyVariantId,PetTemplateId
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState

class SkillLearningTests(unittest.TestCase):
    def test_original_list(self):
        self.assertEqual(parse_skillshop(b"skill_rate:1.2\npet_skill:0,1,3,"),(1.2,(0,1,3)))
        self.assertIsNone(parse_skillshop(b"skill_rate:1.0\npet_skill:1,1"))
        self.assertIsNone(parse_skillshop(b"skill_rate:1.0\npet_skill:1-x"))
    def test_extended_skill_columns(self):
        raw=(b"name,comment,PETSKILL_NormalAttack,,,,1,1,6,2,1000,PETSKILL_NORMALATTACK\n"
             b"name,comment,PETSKILL_NormalGuard,,,,2,1,5,2,2000,1\n"
             b"name,comment,PETSKILL_GuardBreak,,,,3,1,6,2,1500,unknown")
        rt,counts=learning_table(raw)
        self.assertEqual((rt.skills[1].cost,rt.skills[1].illegal),(1000,0))
        self.assertEqual((rt.skills[2].cost,rt.skills[2].illegal),(2000,1))
        self.assertEqual((rt.skills[3].cost,rt.skills[3].illegal),(1500,-1))
        self.assertEqual(counts,dict(identifier_atoi_zero=1,numeric_tail=1,unresolved_tail_held=1))
    def test_learn(self):
        rt=Recovered25PetSkillRuntime({1:Recovered25PetSkillEntry(1,0,0,50,0,"PETSKILL_NormalAttack",b"")},"fixture")
        pet=PetActor(PetSlot(0),EnemyVariantId(4),PetTemplateId(9),None,dict(graphic_id=20,max_skill_slots=1,hp=10),())
        s=LocalRuntimeSessionState("fixture","recovered25",1,MapPosition(1000,1,1),
          PersistentPlayerState(character=PlayerState(dict(gold=100)),pets={pet.slot:pet}))
        row=dict(role="PetSkillShop",skillshop_offers={1:(60,rt.capture_skill_views((1,))[0])},
                 skillshop_pet_sources={4:(9,20,1)},skillshop_existing_views=rt)
        self.assertEqual(quote(s,row,0,1),("available",60))
        self.assertIs(learn(s,row,0,1,confirmed=False,expected_price=60)[0],s)
        t,reason=learn(s,row,0,1,confirmed=True,expected_price=60)
        self.assertEqual(reason,"learned");self.assertEqual(t.player_state.character.fields["gold"],40)
        self.assertEqual(t.player_state.pets[pet.slot].skills,rt.capture_skill_views((1,)))
        self.assertEqual(t.player_state.pets[pet.slot].state,pet.state)
        self.assertEqual(quote(t,row,0,1),("already_known",None))
        self.assertFalse(s.player_state.pets[pet.slot].skills)
if __name__=="__main__":unittest.main()
