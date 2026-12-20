from unittest import TestCase
from tools.stoneage_map_world_eden_race_local_layout import diff_window

class LocalLayoutTests(TestCase):
    def test_boundary_and_different_planes(self):
        a=((1,2,3,4,5,6),(0,0,0,0,0,0))
        b=((1,2,3,4,5,7),(0,0,0,0,0,8))
        self.assertTrue(diff_window(3,2,a,b,0,0,1)["exact"])
        self.assertEqual(diff_window(3,2,a,b,2,1,1),
            dict(rect=[1,0,2,1],cells=4,tile_diff=1,object_diff=1,any_diff=1,exact=False))
        with self.assertRaises(ValueError):diff_window(3,2,a,b,3,1,0)
