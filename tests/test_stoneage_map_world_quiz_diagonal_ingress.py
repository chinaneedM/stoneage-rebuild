import unittest
from tools.stoneage_map_world_quiz_diagonal_ingress import eligible

class QuizGateControls(unittest.TestCase):
    def test_level_and_item_bounds(self):
        for level in (0,29,30,49,50,69,70,80):
            for ids in (set(),{2755},{2757},{2755,2757}):
                self.assertEqual(eligible(811,level,ids),29<level<50 and 2755 in ids)
                self.assertEqual(eligible(851,level,ids),level>69 and 2757 in ids)
