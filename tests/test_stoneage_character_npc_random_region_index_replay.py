import unittest
from fractions import Fraction
from tools.stoneage_character_npc_random_region_index_replay import index_arithmetic

class RandomRegionIndexTests(unittest.TestCase):
    def test_inclusive_region(self):
        r=(230,180,525,200);f=Fraction(1,32768)
        self.assertEqual(index_arithmetic(r,0,f),(0,180,0))
        self.assertEqual(index_arithmetic(r,32767,f),(6215,200,295))
    def test_outside_roll(self):
        with self.assertRaises(ValueError):index_arithmetic((1,2,3,4),32768,Fraction(1,32768))
