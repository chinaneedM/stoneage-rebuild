import hashlib
import struct
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from tools.stoneage_map_world_server_visual import ServerVillageViewportSource
from tools.stoneage_recovered25_region_payload import (
    EngineNeutralMapRegion, SERVER_LS2MAP_TWO_PLANE, EVENT_PLANE_SEPARATE,
)

class ServerVisualTest(unittest.TestCase):
    def test_exact_server_planes_and_fail_closed(self):
        header=bytearray(44)
        header[:6]=b"LS2MAP"
        struct.pack_into(">H",header,6,1000)
        struct.pack_into(">HH",header,40,3,2)
        raw=bytes(header)+struct.pack(">12H",101,102,103,104,105,106,0,201,0,0,202,0)
        digest=hashlib.sha256(raw).hexdigest()
        p=EngineNeutralMapRegion(1000,3,2,1,0,2,1,(102,103,105,106),(201,0,202,0),None,
                                 SERVER_LS2MAP_TWO_PLANE,EVENT_PLANE_SEPARATE,digest)
        with tempfile.TemporaryDirectory() as directory, patch(
                "tools.stoneage_map_world_server_visual.PINS",{1000:("nested/map",(3,2),digest)}):
            root=Path(directory)
            (root/"Nested").mkdir()
            (root/"Nested"/"Map").write_bytes(raw)
            source=ServerVillageViewportSource(root)
            self.assertTrue(source.verify_region(p))
            for bad in (replace(p,tile_ids=(102,103,105,999)),replace(p,object_ids=(201,0,0,0)),
                        replace(p,payload_sha256="0"*64),replace(p,floor_id=2000)):
                with self.assertRaises(ValueError):source.verify_region(bad)
            (root/"Nested"/"Map").write_bytes(raw[:-1]+b"\xff")
            with self.assertRaises(ValueError):ServerVillageViewportSource(root).verify_region(p)

    def test_non_village_source_uses_exact_explicit_pin(self):
        header=bytearray(44)
        header[:6]=b"LS2MAP"
        struct.pack_into(">H",header,6,4321)
        struct.pack_into(">HH",header,40,2,1)
        raw=bytes(header)+struct.pack(">4H",101,102,0,201)
        digest=hashlib.sha256(raw).hexdigest()
        p=EngineNeutralMapRegion(4321,2,1,0,0,1,0,(101,102),(0,201),None,
                                 SERVER_LS2MAP_TWO_PLANE,EVENT_PLANE_SEPARATE,digest)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/"map").write_bytes(raw)
            self.assertTrue(ServerVillageViewportSource(root,pins={4321:("map",(2,1),digest)}).verify_region(p))
            with self.assertRaises(ValueError):
                ServerVillageViewportSource(root).verify_region(p)

class DirectedFloorCoverageTest(unittest.TestCase):
    def test_direction_conditions_cycles_and_unreachable(self):
        from types import SimpleNamespace as N
        from tools.stoneage_map_world_real_start_smoke import directed_floor_coverage
        def edge(a,b,active=True,token=None):
            return N(source=N(floor_id=a),destination=N(floor_id=b),active=active,time_token=token)
        topology=N(maps={i:None for i in range(1,7)},legacy_warps=(
            edge(1,2),edge(1,2),edge(2,1),edge(2,3),edge(3,4,token=1),
            edge(3,5,False),edge(6,1)))
        graph=directed_floor_coverage(topology,[1,2])
        self.assertEqual(graph["active_unconditional_edges"],5)
        self.assertEqual(graph["unique_directed_floor_pairs"],4)
        self.assertEqual(graph["reachable_counts_by_origin"],{"1":3,"2":3})
        self.assertEqual(graph["reachable_floor_ids"],[1,2,3])
        self.assertEqual(graph["unreachable_floor_ids"],[4,5,6])
        self.assertFalse(graph["movement_verified"])
        with self.assertRaises(ValueError):
            directed_floor_coverage(topology,[7])
        topology.legacy_warps+=(edge(1,7),)
        with self.assertRaises(ValueError):
            directed_floor_coverage(topology,[1])

class GapImageSourceTest(unittest.TestCase):
    def test_unique_alias_extent_and_ambiguous_fail_closed(self):
        from io import BytesIO
        from tools.stoneage_map_world_real_start_smoke import decode_missing_rows
        def record(alias,start,size):
            raw=bytearray(80)
            struct.pack_into("<IIIiiii",raw,0,77,start,size,-1,2,1,1)
            struct.pack_into("<I",raw,76,alias)
            return bytes(raw)
        adrn=record(101,0,16)+record(102,0,16)*2+record(103,8,16)
        with patch("tools.stoneage_item06_mixed25_item_pixels.render_bitmap",
                   return_value=("strict",None,b"\x01",b"synthetic PNG")) as decoder:
            rows=decode_missing_rows({101,102,103,104},adrn,BytesIO(b"x"*16),16,[])
        self.assertEqual([r["status"] for r in rows],
                         ["strict","AMBIGUOUS","OUTSIDE_BOUNDED_RD_EXTENT","ABSENT"])
        self.assertEqual(decoder.call_count,1)
        self.assertIn("indices_sha256",rows[0])
        self.assertTrue(all("indices_sha256" not in r for r in rows[1:]))

class OutboundDiagnosticTest(unittest.TestCase):
    def test_exact_source_at_arrival_needs_a_real_step_off_and_back(self):
        from types import SimpleNamespace as N
        from tools.stoneage_map_world_real_start_smoke import search_outbound
        from tools.stoneage_singleplayer_domain import MapPosition as P
        origin,side,end=P(5,3,3),P(5,4,3),P(6,3,3)
        edge=N(source=origin,destination=end,active=True,time_token=None)
        topology=N(legacy_warps=[edge],active_warp_at={origin:edge}.get,
                   is_valid_position=lambda p:p in (origin,side))
        calls=[]
        def move(state,*,destination):
            calls.append((state.player_position,destination))
            warp=destination==origin
            return N(session=N(player_position=end if warp else destination),
                     resolution=N(moved=True,warp_triggered=warp,encounter_suppressed=warp))
        f=N(coordinator=N(topology=topology),move_one_cell=move)
        state=N(player_position=origin)
        result,path,_,status=search_outbound(f,state,6,exact_source=origin)
        self.assertEqual((result.player_position,path,status),(end,(side,origin),"REACHED"))
        self.assertEqual(calls,[(origin,side),(side,origin)])
        f.move_one_cell=lambda state,**kw:N(session=state,resolution=N(moved=False))
        result,path,_,status=search_outbound(f,state,6,exact_source=origin)
        self.assertEqual((result,path,status),(None,(),"SEARCH_EXHAUSTED"))

    def test_exact_exit_selection_and_collision_reason(self):
        from types import SimpleNamespace as N
        from tools.stoneage_map_world_real_start_smoke import search_outbound
        from tools.stoneage_singleplayer_domain import MapPosition as P
        start=P(1,1,1)
        exit_a=P(1,2,1)
        exit_b=P(1,1,2)
        dest_a=P(2,0,0)
        dest_b=P(2,1,1)
        edges={exit_a:N(source=exit_a,destination=dest_a,active=True,time_token=None),
               exit_b:N(source=exit_b,destination=dest_b,active=True,time_token=None)}
        topo=N(legacy_warps=tuple(edges.values()),active_warp_at=edges.get,
               is_valid_position=lambda p:p in {start,exit_a,exit_b})
        calls=[]
        def move(session,*,destination):
            calls.append(destination)
            if destination==exit_a:
                return N(session=session,resolution=N(moved=False,blocked_reason="entry_rejected"),
                         static_collision=N(allowed=False,reason="object_walkable_mode_0"),
                         dynamic_collision=None,live_occupancy_object_ids=(),
                         collision_provider_kind="SYNTHETIC")
            return N(session=N(player_position=dest_b),
                     resolution=N(moved=True,warp_triggered=True,encounter_suppressed=True))
        facade=N(coordinator=N(topology=topo),move_one_cell=move)
        trace={}
        got,path,expanded,status=search_outbound(facade,N(player_position=start),2,
                                                exact_source=exit_a,diagnostic=trace)
        self.assertIsNone(got)
        self.assertEqual(status,"SEARCH_EXHAUSTED")
        self.assertEqual(calls,[exit_a])
        self.assertEqual(trace["blocked_reason_counts"],{"object_walkable_mode_0":1})
        self.assertEqual(trace["skipped_unrelated_warp"],1)
        got,path,expanded,status=search_outbound(facade,N(player_position=start),2,exact_source=exit_b)
        self.assertEqual(status,"REACHED")
        self.assertEqual(got.player_position,dest_b)
        self.assertEqual(path,(exit_b,))

class OutdoorTargetRankingTest(unittest.TestCase):
    def test_ranking_deduplicates_and_excludes_unavailable_edges(self):
        from types import SimpleNamespace as N
        from tools.stoneage_singleplayer_domain import MapPosition as P
        from tools.stoneage_map_world_real_start_smoke import rank_outdoor_targets
        def e(f,x,y,t,active=True,token=None):
            return N(source=P(f,x,y),destination=P(t,0,0),active=active,time_token=token)
        topology=N(legacy_warps=(
            e(100,1,0,11),e(100,9,0,11),e(100,3,0,12),e(100,0,0,13),
            e(100,0,0,14,False),e(100,0,0,15,token="TIME"),e(100,0,0,100),
            e(200,0,2,21),e(200,0,4,22)))
        starts={"a":P(100,0,0),"b":P(100,10,0),"c":P(200,0,0)}
        self.assertEqual(rank_outdoor_targets(topology,starts,{13},1),
                         [(100,1,11,"a"),(200,2,21,"c")])
        self.assertEqual(rank_outdoor_targets(topology,starts,{13},4),
                         [(100,1,11,"a"),(100,3,12,"a"),(200,2,21,"c"),(200,4,22,"c")])

    def test_expansion_orchestration_reports_and_replays(self):
        from types import SimpleNamespace as N
        from tools.stoneage_singleplayer_domain import MapPosition as P
        from tools.stoneage_map_world_real_start_smoke import verify_outdoor_expansion
        a=N(player_position=P(100,0,0))
        b=N(player_position=P(200,0,0))
        c=N(player_position=P(101,0,0))
        command=P(100,1,0)
        edge=N(source=command,destination=c.player_position,active=True,time_token=None)
        saved={"a":a,"b":b}
        events=[]
        def save(key,value):saved[key]=value
        first=N(continue_game=saved.__getitem__,save_game=save,
                coordinator=N(topology=N(legacy_warps=(edge,))))
        second=N(continue_game=saved.__getitem__,
                 move_one_cell=lambda session,**kw:N(session=c,resolution=N(moved=True)))
        with patch("tools.stoneage_map_world_real_start_smoke.search_outbound",
                   return_value=(c,(command,),1,"REACHED")):
            rows=verify_outdoor_expansion(first,second,["a","b"],set(),
                 lambda facade,session:{"absent_from_base_MAP09":[]},
                 lambda stage,target:events.append((stage,target)))
        self.assertEqual(events,[("outdoor_expansion_search",101)])
        self.assertEqual(len(rows),1)
        self.assertTrue(rows[0]["independent_replay_verified"])
        self.assertTrue(rows[0]["independent_disk_reopen_verified"])
        self.assertEqual(saved["map-world-expanded-100-101"],c)

    def test_multihop_uses_only_verified_seeds_and_bounds_waves(self):
        from tools.stoneage_map_world_real_start_smoke import verify_multihop_frontier
        initial=[dict(status="REACHED",origin_floor=100,target_floor=11,
                      independent_disk_reopen_verified=True,independent_replay_verified=True),
                 dict(status="SEARCH_BOUND_REACHED",origin_floor=100,target_floor=12)]
        a=dict(status="REACHED",origin_floor=11,target_floor=21)
        b=dict(status="SEARCH_EXHAUSTED",origin_floor=11,target_floor=22)
        c=dict(status="REACHED",origin_floor=21,target_floor=31)
        with patch("tools.stoneage_map_world_real_start_smoke.verify_outdoor_expansion",
                   side_effect=[[a,b],[c]]) as run:
            report=verify_multihop_frontier(None,None,initial,{100},None,lambda *args:None,
                                          rounds=2,max_targets=3)
            self.assertEqual(run.call_args_list[0].args[2],["map-world-expanded-100-11"])
            self.assertEqual(run.call_args_list[1].args[2],["map-world-expanded-11-21"])
            self.assertEqual(run.call_args_list[1].kwargs["max_targets"],1)
        self.assertEqual(report["newly_verified_floor_ids"],[21,31])
        self.assertEqual([r["wave"] for r in report["attempts"]],[1,1,2])
        self.assertFalse(report["complete_world_verified"])
        initial[0]["independent_disk_reopen_verified"]=False
        with self.assertRaises(ValueError):
            verify_multihop_frontier(None,None,initial,{100},None,lambda *args:None)

    def test_persistent_frontier_retains_earlier_and_excludes_attempted_positions(self):
        from types import SimpleNamespace as N
        from tools.stoneage_singleplayer_domain import MapPosition as P
        from tools.stoneage_map_world_real_start_smoke import rank_outdoor_targets,verify_persistent_frontier
        edge=N(source=P(100,1,0),destination=P(11,0,0),active=True,time_token=None)
        self.assertEqual(rank_outdoor_targets(N(legacy_warps=(edge,)),
                         {"a":P(100,0,0),"b":P(100,4,0)},set(),
                         excluded_attempts={(100,0,0,11)}),[(100,3,11,"b")])
        initial=[dict(status="REACHED",origin_floor=100,target_floor=11,origin=[100,0,0],
                      independent_disk_reopen_verified=True,independent_replay_verified=True)]
        one=dict(status="REACHED",origin_floor=11,target_floor=21,origin=[11,0,0],
                 independent_disk_reopen_verified=True,independent_replay_verified=True)
        with patch("tools.stoneage_map_world_real_start_smoke.verify_outdoor_expansion",
                   side_effect=[[one],[]]) as run:
            report=verify_persistent_frontier(None,None,["a"],initial,{100},None,lambda *args:None)
        self.assertEqual(run.call_args_list[0].args[2],["a","map-world-expanded-100-11"])
        self.assertEqual(run.call_args_list[1].args[2],["a","map-world-expanded-100-11","map-world-expanded-11-21"])
        self.assertIn((100,0,0,11),run.call_args_list[0].kwargs["excluded_attempts"])
        self.assertIn((11,0,0,21),run.call_args_list[1].kwargs["excluded_attempts"])
        self.assertEqual(report["newly_verified_floor_ids"],[21])

class DirectedFrontierTest(unittest.TestCase):
    def test_arrival_views_use_reopened_positions_and_require_exact_planes_and_actor(self):
        from types import SimpleNamespace as N
        from tools.stoneage_map_world_real_start_smoke import verify_arrival_views,CLIENT_DAT_THREE_PLANE
        from tools.stoneage_singleplayer_domain import MapPosition as P
        pos=P(1,2,3)
        starts={"a":pos,"b":pos,"c":P(1,2,4),"d":P(2,1,1)}
        def region(s):
            kind=CLIENT_DAT_THREE_PLANE if s.player_position.floor_id==1 else SERVER_LS2MAP_TWO_PLANE
            return N(payload=N(source_kind=kind,payload_sha256="source"))
        f=N(continue_game=lambda key:N(player_position=starts[key]),read_viewport=region)
        def frame(view,p):
            server=p.floor_id==2
            return N(size=(960,640),tobytes=lambda:b"test"),dict(floor=p.floor_id,
                    payload_sha256="source",exact_runtime_LS2MAP_planes_verified=server,
                    exact_runtime_DAT_planes_verified=not server,player_marker_only=False,
                    actor_source_preview_verified=True)
        result=verify_arrival_views(f,f,starts,N(frame=frame))
        self.assertEqual((result["reopened_frames"],result["distinct_positions"],
                          result["distinct_floors"]),(4,3,2))
        for bad in (dict(player_marker_only=True),dict(actor_source_preview_verified=False),
                    dict(payload_sha256="changed"),dict(exact_runtime_DAT_planes_verified=False)):
            def broken(view,p):
                image,receipt=frame(view,p)
                return image,{**receipt,**bad}
            with self.assertRaisesRegex(ValueError,"arrival frame identity"):
                verify_arrival_views(f,f,starts,N(frame=broken))
        with self.assertRaisesRegex(ValueError,"arrival frame save drift"):
            verify_arrival_views(f,f,{"a":P(1,1,1)},N(frame=frame))

    def test_missing_landing_can_require_return_through_a_chain_of_known_floors(self):
        from types import SimpleNamespace as N
        from tools.stoneage_map_world_real_start_smoke import alternate_entry
        from tools.stoneage_singleplayer_domain import MapPosition as P
        starts={str(i):P(i,0,0) for i in (1,2,3,4)}
        known={1,2,3,4}
        def edge(i,j):
            return N(source=P(i,1,0),destination=P(j,2,0),active=True,time_token=None)
        # Exit to 5 is inaccessible from the old arrival on 1. Work backwards
        # through the failed 2 -> 1 and 3 -> 2 entries to select 4 -> 3.
        a,b,c=edge(2,1),edge(3,2),edge(4,3)
        topology=N(legacy_warps=[edge(1,5),a,b,c,edge(9,1)])
        tried={(starts["2"],a.source),(starts["3"],b.source)}
        self.assertEqual(alternate_entry(topology,starts,known,tried),("4",c))
        starts["new"]=c.destination
        self.assertEqual(alternate_entry(topology,starts,known,tried),("new",b))
        tried.add((c.destination,b.source))
        self.assertIsNone(alternate_entry(topology,starts,known,tried))
        # An exhausted cycle has no untried source and must terminate.
        topology.legacy_warps=[edge(1,5),a,b,edge(1,3)]
        tried.add((starts["1"],P(1,1,0)))
        del starts["new"]
        self.assertIsNone(alternate_entry(topology,starts,known,tried))

    def test_alternate_arrival_unlocks_exit_without_counting_the_same_floor_twice(self):
        from types import SimpleNamespace as N
        from tools.stoneage_singleplayer_domain import MapPosition as P
        from tools.stoneage_map_world_real_start_smoke import verify_directed_frontier
        start,old,new,end=P(1,0,0),P(2,1,1),P(2,7,7),P(3,1,1)
        q,r=P(1,1,0),P(2,8,7)
        def edge(src,dst,active=True,token=None):
            return N(source=src,destination=dst,active=active,time_token=token)
        edges=[edge(q,new),edge(r,end),edge(P(1,0,1),old),
               edge(start,P(2,5,5),False),edge(P(1,0,2),P(2,5,6),True,"N")]
        topology=N(legacy_warps=edges,is_valid_position=lambda p:p in (start,q,r,old,new,end),
                   active_warp_at={e.source:e for e in edges if e.active}.get)
        state=lambda p:N(player_position=p)
        saved={"start":state(start),"first":state(old)}
        def move(s,*,destination):
            self.assertIn((s.player_position,destination),[(start,q),(new,r)])
            return N(session=state({q:new,r:end}[destination]),
                     resolution=N(moved=True,warp_triggered=True,encounter_suppressed=True))
        f=N(coordinator=N(topology=topology),continue_game=saved.__getitem__,
            save_game=saved.__setitem__,move_one_cell=move)
        other=N(continue_game=saved.__getitem__,move_one_cell=move)
        calls=[]
        def plan(facade,s,*,target_floor,limit):
            calls.append((s.player_position,target_floor))
            if s.player_position==old:return None,(),1,"DIRECTED_FRONTIER_EXHAUSTED",{}
            return state(end),(r,),1,"REACHED",{}
        result=verify_directed_frontier(f,other,[],{1,2},lambda f,s:s.player_position,
                  lambda *a:None,entry_saves={"start":[1,0,0],"first":[2,1,1]},
                  max_alternates=2,planner=plan)
        self.assertEqual(calls,[(old,3),(new,3)])
        self.assertEqual(result["newly_verified_floor_ids"],[3])
        self.assertEqual(result["verified_floor_ids"],[1,2,3])
        self.assertEqual(len(result["alternate_attempts"]),1)
        arrival=result["alternate_attempts"][0]
        self.assertEqual(arrival["destination"],[2,7,7])
        self.assertTrue(arrival["independent_disk_reopen_verified"])
        self.assertEqual(result["attempts"][-1]["origin_save"],arrival["destination_save"])
        self.assertEqual(saved["first"].player_position,old)

    def test_retry_only_verified_saved_origin_and_followup(self):
        from types import SimpleNamespace as N
        from tools.stoneage_singleplayer_domain import MapPosition as P
        from tools.stoneage_map_world_real_start_smoke import verify_directed_frontier
        a=N(player_position=P(100,0,0));b=N(player_position=P(11,0,0));c=N(player_position=P(12,0,0))
        q=P(100,1,0);r=P(11,1,0)
        saved={"a":a}
        edges=[N(source=q,destination=b.player_position,active=True,time_token=None),
               N(source=r,destination=c.player_position,active=True,time_token=None)]
        facade=N(continue_game=saved.__getitem__,save_game=lambda k,v:saved.__setitem__(k,v),
                 coordinator=N(topology=N(legacy_warps=edges)))
        other=N(continue_game=saved.__getitem__,move_one_cell=lambda state,**kw:
                N(resolution=N(moved=True),session={q:b,r:c}[kw["destination"]]))
        old=dict(status="SEARCH_BOUND_REACHED",origin_floor=100,origin=[100,0,0],
                 origin_save="a",target_floor=11,heuristic_distance=1)
        calls=[]
        def planner(f,state,*,target_floor,limit):
            calls.append((state.player_position.floor_id,target_floor,limit))
            return (b,(q,),1,"REACHED",{}) if target_floor==11 else (c,(r,),1,"REACHED",{})
        result=verify_directed_frontier(facade,other,[old,old],{100},lambda f,s:s.player_position,
                     lambda *a:None,max_retries=2,max_followups=1,search_limit=10,planner=planner)
        self.assertEqual(calls,[(100,11,10),(11,12,10)])
        self.assertEqual(result["newly_verified_floor_ids"],[11,12])
        self.assertEqual(result["retry_attempt_count"],1)
        self.assertEqual(result["followup_attempt_count"],1)
        self.assertTrue(all(r["independent_disk_reopen_verified"] for r in result["attempts"]))
        with self.assertRaisesRegex(ValueError,"original save drift"):
            verify_directed_frontier(facade,other,[{**old,"origin":[100,3,4]}],{100},None,
                                    lambda *a:None,planner=planner)

    def test_directed_continuation_reopens_only_verified_arrivals(self):
        from types import SimpleNamespace as N
        from tools.stoneage_singleplayer_domain import MapPosition as P
        from tools.stoneage_map_world_real_start_smoke import verify_directed_frontier
        a=N(player_position=P(11,0,0));b=N(player_position=P(12,0,0));q=P(11,1,0)
        saved={"prior":a}
        edge=N(source=q,destination=b.player_position,active=True,time_token=None)
        f=N(continue_game=saved.__getitem__,save_game=lambda k,v:saved.__setitem__(k,v),
            coordinator=N(topology=N(legacy_warps=[edge])))
        other=N(continue_game=saved.__getitem__,move_one_cell=lambda state,**kw:N(resolution=N(moved=True),session=b))
        row=dict(status="REACHED",origin=[100,0,0],target_floor=11,destination=[11,0,0],
                 destination_save="prior",independent_replay_verified=True,
                 independent_disk_reopen_verified=True,payload_verified=True)
        kw=dict(max_retries=0,max_followups=1,planner=lambda *a,**k:(b,(q,),1,"REACHED",{}))
        result=verify_directed_frontier(f,other,[],{100},lambda f,s:s.player_position,
                    lambda *a:None,previous_directed=[row],**kw)
        self.assertEqual(result["newly_verified_floor_ids"],[12])
        self.assertEqual(result["attempts"][0]["origin_save"],"prior")
        with self.assertRaisesRegex(ValueError,"continuation seed not verified"):
            verify_directed_frontier(f,other,[],{100},None,lambda *a:None,
                    previous_directed=[{**row,"payload_verified":False}],**kw)

    def test_third_wave_retains_both_prior_rounds_and_failed_pair_scope(self):
        from types import SimpleNamespace as N
        from tools.stoneage_singleplayer_domain import MapPosition as P
        from tools.stoneage_map_world_real_start_smoke import verify_directed_frontier
        a=N(player_position=P(11,0,0));b=N(player_position=P(12,0,0));c=N(player_position=P(13,0,0))
        q=P(11,1,0);r=P(12,1,0)
        saved={"one":a,"two":b}
        edges=[N(source=q,destination=P(14,0,0),active=True,time_token=None),
               N(source=r,destination=c.player_position,active=True,time_token=None)]
        f=N(continue_game=saved.__getitem__,save_game=lambda k,v:saved.__setitem__(k,v),
            coordinator=N(topology=N(legacy_warps=edges)))
        other=N(continue_game=saved.__getitem__,move_one_cell=lambda state,**kw:N(resolution=N(moved=True),session=c))
        def row(target,origin,dest,key):
            return dict(status="REACHED",origin=origin,target_floor=target,destination=dest,
                        destination_save=key,independent_replay_verified=True,
                        independent_disk_reopen_verified=True,payload_verified=True)
        previous=[row(11,[100,0,0],[11,0,0],"one"),
                  row(12,[11,0,0],[12,0,0],"two"),
                  dict(status="DIRECTED_FRONTIER_EXHAUSTED",origin=[11,0,0],target_floor=14)]
        calls=[]
        def planner(f,state,*,target_floor,limit):
            calls.append((state.player_position.floor_id,target_floor))
            return c,(r,),1,"REACHED",{}
        result=verify_directed_frontier(f,other,[],{100},lambda f,s:s.player_position,
                lambda *a:None,max_retries=0,max_followups=2,planner=planner,previous_directed=previous)
        self.assertEqual(calls,[(12,13)])
        self.assertEqual(result["newly_verified_floor_ids"],[13])

    def test_reuse_expanded_arrival_validates_position_payload_and_replay(self):
        from types import SimpleNamespace as N
        from tools.stoneage_singleplayer_domain import MapPosition as P
        from tools.stoneage_map_world_real_start_smoke import verify_directed_frontier
        a=N(player_position=P(11,2,3));b=N(player_position=P(12,0,0))
        q=P(11,3,3);key="map-world-expanded-100-11"
        saved={key:a}
        edge=N(source=q,destination=b.player_position,active=True,time_token=None)
        f=N(continue_game=saved.__getitem__,save_game=lambda k,v:saved.__setitem__(k,v),
            coordinator=N(topology=N(legacy_warps=[edge])))
        other=N(continue_game=saved.__getitem__,move_one_cell=lambda state,**kw:N(resolution=N(moved=True),session=b))
        row=dict(status="REACHED",origin=[100,0,0],origin_floor=100,target_floor=11,
                 destination=[11,2,3],independent_replay_verified=True,
                 independent_disk_reopen_verified=True,payload_verified=True)
        calls=[]
        def planner(f,state,*,target_floor,limit):
            calls.append((state.player_position.floor_id,target_floor))
            return b,(q,),1,"REACHED",{}
        kw=dict(max_retries=0,max_followups=1,planner=planner,reuse_expanded_arrivals=True)
        inspect=lambda f,s:s.player_position
        result=verify_directed_frontier(f,other,[row],{100},inspect,lambda *a:None,**kw)
        self.assertEqual(result["newly_verified_floor_ids"],[12])
        self.assertEqual(result["reused_expanded_arrivals"][0]["save_key"],key)
        self.assertEqual(calls,[(11,12)])
        with self.assertRaisesRegex(ValueError,"expanded arrival payload not verified"):
            verify_directed_frontier(f,other,[{**row,"payload_verified":False}],{100},inspect,lambda *a:None,**kw)
        with self.assertRaisesRegex(ValueError,"expanded arrival save drift"):
            verify_directed_frontier(f,other,[{**row,"destination":[11,0,0]}],{100},inspect,lambda *a:None,**kw)
        with self.assertRaisesRegex(ValueError,"expanded arrival independent payload differs"):
            verify_directed_frontier(f,other,[row],{100},lambda facade,s:facade is f,lambda *a:None,**kw)

    def test_retained_entry_saves_try_another_landing_then_continue_from_disk(self):
        from types import SimpleNamespace as N
        from tools.stoneage_singleplayer_domain import MapPosition as P
        from tools.stoneage_map_world_real_start_smoke import verify_directed_frontier
        first,second,room,exit_pos=P(10,1,1),P(10,8,1),P(11,2,3),P(12,1,1)
        q,r=P(10,2,1),P(11,3,3)
        def edge(src,dst,active=True,token=None):
            return N(source=src,destination=dst,active=active,time_token=token)
        edges=[edge(q,room),edge(r,exit_pos),edge(P(10,7,1),P(13,0,0),False),
               edge(P(10,8,2),P(14,0,0),token="N"),edge(P(11,2,2),first)]
        def state(pos):return N(player_position=pos)
        saved={"village":state(first),"alternate":state(second),"duplicate":state(first)}
        f=N(continue_game=saved.__getitem__,save_game=saved.__setitem__,
            coordinator=N(topology=N(legacy_warps=edges)))
        other=N(continue_game=saved.__getitem__,move_one_cell=lambda s,*,destination:
                N(resolution=N(moved=True),session=state({q:room,r:exit_pos}[destination])))
        calls=[]
        def plan(facade,s,*,target_floor,limit):
            calls.append((s.player_position,target_floor))
            if s.player_position==first:return None,(),1,"DIRECTED_FRONTIER_EXHAUSTED",{}
            goal,step={11:(room,q),12:(exit_pos,r)}[target_floor]
            return state(goal),(step,),1,"REACHED",{}
        entries={"village":[10,1,1],"duplicate":[10,1,1],"alternate":[10,8,1]}
        def run(**kw):
            return verify_directed_frontier(f,other,[],{10},lambda f,s:s.player_position,
                    lambda *a:None,max_retries=0,entry_saves=entries,planner=plan,**kw)
        result=run()
        self.assertEqual(calls,[(first,11),(second,11),(room,12)])
        self.assertEqual(result["verified_floor_ids"],[10,11,12])
        self.assertEqual(result["newly_verified_floor_ids"],[11,12])
        self.assertFalse(result["complete_world_verified"])
        calls.clear()
        retry=run(previous_directed=result["attempts"][:1],max_followups=1)
        self.assertEqual(calls,[(second,11)])
        self.assertEqual(retry["verified_floor_ids"],[10,11])

    def test_retained_entry_saves_fail_closed_on_missing_or_changed_evidence(self):
        from types import SimpleNamespace as N
        from tools.stoneage_singleplayer_domain import MapPosition as P
        from tools.stoneage_map_world_real_start_smoke import verify_directed_frontier
        saved=N(player_position=P(10,1,1))
        f=N(continue_game=lambda key:saved)
        other=N(continue_game=lambda key:saved)
        def run(floors=(10,),position=(10,1,1),inspect=lambda f,s:s.player_position):
            return verify_directed_frontier(f,other,[],floors,inspect,lambda *a:None,
                    entry_saves={"entry":list(position)},max_followups=0)
        with self.assertRaisesRegex(ValueError,"lacks verified origin"):
            run(floors=(10,11))
        with self.assertRaisesRegex(ValueError,"entry origin save drift"):
            run(position=(10,2,1))
        with self.assertRaisesRegex(ValueError,"entry origin independent payload differs"):
            run(inspect=lambda facade,s:facade is f)
        other.continue_game=lambda key:N(player_position=P(10,1,1),changed=True)
        with self.assertRaisesRegex(ValueError,"entry origin save drift"):
            run()

class ExpandedCoverageTest(unittest.TestCase):
    def test_exact_DAT_pin_and_remaining_alias_partition(self):
        from types import SimpleNamespace as N
        from tools.stoneage_map_world_real_start_smoke import expanded_image_coverage
        from tools.stoneage_recovered25_region_payload import CLIENT_DAT_THREE_PLANE,EVENT_PLANE_PRESENT
        ids={1:"a"*64,2:"b"*64,3:"c"*64}
        topo=N(maps={f:N(width=1,height=1,provenance=N(payload_sha256=d)) for f,d in ids.items()})
        provider=N(_full_payload=lambda f:(1,1,(101,),(0,),(0,),ids[f],CLIENT_DAT_THREE_PLANE,EVENT_PLANE_PRESENT))
        stack=N(region_provider=provider,world_adapter=N(topology=topo))
        gaps=[dict(floor_id=f,source_kind=CLIENT_DAT_THREE_PLANE,client_crosswalk_required=f!=3,
                   missing_image_aliases=[] if f!=3 else [102]) for f in ids]
        report=expanded_image_coverage(stack,dict(visual_gap_details=gaps,image_key_ready_floor_ids=[]),
                                      dict(records=[dict(alias=102,status="ABSENT")]),
                                      {"1.dat":(14,ids[1]),"2.dat":(14,"x"*64),"3.dat":(14,ids[3])})
        self.assertEqual(report["source_candidate_complete_floor_ids"],[1])
        self.assertEqual(report["remaining_floor_ids"],[2,3])
        self.assertEqual(report["crosswalk_only_exact_matches"],1)
        self.assertFalse(report["actual_full_floor_pixels_verified"])

if __name__=="__main__":unittest.main()
