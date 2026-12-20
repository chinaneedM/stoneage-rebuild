"""Original collision component screen for the three blocked ordinary branches.

Reuse six actual arrival coordinates from the accepted replay receipt, as
static anchors only. Compare ordinary active portal masks with collision-only
reachability, preserving original payload and event-plane values. No synthetic
player, modified collision, active edge or native behavior claim.
"""
import argparse
from collections import deque
import json
from pathlib import Path
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_dungeon103_component import STEPS
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_local_runtime_core import WorldRegionRequest

ROOT=Path(__file__).resolve().parents[1]
RECEIPT=ROOT/"research/recovered/STONEAGE-MAP-WORLD-BLOCKED-ORDINARY-FRONTIER-CI-20261220.json"
GROUPS={811:(800,tuple(range(800,811))),851:(840,tuple(range(840,851))),
        20301:(20302,tuple(range(20302,20310)))}

def component(w,h,start,allowed,stops):
    require(0<=start[0]<w and 0<=start[1]<h,"anchor bounds")
    visited={start:0};queue=deque([start])
    while queue:
        p=queue.popleft()
        for dx,dy in STEPS:
            q=p[0]+dx,p[1]+dy
            if not (0<=q[0]<w and 0<=q[1]<h) or q in visited or not allowed(p,q):continue
            visited[q]=visited[p]+1
            if q not in stops:queue.append(q)
    return visited

def inspect(stack):
    q=json.loads(RECEIPT.read_bytes())
    require(q["job_id"]==155896569085 and q["ordinary_graph_count"]==223
        and len(q["verified_floor_ids"])==193,"actual source receipt")
    missing={v for _,ids in GROUPS.values() for v in ids}
    require(set(q["unverified_ordinary_floor_ids"])==missing and len(missing)==30,"blocked branch coverage")
    topology=stack.world_adapter.topology
    rows=[]
    for f,(target,ids) in sorted(GROUPS.items()):
        m=topology.maps[f];w,h=m.width,m.height
        require(w*h<=262144,"bounded original map")
        raw=stack.region_provider.materialize_region(WorldRegionRequest(f,0,0,w-1,h-1,"recovered25")).payload
        portals={ (e.source.x,e.source.y):e for e in topology.legacy_warps if e.active and e.source.floor_id==f}
        goals={p for p,e in portals.items() if e.time_token is None and e.destination.floor_id==target}
        require(bool(goals),"original ordinary target sources")
        held=set(portals)-goals
        cache={}
        def allowed(a,b):
            k=a,b
            if k not in cache:
                cache[k]=stack.collision_router.routed_step_verdict(origin=MapPosition(f,*a),
                    destination=MapPosition(f,*b)).decision.allowed
            return cache[k]
        def event(p):
            return None if raw.event_ids is None else raw.event_ids[p[1]*w+p[0]]&0xfff
        anchors=[]
        attempts=[a for a in q["attempts"] if a["origin"][0]==f and a["target_floor"]==target]
        require(len(attempts)==2 and all(a["status"]=="DIRECTED_FRONTIER_EXHAUSTED" for a in attempts),
                "actual failed arrival witnesses")
        for a in attempts:
            start=tuple(a["origin"][1:])
            masked=component(w,h,start,allowed,set(portals))
            open_cells=component(w,h,start,allowed,set())
            anchors.append(dict(origin=a["origin"],prior_actual_status=a["status"],
                masked_component_cells=len(masked),collision_only_component_cells=len(open_cells),
                source_paths=[dict(source=list(p),masked_steps=masked.get(p),collision_only_steps=open_cells.get(p),
                    source_event_low=event(p)) for p in sorted(goals)],
                reaches_any_target_without_crossing_portal=bool(goals&masked.keys()),
                reaches_any_target_ignoring_portal_trigger=bool(goals&open_cells.keys())))
        rows.append(dict(source_floor=f,target_floor=target,blocked_group=list(ids),geometry=[w,h],
            original_payload_sha256=raw.payload_sha256,source_kind=raw.source_kind,
            target_portals=[dict(xy=list(p),destination=[portals[p].destination.floor_id,
                portals[p].destination.x,portals[p].destination.y],event_low=event(p)) for p in sorted(goals)],
            other_active_portals=len(held),anchors=anchors,directed_step_verdicts=len(cache)))
    return dict(schema="stoneage.map-world.three-blocked-components.r1",rows=rows,
        prior_actual_ordinary_verified=193,prior_ordinary_graph_count=223,blocked_floor_ids=sorted(missing),
        static_only=True,actual_arrivals=[],new_active_edges=0,collision_changed=False,
        production_topology_changed=False)

def run(bundle,client,npc,server,setup,mapset,adrn):
    from tools.stoneage_map_world_conditional_components import inspect as inspect_held

    def review(stack):
        result = inspect(stack)
        result["held_components"] = inspect_held(stack, npc, component, STEPS)
        return result

    return stack_run(bundle,client,npc,server,setup,mapset,adrn,include_five=True,
        include_server=True,include_residual_server=True,include_residual_client=True,
        owner_direct=True,inspect_stack=review)["runtime_viewport"]

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn),sort_keys=True))
