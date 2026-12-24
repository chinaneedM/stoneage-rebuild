import unittest
from tools.stoneage_character_npc_random_region_stable_reference import select

class StableReferenceTests(unittest.TestCase):
    def test_stable_selection(self):
        self.assertEqual(select([1,2,3],"0"*63+"5"),3)
        with self.assertRaises(ValueError):select([1,1],"0"*64)
        with self.assertRaises(ValueError):select([],"0"*64)
