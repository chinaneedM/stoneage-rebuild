from unittest import TestCase
from tools.stoneage_map_world_later_reciprocal_runtime import nonportal_neighbors
from tools.stoneage_singleplayer_domain import MapPosition

class LaterRuntimeTests(TestCase):
    def test_exclude_other_trigger_cells(self):
        class Topology:
            def active_warp_at(self,p):return object() if p.x==1 else None
        steps=[dict(neighbor=[1,2],inward=True),dict(neighbor=[2,2],inward=True),
               dict(neighbor=[3,2],inward=False)]
        self.assertEqual(nonportal_neighbors(Topology(),MapPosition(60072,0,2),steps,"inward"),
                         [MapPosition(60072,2,2)])
