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
    def test_priority_frontier_expands_only_verified_saved_arrivals(self):
        from tools.stoneage_map_world_priority_ingress_walk import expand_priority_arrivals
        a=MapPosition(11,0,0);b=MapPosition(12,0,0);c=MapPosition(13,0,0)
        q1=MapPosition(11,1,0);q2=MapPosition(12,1,0)
        def edge(q,p,active=True,time=None):
            return N(source=q,destination=p,active=active,time_token=time)
        topology=N(legacy_warps=[edge(MapPosition(1,1,0),MapPosition(2,0,0)),
                  edge(q1,b),edge(q2,c),edge(MapPosition(11,2,0),MapPosition(14,0,0),time=1),
                  edge(MapPosition(11,3,0),MapPosition(15,0,0),active=False)])
        saved={"arrival":N(player_position=a)}
        class Facade:
            coordinator=N(topology=topology)
            def continue_game(self,key):return saved[key]
            def save_game(self,key,state):saved[key]=state
            def move_one_cell(self,state,*,destination):
                end={q1:b,q2:c}[destination]
                return N(resolution=N(moved=True),session=N(player_position=end))
            def read_viewport(self,state,radius=1):return state.player_position
        def plan(f,state,*,target_floor,limit):
            q,end={12:(q1,b),13:(q2,c)}[target_floor]
            return N(player_position=end),(q,),1,"REACHED",{}
        result=expand_priority_arrivals(Facade(),Facade(),{"arrival":a},[1],planner=plan)
        self.assertEqual(result["ordinary_graph_floor_count"],2)
        self.assertEqual(result["graph_additional_candidate_floor_ids"],[12,13])
        self.assertEqual(result["newly_verified_floor_ids"],[12,13])
        self.assertTrue(all(r["independent_disk_reopen_verified"] for r in result["attempts"]))
        with self.assertRaisesRegex(ValueError,"seed save drift"):
            expand_priority_arrivals(Facade(),Facade(),{"arrival":b},[1],planner=plan)
        calls=[]
        def fail(f,state,*,target_floor,limit):
            calls.append(target_floor)
            return None,(),limit,"PLANNING_BOUND_REACHED",{}
        result=expand_priority_arrivals(Facade(),Facade(),{"arrival":a},[1],planner=fail)
        self.assertEqual(calls,[12])
        self.assertEqual(result["newly_verified_floor_ids"],[])
        self.assertFalse(result["complete_world_verified"])

    def test_20606_chain_seed_receipt_is_fail_closed(self):
        from tools.stoneage_map_world_priority_ingress_walk import verified_20606_seeds
        row=dict(target_floor=20606,status="REACHED",destination=[20606,48,38],
                 destination_save="priority-frontier-2-20606",payload_verified=True,
                 independent_replay_verified=True,independent_disk_reopen_verified=True)
        report=dict(attempts=[row],newly_verified_floor_ids=[20606])
        self.assertEqual(verified_20606_seeds(report),[row])
        for key in ("payload_verified","independent_replay_verified","independent_disk_reopen_verified"):
            broken=dict(row,**{key:False})
            with self.assertRaises(ValueError):
                verified_20606_seeds(dict(attempts=[broken],newly_verified_floor_ids=[20606]))
        with self.assertRaises(ValueError):
            verified_20606_seeds(dict(attempts=[dict(row,destination=[20605,48,38])],
                                      newly_verified_floor_ids=[20606]))
        with self.assertRaises(ValueError):
            verified_20606_seeds(dict(attempts=[],newly_verified_floor_ids=[20606]))
        self.assertEqual(verified_20606_seeds(dict(attempts=[],newly_verified_floor_ids=[])),[])


    def test_alternate_legacy_seed_receipts_fail_closed(self):
        from tools.stoneage_map_world_priority_ingress_walk import verified_legacy_20605_seeds,verified_legacy_reference_seed
        row=dict(position=[20605,4,71],save_key="priority-20605-3-arrival",independent_reopen_verified=True)
        self.assertEqual(verified_legacy_20605_seeds(dict(seed_arrivals=[row])),
                         [dict(destination=[20605,4,71],destination_save=row["save_key"])])
        with self.assertRaises(ValueError):
            verified_legacy_20605_seeds(dict(seed_arrivals=[dict(row,independent_reopen_verified=False)]))
        r=dict(status="REACHED_REFERENCE",source_floor=20605,target=[20606,64,3],arrival=[20606,64,3],
               arrival_save="alt-arrival",newly_verified_floor_ids=[20606],
               independent_replay_verified=True,payload_verified=True,independent_disk_reopen_verified=True,
               player_state_preserved=True)
        self.assertEqual(verified_legacy_reference_seed(r,20605,(20606,64,3),"alt"),
                         [dict(destination=[20606,64,3],destination_save="alt-arrival")])
        with self.assertRaises(ValueError):
            verified_legacy_reference_seed(dict(r,arrival=[20606,48,38]),20605,(20606,64,3),"alt")
        with self.assertRaises(ValueError):
            verified_legacy_reference_seed(dict(r,status="DIRECTED_FRONTIER_EXHAUSTED"),20605,(20606,64,3),"alt")
if __name__=="__main__":unittest.main()
