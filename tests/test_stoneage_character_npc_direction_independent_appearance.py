import unittest
from tools.stoneage_character_npc_direction_independent_appearance import invariant_static

class DirectionIndependentTests(unittest.TestCase):
    def test_same_static_record_only(self):
        g=10
        status={(g,d):"STATIC_STRICT" for d in range(8)}
        m={(g,d):dict(kind="STATIC_ADRN",index=123,source_direction=d) for d in range(8)}
        self.assertEqual(invariant_static(g,m,status),123)
        m[g,7]["index"]=124
        self.assertIsNone(invariant_static(g,m,status))
        status[g,7]="SPR_ACTION_0_STRICT"
        self.assertIsNone(invariant_static(g,m,status))
    def test_missing_or_partial_pairs_held(self):
        self.assertIsNone(invariant_static(10,{},{}))
