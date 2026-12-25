import unittest
from tools.stoneage_character_npc_raw8_role_init_execution import PROFILES,uc_signed
class RoleExecutionTests(unittest.TestCase):
    def test_control_profiles_and_signed_values(self):
        self.assertEqual(len(set(PROFILES)),4)
        self.assertEqual(uc_signed(0xffffffff),-1)
        self.assertEqual(uc_signed(8),8)
