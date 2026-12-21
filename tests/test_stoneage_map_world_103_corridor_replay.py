import unittest
from tools.stoneage_map_world_103_corridor_replay import chain

class CorridorGraphControls(unittest.TestCase):
    def test_directed_reachability(self):
        routes={1:{2:()},2:{3:()},3:{},4:{1:()}}
        self.assertEqual(chain(routes,1,{3}),(2,3))
        self.assertEqual(chain(routes,1,{1}),())
        self.assertIsNone(chain(routes,1,{4}))
