from unittest import TestCase
from tools.stoneage_map_world_eden_race_collision import neighbors

class EdenRaceCollisionTests(TestCase):
    def test_boundary_neighbors(self):
        self.assertEqual(len(neighbors(87,135,200,200)),8)
        self.assertEqual(set(neighbors(0,26,50,50)),{(1,26),(0,25),(0,27),(1,25),(1,27)})
        self.assertEqual(len(neighbors(0,0,50,50)),3)
