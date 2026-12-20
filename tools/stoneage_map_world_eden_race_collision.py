"""Inspect candidate collision in the existing isolated 1067-floor stack.

Static steps only: no player relocation, warp registration or saves.
"""
import argparse
import json
from pathlib import Path
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_local_runtime_core import WorldRegionRequest

POINTS=((7000,87,134),(7000,87,135),(7005,0,25),(7005,0,26))
DIRECTIONS=((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1))

def neighbors(x,y,w,h):
    return [(x+dx,y+dy) for dx,dy in DIRECTIONS if 0<=x+dx<w and 0<=y+dy<h]

def inspect(stack):
    topology=stack.world_adapter.topology
    require(len(topology.maps)==1067,"isolated scope")
    rows=[]
    for f,x,y in POINTS:
        m=topology.maps[f]
        require((m.width,m.height)==((200,200) if f==7000 else (50,50)),"endpoint geometry")
        p=MapPosition(f,x,y)
        payload=stack.region_provider.materialize_region(WorldRegionRequest(
            floor_id=f,x1=x,y1=y,x2=x,y2=y,world_profile="recovered25")).payload
        require(payload.event_ids is not None and payload.event_ids[0]==49155,"exact original event cell")
        require(topology.active_warp_at(p) is None,"unexpected active warp")
        steps=[]
        for nx,ny in neighbors(x,y,m.width,m.height):
            q=MapPosition(f,nx,ny)
            inward=stack.collision_router.routed_step_verdict(origin=q,destination=p).decision
            outward=stack.collision_router.routed_step_verdict(origin=p,destination=q).decision
            steps.append(dict(neighbor=[nx,ny],inward_allowed=bool(inward.allowed),
                              outward_allowed=bool(outward.allowed)))
        rows.append(dict(point=[f,x,y],event=payload.event_ids[0],steps=steps,
                         inward_count=sum(s["inward_allowed"] for s in steps),
                         outward_count=sum(s["outward_allowed"] for s in steps),
                         active_warp=False))
    return dict(schema="stoneage.map-world.eden-race-collision.r1",rows=rows,
                isolated_floor_count=1067,static_reconstructed_collision_only=True,
                historical_collision_verified=False,native_trigger_verified=False,
                actual_arrivals=[],new_active_edges=0,player_relocated=False,save_created=False)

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
