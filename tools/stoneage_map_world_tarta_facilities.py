"""Tarta batch guide corroboration and isolated reconstructed collision.

No new active topology, no player teleport, no NPC or task activation.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
from tools.stoneage_map_world_inventory_audit import ROOT,require
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_map_world_eden_race_collision import neighbors
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_local_runtime_core import WorldRegionRequest

GUIDE="https://news.17173.com/z/stoneage/renwu/sa30_06.htm"
FACILITIES=(
    ("宠物店",963,964,(7111,9,25),(7121,4,9)),
    ("武器店",953,954,(7105,17,13),(7117,0,12)),
    ("战士团",995,996,(7105,26,26),(7129,0,19)),
)
WARP="STONEAGE-MAP-WORLD-LATER-WARP-CROSSCHECK-CI-20261220.json"
IDENTITY="STONEAGE-MAP-WORLD-LATER-SERVER-IDENTITY-CI-20261220.json"

def metadata(warp,identity):
    rows=[dict(zip(warp["row_columns"],r)) for r in warp["rows"]]
    require(len(rows)==505,"warp scope")
    tarta=[r for r in rows if any(7100<=p[0]<=7199 for p in (r["origin"],r["destination"]))]
    pairs={tuple(sorted((r["origin"][0],r["destination"][0]))) for r in tarta}
    require(len(tarta)==106 and len(pairs)==28,"regional scope")
    require(sum(r["later_reverse_geometry_present"] for r in tarta)==100
            and sum(r["both_endpoints_exact_later_layouts"] for r in tarta)==26,"regional scope drift")
    by_line={r["line"]:r for r in tarta}
    by_floor={r["floor"]:r for r in identity["result"]["rows"]}
    out=[]
    for name,in_id,out_id,a,b in FACILITIES:
        for line,s,t in ((in_id,a,b),(out_id,b,a)):
            r=by_line[line]
            require(r["origin"]==list(s) and r["destination"]==list(t)
                    and r["flags"]==["NONE","NULL","NULL"]
                    and r["both_endpoints_exact_later_layouts"] and r["later_reverse_geometry_present"]
                    and not r["original_same_geometry_lines"],"exact later directed config")
        for f in (a[0],b[0]):
            require(by_floor[f]["later_name_status"]=="EXACT_LAYOUT_ENCODING_UNVERIFIED","layout source")
        out.append(dict(facility=name,guide_origin=a,later_landing=b,lines=[in_id,out_id],
                        source_url=GUIDE,source_date_role="VERSION_3_0_SECTION_UNDATED",
                        historical_directed_edge_proven=False))
    # Restaurant guide staircase is not a reproduced forward source record.
    restaurant=[r for r in tarta if r["origin"]==[7129,33,28] and r["destination"][0]==7130]
    require(not restaurant,"unexpected restaurant source")
    return dict(regional_records=len(tarta),regional_pairs=len(pairs),
                regional_reverse_records=100,regional_both_exact_records=26,
                facilities=out,restaurant_guide_origin=[7129,33,28],
                restaurant_exact_forward_config=False)

def load():
    return metadata(json.loads(pinned(ROOT/WARP,"0365b5dc6bcae1e2998a3e302686866c8f4c2dfa")),
                   json.loads(pinned(ROOT/IDENTITY,"d6906e2c2393ce86a4be4b5c570c31e2f0f3419d")))

def inspect(stack):
    result=load()
    topology=stack.world_adapter.topology
    require(len(topology.maps)==1067,"isolated stack extent")
    points=[]
    for f,x,y in sorted({p for row in FACILITIES for p in row[3:]}):
        m=topology.maps[f]
        p=MapPosition(f,x,y)
        payload=stack.region_provider.materialize_region(WorldRegionRequest(
            floor_id=f,x1=x,y1=y,x2=x,y2=y,world_profile="recovered25")).payload
        require(payload.event_ids is not None,"original DAT event plane")
        require(topology.active_warp_at(p) is None,"unexpected active warp")
        steps=[]
        for nx,ny in neighbors(x,y,m.width,m.height):
            q=MapPosition(f,nx,ny)
            inward=stack.collision_router.routed_step_verdict(origin=q,destination=p).decision
            outward=stack.collision_router.routed_step_verdict(origin=p,destination=q).decision
            steps.append(dict(neighbor=[nx,ny],inward_allowed=bool(inward.allowed),outward_allowed=bool(outward.allowed)))
        points.append(dict(point=[f,x,y],event=payload.event_ids[0],steps=steps,
                           inward=sum(s["inward_allowed"] for s in steps),
                           outward=sum(s["outward_allowed"] for s in steps)))
    return dict(schema="stoneage.map-world.tarta-facilities.r1",**result,points=points,
                isolated_floor_count=1067,static_reconstructed_collision_only=True,
                historical_native_collision_verified=False,official_deployment_verified=False,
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
