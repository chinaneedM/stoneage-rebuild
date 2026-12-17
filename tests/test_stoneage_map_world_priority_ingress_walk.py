import unittest
from types import SimpleNamespace as N
from tools.stoneage_map_world_priority_ingress_walk import floor_route,search_approach
from tools.stoneage_singleplayer_domain import MapPosition
class PriorityIngressWalkTest(unittest.TestCase):
    def test_graph_does_not_use_conditional_or_inactive(self):
        def edge(s,d,active=True,time=None):
            return N(source=N(floor_id=s),destination=N(floor_id=d),active=active,time_token=time)
        t=N(legacy_warps=[edge(1,4,False),edge(1,4,time=1),edge(1,2),edge(2,4)])
        self.assertEqual(floor_route(t,1,4),(2,4))
        self.assertIsNone(floor_route(t,4,1))
    def test_approach_no_unrelated_warp_or_relocation(self):
        target=MapPosition(1,2,0)
        t=N(is_valid_position=lambda p:0<=p.x<=2 and 0<=p.y<=1,
            active_warp_at=lambda p: object() if p==MapPosition(1,1,0) else None)
        class Facade:
            coordinator=N(topology=t)
            def move_one_cell(self,state,*,destination):
                return N(resolution=N(moved=True,warp_triggered=False),session=N(player_position=destination))
        start=N(player_position=MapPosition(1,0,0))
        result,path,_,status=search_approach(Facade(),start,(2,0,2,0),12)
        self.assertEqual(status,"REACHED_SOURCE_RECT")
        self.assertEqual(result.player_position,target)
        self.assertNotIn(MapPosition(1,1,0),path)
        self.assertEqual(search_approach(Facade(),start,(2,0,2,0),1)[3],"SEARCH_BOUND_REACHED")
if __name__=="__main__":unittest.main()
