import unittest
from tools.stoneage_character_npc_fixed_role_candidate import ROLES,role_rule

class FixedRoleCandidateTests(unittest.TestCase):
    def test_role_scope(self):
        self.assertEqual(sum(ROLES.values()),25)
        for role in ROLES:self.assertIs(role_rule(role).initial_overable,True)
        for role in ("VipShop","Warp","TownPeople","",None):
            with self.assertRaises(ValueError):role_rule(role)
