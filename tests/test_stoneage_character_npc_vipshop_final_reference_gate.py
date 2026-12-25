import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_vipshop_final_reference_gate import classify,role_evidence
class VipGateTests(unittest.TestCase):
    def test_role_gate(self):
        self.assertEqual(classify(True,False,False,0,8,False),"ROLE_UNVERIFIED")
        self.assertEqual(classify(True,False,False,0,0,False),"NO_LOCAL_ENTRY")
        self.assertEqual(classify(True,False,False,1,8,False),"POSITION_CONFLICT")
    def test_missing_role_is_not_default(self):
        self.assertEqual(role_evidence(SimpleNamespace(rules={})),"ROLE_RULE_ABSENT")
        self.assertEqual(role_evidence(SimpleNamespace(rules={"VipShop":SimpleNamespace(initial_overable=None)})),"ROLE_RULE_UNRESOLVED")
        with self.assertRaises(ValueError):
            role_evidence(SimpleNamespace(rules={"VipShop":SimpleNamespace(initial_overable=True)}))
