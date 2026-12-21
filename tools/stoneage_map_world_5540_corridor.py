"""Reconstruct the 13 original 5540/5570–5575 internal portal directions.

Use saved local witnesses, never introduce the previously held 117/817
connections. Search positive movement approaches with the actual collision
router, replay every discovered internal transition independently, and
report whether the closed component admits a continuous itinerary.
No external ingress or native original server claim.
"""
import argparse
from collections import deque
import json
from pathlib import Path

from tools.stoneage_map_world_inventory_audit import ROOT,require
from tools.stoneage_map_world_table_only_replay import run
from tools.stoneage_map_world_103_corridor_replay import chain
from tools.stoneage_map_world_preserved_corridors import ordinary_routes,replay,save
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_singleplayer_domain import MapPosition

RECEIPT=ROOT/"STONEAGE-MAP-WORLD-TABLE-ONLY-REPLAY-CI-20261221.json"
LINES=set(range(401,414))
FLOORS={5540,*range(5570,5576)}


def continuation(args,base,independent,first,second,rows):
    graph=first.coordinator.topology
    chosen={r["line"]:r for r in rows if r["line"] in LINES}
    require(set(chosen)==LINES and all(r["landing_verified"] for r in chosen.values()),"accepted scope")
    sources={MapPosition(*r["origin"]):n for n,r in chosen.items()}
    arrivals={}
    for n,r in chosen.items():
        slot=f"table-arrival-{n}-0"
        state=first.continue_game(slot)
        require(state==second.continue_game(slot) and state.player_position==MapPosition(*r["destination"]),
                "saved arrival drift")
        arrivals[n]=state
    routes={}
    for n,state in arrivals.items():
        m=graph.maps[state.player_position.floor_id]
        paths=ordinary_routes(graph,state.player_position,
            lambda p,q: collision(first.coordinator,p,q).allowed,limit=m.width*m.height+1)
        routes[n]={sources[p]:path for p,path in paths.items() if p in sources}
        for nxt,path in routes[n].items():
            require(replay(first,second,state,path)==arrivals[nxt],"actual continuation drift")
    # A directed graph with multiple components must not be reported as one
    # continuous walk. Start with the first exact entry and cover what is reachable.
    start=401;cursor=start;state=arrivals[start];visited={start};moves=0;steps=[]
    while LINES-visited:
        seq=chain(routes,cursor,LINES-visited)
        if seq is None:
            break
        for nxt in seq:
            path=routes[cursor][nxt]
            state=save(first,second,f"5540-itinerary-{len(steps)}",replay(first,second,state,path))
            require(state==arrivals[nxt],"continuous checkpoint drift")
            steps.append(nxt);visited.add(nxt);moves+=len(path);cursor=nxt
    back=chain(routes,cursor,{start})
    if back is not None:
        for nxt in back:
            path=routes[cursor][nxt]
            state=save(first,second,f"5540-return-{len(steps)}",replay(first,second,state,path))
            require(state==arrivals[nxt],"return checkpoint drift")
            steps.append(nxt);moves+=len(path);cursor=nxt
        require(state==arrivals[start],"return origin drift")
    return dict(verified_local_directions=len(chosen),onward_transitions=sum(map(len,routes.values())),
        route_rows=[dict(line=n,next_steps=[[k,len(p)] for k,p in sorted(r.items())]) for n,r in sorted(routes.items())],
        continuous_directions=sorted(visited),continuous_floors=sorted({chosen[n]["destination"][0] for n in visited}),
        continuous_commands=moves,continuous_steps=steps,returned_to_seed_landing=back is not None,
        unvisited_directions=sorted(LINES-visited),synthetic_initial_placement=True,
        legitimate_ingress_verified=False)


def inspect(a):
    prior=json.loads(RECEIPT.read_bytes())
    require(prior["head"]=="1fe8cd6f77ef71ff1aa4c96dfcb863251d57a92d"
            and prior["job_id"]==156549695320,"accepted local replay identity")
    report,extra=run(a,inspect_continuation=continuation)
    require(json.loads(json.dumps(report))==prior["result"],"accepted replay drift")
    return dict(schema="stoneage.map-world.5540-corridor.r1",accepted_replay_equal=True,
                new_active_edges=0,production_topology_changed=False,temporary_saves_only=True,**extra)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(inspect(p.parse_args()),sort_keys=True))
