import unittest
from tools.stoneage_map_world_quiz_corridor_continuous import cardinal
from tools.stoneage_singleplayer_domain import MapPosition

class QuizCorridorControls(unittest.TestCase):
    def test_cardinal_only(self):
        p=MapPosition(800,29,19)
        self.assertTrue(cardinal(MapPosition(800,29,20),p))
        self.assertFalse(cardinal(MapPosition(800,28,20),p))
        self.assertFalse(cardinal(MapPosition(801,29,20),p))
        self.assertFalse(cardinal(p,p))
