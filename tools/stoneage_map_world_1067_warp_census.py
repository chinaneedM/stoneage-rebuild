"""Read-only original classic Warp census over all 1067 candidate layouts.

Reparse actual preserved CREATE/template inputs, not an optimistic graph.
A rectangle, time condition, competing source, unresolved server copy or
unknown endpoint is not an ordinary admitted edge. Candidate-local placement
IDs depend on the scan scope and are not historical placement identifiers.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_missing_floor_audit import pinned, closure
from tools.stoneage_versioned_world_geometry_probe import _parse_create_geometry
from tools.stoneage_ordered_runtime_world_topology import load_ordered_materializable_runtime_topology
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_local_runtime_core import WorldRegionRequest

ROOT=Path(__file__).resolve().parents[1]
GEOMETRY=ROOT/"research/recovered/STONEAGE-25-MATERIALIZABLE-WORLD-WARP-GEOMETRY-R1.txt"
GEOMETRY_BLOB="41d900714e2b302e4563ed7399fa7b20d7ad9a7b"


def point(p):
    return (p.floor_id,p.x,p.y)


def signature(row):
    return (row.source_floor,*row.source_rect,row.destination_floor,
            row.destination_x,row.destination_y,bool(row.conditional_time))


def classify(rows,sizes,base,existing):
    added=set(sizes)-base
    source_rows=defaultdict(list)
    for r in rows:
        source_rows[r.source_floor].append(r)
    records=[]
    for row in rows:
        a,x,y,x2,y2,b,u,v,timed=signature(row)
        if a not in added and b not in added:
            continue
        competing=[r for r in source_rows[a] if r.source_rect[0]<=x<=r.source_rect[2]
                   and r.source_rect[1]<=y<=r.source_rect[3]]
        same={signature(r) for r in competing}
        if b not in sizes:
            status="ENDPOINT_OUTSIDE_1067"
        elif not(0<=x<=x2<sizes[a][0] and 0<=y<=y2<sizes[a][1]
                 and 0<=u<sizes[b][0] and 0<=v<sizes[b][1]):
            status="OUT_OF_BOUNDS"
        elif a==b:
            status="SAME_FLOOR_REFERENCE"
        elif 130 in (a,b):
            status="UNRESOLVED_SERVER_VARIANT"
        elif timed:
            status="TIMED_WARP_HELD"
        elif (x,y)!=(x2,y2):
            status="RECTANGLE_WARP_HELD"
        elif (a,x,y) in existing:
            status="EXISTING_ACTIVE_SOURCE_HELD"
        elif len(same)!=1:
            status="COMPETING_SOURCE_HELD"
        else:
            status="ORDINARY_GEOMETRY_CANDIDATE"
        records.append(dict(source=[a,x,y,x2,y2],destination=[b,u,v],
                            timed=timed,status=status,scan_placement=row.placement_id,
                            competing_signatures=len(same)))
    return records


def inspect(stack,npc):
    pinned(GEOMETRY,GEOMETRY_BLOB)
    previous=load_ordered_materializable_runtime_topology()
    base=set(previous.topology.maps)
    topology=stack.world_adapter.topology
    sizes={f:(m.width,m.height) for f,m in topology.maps.items()}
    added=set(sizes)-base
    require(len(base)==826 and len(sizes)==1067 and len(added)==241 and 147 not in sizes,
            "candidate topology extent")
    require(topology.legacy_warps==previous.topology.legacy_warps,"existing topology altered")
    _,raw=_parse_create_geometry(npc,set(sizes))
    actual={signature(r) for r in raw}
    quarantined={(r.source_floor,*r.source_rect,*point(r.destination),r.conditional_time)
                 for r in previous.base.quarantined_warps}
    require(len(quarantined)==8 and quarantined<=actual,"old quarantined evidence not reproduced")
    existing={point(r.source) for r in topology.legacy_warps if r.active}
    records=classify(raw,sizes,base,existing)
    counts=Counter(r["status"] for r in records)
    graph=defaultdict(set)
    for e in topology.legacy_warps:
        if e.active and e.time_token is None:
            graph[e.source.floor_id].add(e.destination.floor_id)
    candidate_pairs=set()
    for r in records:
        if r["status"]!="ORDINARY_GEOMETRY_CANDIDATE":
            continue
        a,x,y,_,_=r["source"];b,u,v=r["destination"]
        origin=MapPosition(a,x,y);landing=MapPosition(b,u,v)
        def cell(p):
            payload=stack.region_provider.materialize_region(WorldRegionRequest(
                floor_id=p.floor_id,x1=p.x,y1=p.y,x2=p.x,y2=p.y,world_profile="recovered25")).payload
            return dict(source_kind=payload.source_kind,event_plane_absent=payload.event_ids is None,
                        event_low=None if payload.event_ids is None else payload.event_ids[0]&0xfff)
        r["origin_cell"]=cell(origin);r["landing_cell"]=cell(landing)
        approaches=0
        w,h=sizes[a]
        for dx,dy in ((1,0),(0,1),(-1,0),(0,-1),(1,1),(-1,1),(-1,-1),(1,-1)):
            nx,ny=x+dx,y+dy
            if 0<=nx<w and 0<=ny<h:
                decision=stack.collision_router.routed_step_verdict(
                    origin=MapPosition(a,nx,ny),destination=origin).decision
                approaches+=int(decision.allowed)
        r["static_allowed_approaches"]=approaches
        if approaches:
            candidate_pairs.add((a,b))
    for a,b in candidate_pairs:
        graph[a].add(b)
    reachable=closure(graph,base)
    return dict(schema="stoneage.map-world.1067-classic-warp-census.r1",
                base_count=len(base),candidate_count=len(sizes),added_count=len(added),
                raw_classic_warp_records=len(raw),expansion_related_records=len(records),
                old_quarantined_records_reproduced=len(quarantined),status_counts=dict(counts),
                ordinary_static_approach_pairs=sorted(candidate_pairs),
                added_ids_on_optimistic_classic_paths=sorted(reachable&added),
                rows=records,conditional_dialogue_evaluated=False,static_only=True,
                new_active_edges=0,actual_arrivals=[],production_topology_changed=False)


def run(bundle,client,npc,server,setup,mapset,adrn):
    result=stack_run(bundle,client,npc,server,setup,mapset,adrn,include_five=True,
        include_server=True,include_residual_server=True,include_residual_client=True,
        owner_direct=True,inspect_stack=lambda stack:inspect(stack,npc))
    return result["runtime_viewport"]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn),sort_keys=True))
