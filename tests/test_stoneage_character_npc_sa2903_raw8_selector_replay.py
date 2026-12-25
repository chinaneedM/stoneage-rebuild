import unittest
from tools.stoneage_character_npc_sa2903_raw8_selector_replay import expected
class SelectorReplayTests(unittest.TestCase):
    def test_exact_and_fallback_are_distinct(self):
        rows=[dict(direction=3,anim_no=2),dict(direction=0,anim_no=0),dict(direction=7,anim_no=0)]
        self.assertEqual(expected(rows,8,0),0)
        self.assertEqual(expected(rows,0,0),1)
        self.assertEqual(expected(rows,7,0),2)
