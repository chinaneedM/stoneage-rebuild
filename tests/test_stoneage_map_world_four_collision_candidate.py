from unittest import TestCase
from tools.stoneage_map_world_four_collision_candidate import agrees_walkability

class FourCollisionTests(TestCase):
    def test_only_literal_binary_decisions(self):
        self.assertTrue(agrees_walkability(301,1,False))
        self.assertTrue(agrees_walkability(0,0,False))
        self.assertFalse(agrees_walkability(0,1,False))
        self.assertFalse(agrees_walkability(2,2,False))
        self.assertFalse(agrees_walkability(0,0,True))
