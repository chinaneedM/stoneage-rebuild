"""Actual movement toward two verified priority dialogue ingresses.

Does not install or dispatch new interactions. No state/position injection.
A failed bounded search is not an impossibility certificate.
"""
from __future__ import annotations
import argparse
from collections import deque
from heapq import heappop,heappush
from itertools import count
import json
from pathlib import Path
import tempfile
from tools.stoneage_map_world_start import make_facade
from tools.stoneage_map_world_real_start_smoke import search_outbound,STEPS,position_row
from tools.stoneage_map_world_priority_warpman import audit
from tools.stoneage_singleplayer_domain import MapPosition

def require(ok,why):
    if not ok:raise ValueError(why)

def floor_route(topology,start,target):
    adjacency={}
    for e in topology.legacy_warps:
        if e.active and e.time_token is None:
            adjacency.setdefault(e.source.floor_id,set()).add(e.destination.floor_id)
    queue=deque([(start,())]);seen={start}
    while queue:
        floor,path=queue.popleft()
        if floor==target:return path
        for dest in sorted(adjacency.get(floor,())):
            if dest not in seen:
                seen.add(dest);queue.append((dest,path+(dest,)))
    return None

def search_approach(facade,start,rect,limit):
    """Find a same-floor cell inside the existing dialogue source rectangle."""
    topology=facade.coordinator.topology
    x1,y1,x2,y2=rect
    origin=start.player_position
    def distance(p):
        return max(x1-p.x,p.x-x2,y1-p.y,p.y-y2,0)
    serial=count();queue=[];seen={origin}
    heappush(queue,(distance(origin),next(serial),start,()))
    expanded=0
    while queue and expanded<limit:
        _,_,current,path=heappop(queue)
        p=current.player_position
        expanded+=1
        if distance(p)==0:return current,path,expanded,"REACHED_SOURCE_RECT"
        for dx,dy in STEPS:
            q=MapPosition(p.floor_id,p.x+dx,p.y+dy)
            if q in seen or not topology.is_valid_position(q) or topology.active_warp_at(q) is not None:
                continue
            step=facade.move_one_cell(current,destination=q)
            if not step.resolution.moved:
                require(step.session.player_position==p,"blocked approach changed position")
                continue
            require(not step.resolution.warp_triggered and step.session.player_position==q,
                    "approach unexpected movement")
            seen.add(q)
            heappush(queue,(len(path)+1+distance(q),next(serial),step.session,path+(q,)))
    return None,(),expanded,"SEARCH_BOUND_REACHED" if queue else "SEARCH_EXHAUSTED"

def replay_save(facade,independent,key,commands,expected,next_key):
    session=independent.continue_game(key)
    for q in commands:
        step=independent.move_one_cell(session,destination=q)
        require(step.resolution.moved,"independent ingress route blocked")
        session=step.session
    require(session==expected,"independent ingress route differs")
    region=facade.read_viewport(expected,radius=1)
    other=independent.read_viewport(session,radius=1)
    require(region==other,"independent ingress payload differs")
    facade.save_game(next_key,expected)
    require(independent.continue_game(next_key)==expected,"independent ingress reopen differs")

def run(a):
    preflight=audit(a.npc_dir,a.setup)
    candidates=[r for r in preflight["rows"] if r.get("ready_for_level_only_gate_replay")]
    require({(r["source_floor"],r["target"][0]) for r in candidates}=={(100,11101),(20604,20605)},
            "priority gate source qualification drift")
    with tempfile.TemporaryDirectory(prefix="stoneage-priority-walk-") as d:
        a.saves=Path(d)
        facade=make_facade(a);independent=make_facade(a)
        topology=facade.coordinator.topology
        starts={}
        for ordinal in range(1,5):
            key=f"priority-birth-{ordinal}"
            state=facade.new_game(ordinal)
            facade.save_game(key,state)
            require(independent.continue_game(key)==state,"birth reopen differs")
            starts[ordinal]=(key,state.player_position.floor_id)
        results=[]
        for candidate in candidates:
            floor=candidate["source_floor"];target=candidate["target"][0]
            routes=[]
            for ordinal,(key,origin) in starts.items():
                path=floor_route(topology,origin,floor)
                if path is not None:routes.append((len(path),ordinal,key,path))
            attempts=[]
            # Two shortest graph plans, each bounded; graph is not physical proof.
            for _,ordinal,key,path in sorted(routes)[:2]:
                if len(path)>12:
                    attempts.append(dict(ordinal=ordinal,graph_plan=list(path),status="FLOOR_HOP_BOUND"))
                    continue
                attempt=dict(ordinal=ordinal,graph_plan=list(path),hops=[],status="NOT_REACHED")
                attempts.append(attempt)
                for i,dest in enumerate(path):
                    state=facade.continue_game(key)
                    reached,commands,expanded,status=search_outbound(facade,state,dest,limit=4096)
                    hop=dict(origin=position_row(state.player_position),target_floor=dest,status=status,
                             expanded=expanded,actual_commands=len(commands))
                    attempt["hops"].append(hop)
                    if reached is None:
                        attempt["status"]=status;break
                    next_key=f"priority-{target}-{ordinal}-hop-{i}"
                    replay_save(facade,independent,key,commands,reached,next_key)
                    key=next_key
                    hop.update(independent_replay_verified=True,independent_disk_reopen_verified=True,
                               payload_verified=True,destination=position_row(reached.player_position))
                else:
                    state=facade.continue_game(key)
                    require(state.player_position.floor_id==floor,"wrong ingress source floor")
                    reached,commands,expanded,status=search_approach(facade,state,candidate["source_rect"],4096)
                    attempt.update(status=status,source_floor_reached=True,approach_expanded=expanded,
                                   approach_actual_commands=len(commands))
                    if reached is not None:
                        next_key=f"priority-{target}-{ordinal}-approach"
                        replay_save(facade,independent,key,commands,reached,next_key)
                        attempt.update(source_position=position_row(reached.player_position),
                                       approach_independent_replay_verified=True,
                                       approach_independent_disk_reopen_verified=True)
                        break
            results.append(dict(source_floor=floor,target_floor=target,source_rect=candidate["source_rect"],
                                level_one_source_predicate=candidate["level_one_predicate_only"],attempts=attempts,
                                dialogue_dispatched=False))
        return dict(schema="stoneage.map-world.priority-ingress-walk.r1",rows=results,
                    raw_assets_published=False,new_active_edges=0,synthetic_relocation=False,
                    actual_recovered25_input=True,full_world_verified=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("client-dat-dir","npc-dir","setup","server-map-root","mapset","client-adrn"):
        p.add_argument("--"+name,type=Path,required=True)
    print(json.dumps(run(p.parse_args()),sort_keys=True))
if __name__=="__main__":main()
