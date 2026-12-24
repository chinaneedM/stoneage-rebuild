import unittest
from fractions import Fraction
from tools.stoneage_character_npc_random_region_index_replay import index_arithmetic,boundary_rolls,ROLL_LIMIT

class RandomRegionIndexTests(unittest.TestCase):
    def test_exact_factor_and_full_region(self):
        r=(230,180,525,200);f=Fraction(1,ROLL_LIMIT)
        self.assertEqual(index_arithmetic(r,0,f),(0,180,0))
        self.assertEqual(index_arithmetic(r,32767,f),(0,180,0))
        self.assertEqual(index_arithmetic(r,ROLL_LIMIT-1,f),(6215,200,295))
        rolls=boundary_rolls(r)
        self.assertEqual(len(rolls),6216)
        self.assertEqual([index_arithmetic(r,i,f)[0] for i in rolls],list(range(6216)))
    def test_outside_roll(self):
        with self.assertRaises(ValueError):index_arithmetic((1,2,3,4),ROLL_LIMIT,Fraction(1,ROLL_LIMIT))
