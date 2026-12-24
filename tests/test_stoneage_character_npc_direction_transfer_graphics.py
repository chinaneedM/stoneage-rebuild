import unittest
from tools.stoneage_character_npc_direction_transfer_graphics import conditional_pairs

class DirectionTransferTests(unittest.TestCase):
    def test_no_normalization_of_out_of_range_values(self):
        rows=[dict(key=["fixture",i],floor=1,graphic=100+i,direction=None) for i in range(8)]
        selected=conditional_pairs(rows,[8,8,6,6,4,46,0,8])
        self.assertEqual([r["key"][1] for r in selected],[2,3,4,6])
        self.assertEqual([r["direction"] for r in selected],[6,6,4,0])
