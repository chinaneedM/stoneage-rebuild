import unittest
from types import SimpleNamespace as N
from tools.stoneage_map_world_priority_ingress_walk import floor_route,search_approach,search_long_outbound,plan_directed_collision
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
    def test_weighted_long_route_uses_real_step_and_exact_warp(self):
        goal=MapPosition(1,50,50)
        end=MapPosition(2,3,4)
        edge=N(source=goal,destination=end,active=True,time_token=None)
        t=N(legacy_warps=[edge],is_valid_position=lambda p:0<=p.x<=60 and 0<=p.y<=60,
            active_warp_at=lambda p:edge if p==goal else None)
        class Facade:
            coordinator=N(topology=t)
            def move_one_cell(self,state,*,destination):
                p=state.player_position
                self.assert_adjacent(p,destination)
                if destination==goal:
                    return N(resolution=N(moved=True,warp_triggered=True,encounter_suppressed=True),
                             session=N(player_position=end))
                return N(resolution=N(moved=True,warp_triggered=False),session=N(player_position=destination))
            def assert_adjacent(self,p,q):
                assert p.floor_id==q.floor_id and max(abs(p.x-q.x),abs(p.y-q.y))==1
        result,path,expanded,status=search_long_outbound(Facade(),N(player_position=MapPosition(1,0,0)),2,100)
        self.assertEqual(status,"REACHED")
        self.assertEqual(result.player_position,end)
        self.assertEqual(len(path),50)
        self.assertLessEqual(expanded,50)
        self.assertEqual(search_long_outbound(Facade(),N(player_position=MapPosition(1,0,0)),3,100)[3],"NO_ACTIVE_EDGE")
    def test_directed_reverse_planning_never_reverses_entry_semantics(self):
        origin=MapPosition(1,0,0);goal=MapPosition(1,5,0)
        topology=N(is_valid_position=lambda p:p.floor_id==1 and 0<=p.x<=5 and p.y==0,
                   active_warp_at=lambda p:None)
        def east_only(p,q):
            return N(allowed=q.x==p.x+1,reason=None if q.x==p.x+1 else "WEST_DENIED")
        path,status,stats=plan_directed_collision(topology,origin,[goal],east_only,20)
        self.assertEqual(status,"PLANNED")
        self.assertEqual(path,tuple(MapPosition(1,x,0) for x in range(1,6)))
        self.assertGreater(stats["reverse_expanded"],0)
        self.assertEqual(plan_directed_collision(topology,goal,[origin],east_only,20)[1],"DIRECTED_FRONTIER_EXHAUSTED")
    def test_goal_entry_denial_is_reported(self):
        origin=MapPosition(1,0,0);goal=MapPosition(1,2,0)
        topology=N(is_valid_position=lambda p:0<=p.x<=2 and p.y==0,active_warp_at=lambda p:None)
        def gate(p,q):return N(allowed=q!=goal,reason="GOAL_DENIED" if q==goal else None)
        path,status,stats=plan_directed_collision(topology,origin,[goal],gate,20)
        self.assertIsNone(path)
        self.assertEqual(status,"DIRECTED_FRONTIER_EXHAUSTED")
        self.assertTrue(all(not c["allowed"] for c in stats["goal_entry_checks"]))
    def test_priority_profile_extension_preserves_historical_contract(self):
        from pathlib import Path
        from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file
        from tools.stoneage_map_world_priority_gate import extend_profile,IDS
        old=load_runtime_bootstrap_file(Path("game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json"))
        new=extend_profile(old)
        self.assertEqual(new.contract_id,old.contract_id)
        self.assertEqual(new.routes,old.routes)
        self.assertEqual(set(new.transitions)-set(old.transitions),set(IDS.values()))
        self.assertTrue(all(not new.transitions[i].unconditional for i in IDS.values()))
        self.assertEqual(len(old.transitions),3)
        with self.assertRaises(ValueError):extend_profile(new)
if __name__=="__main__":unittest.main()
