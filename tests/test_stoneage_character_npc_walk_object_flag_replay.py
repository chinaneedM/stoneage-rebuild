import unittest
from tools.stoneage_character_npc_walk_object_flag_replay import expected_accumulator
class ObjectFlagReplayTests(unittest.TestCase):
    def test_collision_accumulator_retains_prior_block(self):
        self.assertEqual([expected_accumulator(b,i) for b in (0,1) for i in (0,1)],[1,1,0,1])
        with self.assertRaises(ValueError):expected_accumulator(2,0)
