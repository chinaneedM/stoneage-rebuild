import unittest
from tools.stoneage_character_npc_vipshop_final_reference_gate import classify
class VipGateTests(unittest.TestCase):
    def test_role_gate(self):
        self.assertEqual(classify(True,False,False,0,8,False),"ROLE_UNVERIFIED")
        self.assertEqual(classify(True,False,False,0,0,False),"NO_LOCAL_ENTRY")
        self.assertEqual(classify(True,False,False,1,8,False),"POSITION_CONFLICT")
