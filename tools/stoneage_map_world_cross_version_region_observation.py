"""Version-scoped map regions using the existing engine-neutral contract.

Do not attach a new floor to recovered25 by numeric identity alone. The
provider serves explicit observation profiles only; no player birth, save,
warp, or canonical game movement. Source validation stays in the existing
ten-map resource screen. December maps use later graphics references.
"""
import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_cross_version_ten_resource_screen import inspect,PINS,LATER,DEC,sample_centers
from tools.stoneage_local_runtime_core import WorldRegionRequest,MaterializedWorldRegion
from tools.stoneage_recovered25_region_payload import (EngineNeutralMapRegion,CLIENT_DAT_THREE_PLANE,
    EVENT_PLANE_PRESENT)
from tools.stoneage_client_hitmap_core import ClientCollisionProfile,build_client_hit_map
from tools.stoneage_map_world_viewport import placements
from tools.stoneage_scene21_town1000 import render

TW85_PROFILE="tw85-cache-observation-r1"
DEC_PROFILE="dec2003-map-observation-r1"

def profile_for(floor):
    require(floor in LATER|DEC,"unqualified map token")
    return TW85_PROFILE if floor in LATER else DEC_PROFILE

def cut(plane,w,x1,y1,x2,y2):
    return tuple(v for y in range(y1,y2+1) for v in plane[y*w+x1:y*w+x2+1])

class CrossVersionObservationProvider:
    def __init__(self,maps,attrs,*,pins=None):
        self.maps=dict(maps)
        self.pins=PINS if pins is None else pins
        self.hits={}
        for floor,(w,h,planes,visual,collision) in self.maps.items():
            require(floor in self.pins and [w,h]==self.pins[floor][1],"qualified original dimensions")
            require(collision<=attrs.keys(),"unqualified collision attributes")
            self.hits[floor]=build_client_hit_map(width=w,height=h,tile=planes[0],
                parts=planes[1],event=planes[2],profile=ClientCollisionProfile({k:attrs[k] for k in collision}))

    def materialize_region(self,request):
        f=request.floor_id
        require(f in self.maps and request.world_profile==profile_for(f),"explicit map profile required")
        w,h,planes,_,_=self.maps[f]
        x1,y1,x2,y2=request.x1,request.y1,request.x2,request.y2
        require(0<=x1<=x2<w and 0<=y1<=y2<h,"region outside original map")
        p=EngineNeutralMapRegion(f,w,h,x1,y1,x2,y2,*(
            cut(plane,w,x1,y1,x2,y2) for plane in planes),CLIENT_DAT_THREE_PLANE,
            EVENT_PLANE_PRESENT,self.pins[f][0])
        return MaterializedWorldRegion(request,p,dict(source_profile=request.world_profile,
            graphic_source_profile=TW85_PROFILE,original_map_sha256=self.pins[f][0],
            native_collision_verified=False,observation_only=True))

    def reference_step(self,profile,floor,x,y,dx,dy):
        require(floor in self.maps and profile==profile_for(floor),"explicit reference profile")
        require((abs(dx)+abs(dy))==1,"cardinal reference step only")
        w,h,*_=self.maps[floor]
        require(0<=x<w and 0<=y<h,"origin outside map")
        nx,ny=x+dx,y+dy
        if not(0<=nx<w and 0<=ny<h):return False
        hit=self.hits[floor]
        return not hit.blocked_at(x,y) and not hit.blocked_at(nx,ny)


def verify(maps,attrs,images,offsets,rows):
    provider=CrossVersionObservationProvider(maps,attrs)
    source_rows={r["numeric_token"]:r for r in rows}
    out=[]
    for f,(w,h,planes,visual,collision) in sorted(maps.items()):
        prof=profile_for(f);row=source_rows[f]
        require(visual<=images.keys() and row["descendant_collision_reference_complete"],"qualified resources")
        hit=provider.hits[f]
        require(sha256(bytes(hit.cells)).hexdigest()==row["descendant_reference_hit_sha256"],"reference collision replay")
        full=provider.materialize_region(WorldRegionRequest(f,0,0,w-1,h-1,prof)).payload
        require((full.tile_ids,full.object_ids,full.event_ids)==tuple(planes),"all original planes retained")
        frames=[]
        for x,y in sample_centers(w,h,planes):
            req=WorldRegionRequest(f,max(0,x-4),max(0,y-4),min(w-1,x+4),min(h-1,y+4),prof)
            region=provider.materialize_region(req).payload
            ps=placements(region)
            records={a:dict(xoff=offsets[a][0],yoff=offsets[a][1]) for a in {p["image_key"] for p in ps}}
            frame=render(images,records,ps,False,True,False,
                [320-(x+y)*32,240-(y-x)*24],(640,480))
            raw=frame.tobytes();buf=BytesIO();frame.save(buf,format="PNG")
            from PIL import Image
            with Image.open(BytesIO(buf.getvalue())) as replay:
                require(replay.convert("RGBA").tobytes()==raw,"engine viewport readback")
            frames.append(dict(center=[x,y],drawn_graphic_placements=len(ps),
                blank_reference=not ps,rgba_sha256=sha256(raw).hexdigest()))
        allowed=blocked=0
        # Exercise every cardinal neighbor relation over the whole source map.
        for y in range(h):
            for x in range(w-1):
                if provider.reference_step(prof,f,x,y,1,0):allowed+=1
                else:blocked+=1
        for y in range(h-1):
            for x in range(w):
                if provider.reference_step(prof,f,x,y,0,1):allowed+=1
                else:blocked+=1
        require(allowed+blocked==(w-1)*h+(h-1)*w,"reference neighbor coverage")
        try:
            provider.materialize_region(WorldRegionRequest(f,0,0,0,0,"recovered25"))
        except ValueError:pass
        else:raise ValueError("recovered25 profile leakage")
        out.append(dict(floor=f,profile=prof,geometry=[w,h],all_three_planes_verified=True,
            existing_engine_region_contract=True,reference_allowed_neighbor_pairs=allowed,
            reference_blocked_neighbor_pairs=blocked,frames=frames,wrong_profile_rejected=True))
    return dict(schema="stoneage.map-world.cross-version-region-observation.r1",rows=out,
        observation_maps=len(out),native_renderer_verified=False,native_collision_verified=False,
        player_sessions_created=0,saves_written=0,new_active_edges=0,production_topology_changed=False)

def run(tw85,dec_root=None,dec_carrier=None,*,scope="all"):
    return inspect(tw85,dec_root,dec_carrier,scope=scope,observe=verify)["runtime_reference"]

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tw85",type=Path,required=True)
    for k in ("dec-root","dec-carrier"):p.add_argument("--"+k,type=Path)
    p.add_argument("--scope",choices=("all","tw85","dec2003"),default="all")
    a=p.parse_args()
    print(json.dumps(run(a.tw85,a.dec_root,a.dec_carrier,scope=a.scope),sort_keys=True))
