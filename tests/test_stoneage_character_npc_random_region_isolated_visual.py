import unittest
from tools.stoneage_character_npc_random_region_isolated_visual import positions,ROLLS

class RandomRegionIsolatedVisualTests(unittest.TestCase):
    def test_three_explicit_roll_fixtures(self):
        self.assertEqual(ROLLS,(0,345477,690954))
        self.assertEqual([(p.floor_id,p.x,p.y) for p in positions()],[(100,230,180),(100,231,180),(100,232,180)])
