"""Batch later-config reciprocal cross-floor reference, never an active graph.

Retain competing routes, intra-floor maze and unproved historical deployment
outside this narrow candidate class. Collision is reconstructed and static.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from tools.stoneage_map_world_inventory_audit import ROOT,require
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_map_world_eden_race_collision import neighbors
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_local_runtime_core import WorldRegionRequest

WARP="STONEAGE-MAP-WORLD-LATER-WARP-CROSSCHECK-CI-20261220.json"
IDENTITY="STONEAGE-MAP-WORLD-LATER-SERVER-IDENTITY-CI-20261220.json"
GUIDE_LINES={953,954,963,964,995,996}

def classify(rows):
    by_origin=defaultdict(list)
    for r in rows:
        by_origin[tuple(r["origin"])].append(r)
    result=[]
    for r in rows:
        a,b=map(tuple,(r["origin"],r["destination"]))
        if a[0]==b[0] or not r["both_endpoints_exact_later_layouts"]:
            continue
        if r["flags"]!=["NONE","NULL","NULL"] or r["original_same_geometry_lines"]:
            continue
        # A sole destination is not enough: duplicate definitions remain held.
        if len(by_origin[a])!=1 or len(by_origin[b])!=1:
            continue
        reverse=by_origin[b][0]
        if (tuple(reverse["destination"])!=a or reverse["flags"]!=r["flags"]
            or not reverse["both_endpoints_exact_later_layouts"]
            or reverse["original_same_geometry_lines"]):
            continue
        require(r["later_reverse_geometry_present"] and reverse["later_reverse_geometry_present"],
                "reverse receipt disagreement")
        result.append(dict(line=r["line"],origin=a,destination=b,reverse_line=reverse["line"],
                           guide_candidate=r["line"] in GUIDE_LINES))
    return sorted(result,key=lambda r:r["line"])

def load():
    warp=json.loads(pinned(ROOT/WARP,"0365b5dc6bcae1e2998a3e302686866c8f4c2dfa"))
    identity=json.loads(pinned(ROOT/IDENTITY,"d6906e2c2393ce86a4be4b5c570c31e2f0f3419d"))
    rows=[dict(zip(warp["row_columns"],r)) for r in warp["rows"]]
    require(len(rows)==505,"source scope")
    records=classify(rows)
    points={p for r in records for p in (r["origin"],r["destination"])}
    floors={p[0] for p in points}
    pairs={tuple(sorted((r["origin"][0],r["destination"][0]))) for r in records}
    exact={r["floor"]:r for r in identity["result"]["rows"]
           if r["later_name_status"]=="EXACT_LAYOUT_ENCODING_UNVERIFIED"}
    require(len(records)==len(points)==46 and len(floors)==15 and len(pairs)==10
            and floors<=set(exact),"reciprocal scope drift")
    require({r["line"] for r in records if r["guide_candidate"]}==GUIDE_LINES,"guide subset")
    cells={p:warp["dat_points"][",".join(map(str,p))] for p in points}
    require(all(c["status"]=="IN_DAT" and c["event"]==49155 and
                c["dat_sha256"]==exact[p[0]]["dat_sha256"] for p,c in cells.items()),"source cell identity")
    return records,cells

def inspect(stack):
    records,cells=load()
    topology=stack.world_adapter.topology
    require(len(topology.maps)==1067,"isolated floor count")
    points=[]
    for p,prior in sorted(cells.items()):
        f,x,y=p
        m=topology.maps[f]
        require([m.width,m.height]==prior["geometry"],"source geometry")
        pos=MapPosition(*p)
        payload=stack.region_provider.materialize_region(WorldRegionRequest(
            floor_id=f,x1=x,y1=y,x2=x,y2=y,world_profile="recovered25")).payload
        require(payload.event_ids is not None and payload.event_ids[0]==prior["event"],"event source")
        require(topology.active_warp_at(pos) is None,"unexpected active edge")
        steps=[]
        for nx,ny in neighbors(x,y,m.width,m.height):
            q=MapPosition(f,nx,ny)
            i=stack.collision_router.routed_step_verdict(origin=q,destination=pos).decision
            o=stack.collision_router.routed_step_verdict(origin=pos,destination=q).decision
            steps.append(dict(neighbor=[nx,ny],inward=bool(i.allowed),outward=bool(o.allowed)))
        points.append(dict(point=p,steps=steps,inward=sum(s["inward"] for s in steps),
                           outward=sum(s["outward"] for s in steps)))
    usable={tuple(p["point"]) for p in points if p["inward"] and p["outward"]}
    pairs=[r for r in records if r["line"]<r["reverse_line"]]
    qualified=[r["line"] for r in pairs if r["origin"] in usable and r["destination"] in usable]
    return dict(schema="stoneage.map-world.exact-reciprocal-batch.r1",records=records,points=points,
                reciprocal_pairs=len(pairs),floor_pairs=10,floor_count=15,
                static_both_endpoints_usable_pairs=qualified,
                static_reconstructed_collision_only=True,original_deployment_verified=False,
                new_active_edges=0,actual_arrivals=[],save_created=False)

def run(bundle,client,npc,server,setup,mapset,adrn):
    result=stack_run(bundle,client,npc,server,setup,mapset,adrn,include_five=True,
        include_server=True,include_residual_server=True,include_residual_client=True,
        owner_direct=True,inspect_stack=inspect)
    return result["runtime_viewport"]

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn),sort_keys=True))
