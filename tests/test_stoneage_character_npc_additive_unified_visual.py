import unittest
from tools.stoneage_character_npc_additive_unified_visual import prepare,policy
class AdditiveUnifiedTests(unittest.TestCase):
    def test_old_pack_no_additions_and_limited_policy(self):
        self.assertEqual(prepare(None,None,None,None,None,None,None,None,{},None)[:2],({},{}))
        self.assertTrue(policy("Bus").initial_overable)
        with self.assertRaises(ValueError):policy("VipShop")
