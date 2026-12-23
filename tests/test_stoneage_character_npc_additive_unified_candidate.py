import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_additive_unified_candidate import prepare,validate_replay
class AdditiveUnifiedCandidateTests(unittest.TestCase):
    def test_default_pack_unchanged(self):
        self.assertEqual(prepare(None,SimpleNamespace(),None,None,None,None,None,None,None,None)[:2],({},{}))
    def test_replay_gate(self):
        r=dict(schema="stoneage.character-npc.walk-object-flag-replay.r1",original_combined_getter_accumulator_cases=216,default_records=54,
               original_getter_executed=True,original_accumulator_executed=True,
               case_counts={"bit1_initial0_acc0":54,"bit1_initial1_acc1":54,"bit0_initial0_acc1":54,"bit0_initial1_acc1":54},
               complete_movement_executed=False,native_overability_verified=False,new_runtime_admissions=0,quest_unlocked=False)
        validate_replay(r)
        with self.assertRaises(ValueError):validate_replay(dict(r,original_combined_getter_accumulator_cases=215))
