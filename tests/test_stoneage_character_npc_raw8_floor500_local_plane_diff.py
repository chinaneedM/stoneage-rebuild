import unittest
from tools.stoneage_character_npc_raw8_floor500_local_plane_diff import difference
class LocalPlaneDiffTests(unittest.TestCase):
    def test_plane_union_and_nearest(self):
        r=difference(3,2,[0]*6,[0]*6,[1,0,0,0,0,1],[1,0,0,0,1,0],[(1,0)])
        self.assertEqual((r["tile_differences"],r["object_differences"],r["both_differences"],r["different_cells"]),(2,2,1,3))
        self.assertEqual(r["difference_bounds"],[0,0,2,1])
        self.assertEqual(r["local"][0]["nearest_difference"]["chebyshev_distance"],1)
        self.assertEqual(r["local"][0]["windows"][0]["different_cells"],0)
        self.assertEqual(r["local"][0]["windows"][1]["different_cells"],3)
