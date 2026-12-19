"""Verify the entire original 10301–10308 dungeon component independently.

All 34 sources have exact original CREATE byte-window evidence. Assess
portal-to-portal directed static approach reachability within each actual
server layout. Do not create an artificial entry, event plane, player save,
new active Warp or claim a native movement replay.
"""
import argparse
from collections import defaultdict, deque
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_map_world_1067_warp_census import inspect as classic_census
from tools.stoneage_map_world_1067_warpman_census import inspect as dialogue_census
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_local_runtime_core import WorldRegionRequest
from tools.stoneage_singleplayer_domain import MapPosition

ROOT=Path(__file__).resolve().parents[1]
FLOORS=frozenset(range(10301,10309))
RECEIPT="research/recovered/STONEAGE-INTEGRATION95-DUNGEON00-147-ORIGINAL-WARP-AND-PRIOR-DAT-R1.json"
RECEIPT_BLOB="285857ec36ffe7cdadec5f6093a861ed0e5be05a"
CREATE="genout/dungeon00.create"
CREATE_SHA="1b3d189ea8ae5e42de4321efce19d3fb9517f0b25b6130ff0cb73761cd62514b"
STEPS=((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1))


def portal_distances(w,h,start,portals,allowed):
    """Do not continue through another portal. Start is a landing anchor."""
    require(start in portals and all(0<=x<w and 0<=y<h for x,y in portals),
            "portal bounds")
    seen={start:0}
    queue=deque([start])
    hits={}
    while queue:
        p=queue.popleft()
        for dx,dy in STEPS:
            q=p[0]+dx,p[1]+dy
            if not (0<=q[0]<w and 0<=q[1]<h) or q in seen or not allowed(p,q):
                continue
            seen[q]=seen[p]+1
            if q in portals:
                hits[q]=seen[q]
            else:
                queue.append(q)
    return hits


def original_rows(npc):
    evidence=json.loads(pinned(ROOT/RECEIPT,RECEIPT_BLOB))
    raw=(npc/CREATE).read_bytes()
    require(len(raw)==17289 and sha256(raw).hexdigest()==CREATE_SHA,"original dungeon00 CREATE identity")
    rows=evidence["original_warp_raw_source_rows_numeric_only"]
    require(len(rows)==147,"dungeon00 source block extent")
    for r in rows:
        a,b=r["source_byte_window"]
        require(0<=a<b<=len(raw) and sha256(raw[a:b]).hexdigest()==r["original_block_SHA256"],
                "original CREATE block identity")
    selected=[r for r in rows if r["source_floor"] in FLOORS or r["target_floor"] in FLOORS]
    require(len(selected)==34 and all(r["source_floor"] in FLOORS and r["target_floor"] in FLOORS
            and r["strict_reciprocal_candidate"] for r in selected),"component scope")
    result={(r["source_floor"],*r["source_xy"]):(r["target_floor"],*r["target_xy"]) for r in selected}
    require(len(result)==34 and all(result.get(t)==s for s,t in result.items()),"exact reciprocal coordinates")
    return result


def inspect(stack,npc):
    source=original_rows(npc)
    classic=classic_census(stack,npc)
    dialogue=dialogue_census(stack,npc)
    incident=[r for r in classic["rows"] if r["source"][0] in FLOORS or r["destination"][0] in FLOORS]
    require(len(incident)==34 and all(r["status"]=="ORDINARY_GEOMETRY_CANDIDATE"
            and r["static_allowed_approaches"]>0 and not r["timed"]
            and r["origin_cell"]["event_plane_absent"] and r["landing_cell"]["event_plane_absent"]
            for r in incident),"full classic census evidence")
    require({tuple(r["source"][:3]):tuple(r["destination"]) for r in incident}==source,
            "independent original numeric geometry disagreement")
    require(not any(r["source_floor"] in FLOORS or r["target"][0] in FLOORS for r in dialogue["rows"]),
            "unexpected WarpMan component route")
    topology=stack.world_adapter.topology
    require(FLOORS<=topology.maps.keys() and not any(e.source.floor_id in FLOORS or e.destination.floor_id in FLOORS
            for e in topology.legacy_warps),"component already has active edge")
    byfloor=defaultdict(set)
    for f,x,y in source:
        byfloor[f].add((x,y))
    out=[]
    for f,points in sorted(byfloor.items()):
        m=topology.maps[f]
        require(m.width*m.height<=65536,"bounded component diagnostic")
        region=stack.region_provider.materialize_region(WorldRegionRequest(floor_id=f,
            x1=0,y1=0,x2=m.width-1,y2=m.height-1,world_profile="recovered25")).payload
        require(region.source_kind=="SERVER_LS2MAP_TWO_PLANE" and region.event_ids is None,
                "original separate server payload")
        cache={}
        def allowed(p,q):
            k=p,q
            if k not in cache:
                cache[k]=stack.collision_router.routed_step_verdict(
                    origin=MapPosition(f,*p),destination=MapPosition(f,*q)).decision.allowed
            return cache[k]
        relations=[]
        for p in sorted(points):
            hits=portal_distances(m.width,m.height,p,points,allowed)
            for q in sorted(points-{p}):
                relations.append(dict(landing=list(p),exit=list(q),static_steps=hits.get(q),
                                      static_approach= q in hits))
        out.append(dict(floor=f,geometry=[m.width,m.height],original_payload_sha256=region.payload_sha256,
                        source_kind=region.source_kind,portal_count=len(points),relations=relations,
                        directed_step_verdicts=len(cache)))
    all_relations=[r for row in out for r in row["relations"]]
    return dict(schema="stoneage.map-world.dungeon103-component.r1",floor_ids=sorted(FLOORS),
        original_CREATE_sha256=CREATE_SHA,all_147_source_windows_verified=True,
        original_directed_records=len(source),strict_reciprocal_pairs=len(source)//2,
        classic_outside_incident_records=0,warpman_incident_records=0,
        local_directed_portal_relations=len(all_relations),
        local_static_approaches=sum(r["static_approach"] for r in all_relations),rows=out,
        ordinary_external_ingress_verified=False,all_event_planes_separate=True,
        static_only=True,new_active_edges=0,actual_arrivals=[],production_topology_changed=False)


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
