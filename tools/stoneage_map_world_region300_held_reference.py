"""Actual movement for held regional floors using source-pinned gate references.

No overlap precedence, native event interpreter or authentic event history is
asserted. Never step on the fourteen held control coordinates. An ordinary
reciprocal portal may land on its exact overlapping source; leave it without
re-triggering. All moves use independent game facades and temporary saves.
"""
import argparse
from collections import deque
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_original_117_fee_probe import source
from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA, hash_file
from tools.stoneage_map_world_region300_birth_walk import (
    baseline, gate_points, configuration, Journey, ENTRY, EXIT, SHARED, BLOCKED,
    load_initial_stone,
)
from tools.stoneage_map_world_preserved_corridors import adjacent, commands, replay, save
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_map_world_real_start_smoke import position_row
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_persistence import encode_persistent_state

SPECS={
    (300,118,171):((300,120,171),tuple(range(30701,30704))),
    (300,182,162):((30307,10,6),tuple(range(30301,30308))),
    (300,247,222):((30301,23,37),tuple(range(30301,30308))),
    (31705,25,8):((31706,37,75),(31706,)),
}


def eligible(site,level,ended,active):
    require(site in SPECS and type(level) is int,"unqualified condition fixture")
    if site==(300,118,171):
        return level>79 and 4 in ended
    if site[0]==300:
        return level>64 and 4 in ended
    return 28 in ended and (31 in active or 31 in ended)


def reference(facade,state,site,*,facing,confirmed,level,ended,active):
    p=state.player_position
    f,x,y=site
    delta=(x-p.x,y-p.y)
    if p.floor_id!=f or sum(map(abs,delta))!=1 or delta!=facing:
        return state,"POSITION_OR_FACING_REQUIRED"
    if confirmed is not True:
        return state,"CONFIRMATION_REQUIRED"
    if not eligible(site,level,ended,active):
        return state,"CONDITION_NOT_MET"
    result=replace(state,player_position=MapPosition(*SPECS[site][0]))
    facade.read_viewport(result,radius=1)
    return result,"REFERENCE_COMPLETE"


def find(graph,start,region,forbidden,allowed,goal,*,limit=250000):
    if goal(start):
        return (),start,0,"REACHED"
    parents={start:None}
    todo=deque([start])
    expanded=0
    while todo and expanded<limit:
        p=todo.popleft()
        expanded+=1
        if p==EXIT:
            continue
        for cmd in adjacent(graph,p):
            if cmd in forbidden or cmd==BLOCKED:
                continue
            e=graph.active_warp_at(cmd)
            if e is not None and (not e.active or e.time_token is not None):
                continue
            q=e.destination if e else cmd
            if q in forbidden:
                # Only the two documented reciprocal ordinary overlap returns.
                reverse=graph.active_warp_at(q)
                if not (q in SHARED and e is not None and reverse is not None
                        and reverse.active and reverse.time_token is None and reverse.destination==cmd):
                    continue
            if q in parents or (q.floor_id not in region and q!=EXIT) or not allowed(p,cmd):
                continue
            if goal(q):
                return commands(parents,p,cmd),q,expanded,"REACHED"
            parents[q]=(p,cmd)
            todo.append(q)
    return (),None,expanded,"LIMIT" if todo else "EXHAUSTED"


def inspect(a, *, inspect_frontier=None):
    require(a.bundle.stat().st_size==361255180 and hash_file(a.bundle)==CARRIER_SHA,"carrier identity")
    rows={r["point"]:r for r in source(a.npc)}
    require(all(rows[p]["target"]==v[0] and rows[p]["money"]==-1 for p,v in SPECS.items()),
            "exact gate source mismatch")
    base,region,_=baseline()
    gates=gate_points(a.npc,base,region)
    require(all(MapPosition(*p) in gates for p in SPECS),"regional gate scope")
    with TemporaryDirectory(prefix="region-held-") as folder:
        args=argparse.Namespace(saves=Path(folder),client_dat_dir=a.client,npc_dir=a.npc,
            server_map_root=a.server,setup=a.setup,mapset=a.mapset,client_adrn=a.adrn)
        left,right=configuration(args),configuration(args)
        first,second=left[0],right[0]
        graph=first.coordinator.topology
        journey=Journey(left,right,1,load_initial_stone(a.setup))
        journey.enter()
        start=journey.current
        require(start.player_position==ENTRY and start==journey.replay,"real regional entry")
        snapshot=encode_persistent_state(start.player_state)
        def allowed(p,q):
            return collision(first.coordinator,p,q).allowed
        result=[]
        frontier=None
        for i,(site,(target,scope)) in enumerate(SPECS.items()):
            p=MapPosition(*site)
            goal=lambda q:q.floor_id==p.floor_id and abs(q.x-p.x)+abs(q.y-p.y)==1
            path,standing,expanded,status=find(graph,start.player_position,region,gates,allowed,goal)
            require(status=="REACHED" and path,"verified regional approach missing")
            at=save(first,second,f"held-{i}-approach",replay(first,second,start,path))
            require(at.player_position==standing,"approach drift")
            facing=(p.x-standing.x,p.y-standing.y)
            for level,ended,active in ((1,frozenset(),frozenset()),(80,frozenset(),frozenset()),
                                      (64,frozenset({4}),frozenset()),(80,frozenset({28}),frozenset())):
                actual,reason=reference(first,at,site,facing=facing,confirmed=True,
                                        level=level,ended=ended,active=active)
                require((reason=="REFERENCE_COMPLETE")==eligible(site,level,ended,active)
                        and actual.player_state==at.player_state and actual.world_flags==at.world_flags,
                        "condition control drift")
            fixtures=dict(level=80,ended=frozenset({4,28}),active=frozenset({31}))
            require(reference(first,at,site,facing=(-facing[0],-facing[1]),confirmed=True,**fixtures)[0]==at
                    and reference(first,at,site,facing=facing,confirmed=False,**fixtures)[0]==at,
                    "refused reference changed state")
            landed,reason=reference(first,at,site,facing=facing,confirmed=True,**fixtures)
            require((landed,reason)==reference(second,at,site,facing=facing,confirmed=True,**fixtures)
                    and reason=="REFERENCE_COMPLETE" and landed.player_position==MapPosition(*target),
                    "independent reference landing")
            current=save(first,second,f"held-{i}-landing",landed)
            pending=set(scope)-{current.player_position.floor_id}
            touched={current.player_position.floor_id}&set(scope)
            legs=[]
            while pending:
                route,end,count,state=find(graph,current.player_position,region,gates,allowed,
                                          lambda q:q.floor_id in pending)
                if state!="REACHED":
                    break
                current=save(first,second,f"held-{i}-floor-{end.floor_id}",replay(first,second,current,route))
                require(current.player_position==end,"regional leg mismatch")
                pending.remove(end.floor_id);touched.add(end.floor_id)
                legs.append(dict(floor=end.floor_id,commands=len(route),expanded=count))
            route,end,count,state=find(graph,current.player_position,region,gates,allowed,lambda q:q==EXIT)
            if inspect_frontier is not None and site==(300,118,171):
                frontier=inspect_frontier(first,second,current,region,gates,a.npc)
            if state=="REACHED":
                current=save(first,second,f"held-{i}-return",replay(first,second,current,route))
                require(current.player_position==EXIT,"regional return drift")
            require(encode_persistent_state(current.player_state)==snapshot and current.world_flags==start.world_flags,
                    "regional fixture changed persistent state")
            result.append(dict(site=list(site),source_sha256=rows[site]["source_sha256"],
                approach_commands=len(path),approach_expanded=expanded,standing=position_row(standing),
                fixture_target=list(target),reached=sorted(touched),held=sorted(pending),legs=legs,
                return_status=state,return_commands=len(route),return_expanded=count))
        report=dict(schema="stoneage.map-world.region300-held-reference.r1",rows=result,
            covered=sorted({f for r in result for f in r["reached"]}),
            actual_birth_entry=True,explicit_condition_fixtures=True,
            native_overlap_precedence_verified=False,authentic_event_progress_verified=False,
            native_full_transaction_verified=False,new_active_edges=0,production_topology_changed=False,
            temporary_saves_only=True)
        if inspect_frontier is not None:
            return report,frontier
        return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(inspect(p.parse_args()),sort_keys=True))
