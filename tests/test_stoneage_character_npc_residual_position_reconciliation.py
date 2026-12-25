import unittest
from tools.stoneage_character_npc_residual_position_reconciliation import classify_group
class GroupGateTests(unittest.TestCase):
    def test_exact_shared_only(self):
        a=[True,False,False,2,True,True,True,True,True,False]
        self.assertEqual(classify_group(*a),"SHARED_APPEARANCE_REVIEW")
        for i,expected in ((4,"MATERIAL_HELD"),(5,"DIFFERENT_APPEARANCE_HELD"),(6,"DIFFERENT_ROLE_HELD"),(7,"SOURCE_OCCUPANCY_HELD"),(8,"SOURCE_OCCUPANCY_HELD")):
            v=list(a);v[i]=False;self.assertEqual(classify_group(*v),expected)
        a[-1]=True;self.assertEqual(classify_group(*a),"EXISTING_VISUAL_REVIEW")
