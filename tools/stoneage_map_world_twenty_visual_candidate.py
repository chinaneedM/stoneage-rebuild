"""Actual bounded render candidates for 19+7451 recovered DATs.

Use the production placement and compositing functions on original client
planes, not a new game engine. All image bytes stay in runner memory.
Missing or ambiguous original graphic identities remain blockers.
"""
from hashlib import sha256
from io import BytesIO
import argparse
from collections import Counter
import json
from pathlib import Path
import struct
from types import SimpleNamespace
from PIL import Image

from tools.stoneage_map08_private_dat_batch import extract
from tools.stoneage_private_scene_source_r2 import qualify_carrier
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_floor40_qualification import collision_signatures
from tools.stoneage_recovered25_client_collision_provider import _profile_from_recovered25_adrn
from tools.stoneage_client_hitmap_core import build_client_hit_map
from tools.stoneage_map_world_real_start_smoke import verify_missing_images
from tools.stoneage_map_world_gap_assets import verify_equivalent
from tools.stoneage_map_world_owner_visual_acceptance import sample_positions
from tools.stoneage_map_world_viewport import placements
from tools.stoneage_scene21_town1000 import render
from tools.stoneage_recovered25_region_payload import (
    EngineNeutralMapRegion, CLIENT_DAT_THREE_PLANE, EVENT_PLANE_PRESENT,
)

ROOT=Path(__file__).resolve().parents[1]
ACQUISITION="research/recovered/STONEAGE-MAP08-955-DAT-SOURCE-ACQUISITION-R1.json"
FIRST="research/recovered/STONEAGE-MAP-WORLD-OUTSIDE-826-FULL-CI-20261219.json"
SECOND="research/recovered/STONEAGE-MAP-WORLD-RESIDUAL-102-VISUAL-CI-20261219.json"


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def plane_slice(values,w,x1,y1,x2,y2):
    return tuple(values[y*w+x] for y in range(y1,y2+1) for x in range(x1,x2+1))


def region(floor,w,h,t,p,e,digest,x,y,radius=8):
    x1,y1,x2,y2=max(0,x-radius),max(0,y-radius),min(w-1,x+radius),min(h-1,y+radius)
    return EngineNeutralMapRegion(floor_id=floor,map_width=w,map_height=h,
        x1=x1,y1=y1,x2=x2,y2=y2,tile_ids=plane_slice(t,w,x1,y1,x2,y2),
        object_ids=plane_slice(p,w,x1,y1,x2,y2),event_ids=plane_slice(e,w,x1,y1,x2,y2),
        source_kind=CLIENT_DAT_THREE_PLANE,event_plane_status=EVENT_PLANE_PRESENT,
        payload_sha256=digest)


def run(bundle,adrn,real,palette):
    qualify_carrier(bundle)
    source=json.loads(pinned(ROOT/ACQUISITION,"0dc27e9528a48847f9d9b8cbfff09c9921ab7daf"))
    first=json.loads((ROOT/FIRST).read_bytes())
    second=json.loads((ROOT/SECOND).read_bytes())
    require(first["checks_passed"]==second["checks_passed"]==5 and
            first["all_19_visual_inventory_covered"] is True and
            second["result"]["full_visual_inventory_candidates"]==[7451],"candidate receipts")
    ids={r["floor"] for r in first["qualification"]["rows"]}|{7451}
    require(len(ids)==20,"candidate scope")
    pins={str(f)+".dat":(source["members"][str(f)+".dat"]["bytes"],
                         source["members"][str(f)+".dat"]["sha256"]) for f in ids}
    originals=extract(bundle,pins)
    return render_candidates(originals,pins,adrn,real,palette)


def render_candidates(originals,pins,adrn,real,palette):
    """Reuse the exact visual pipeline for a separately qualified DAT set."""
    require(originals.keys()==pins.keys() and bool(pins),"DAT candidate membership")
    ids={int(Path(name).stem) for name in pins}
    require({str(f)+".dat" for f in ids}==pins.keys(),"DAT candidate names")
    for name,raw in originals.items():
        require((len(raw),sha256(raw).hexdigest())==pins[name],"DAT candidate identity")
    floors={}
    requests=[]
    for f in sorted(ids):
        name=str(f)+".dat"
        raw=originals[name]
        w,h=struct.unpack_from("<II",raw)
        n=w*h
        require(len(raw)==8+6*n,"DAT extent")
        values=struct.unpack_from("<"+str(3*n)+"H",raw,8)
        t,p,e=values[:n],values[n:2*n],values[2*n:]
        keys,positions,_=sample_positions(w,h,t,p)
        floors[f]=(w,h,t,p,e,pins[name][1],set(keys),positions)
        requests.append(dict(floor_id=f,missing_image_aliases=keys,client_crosswalk_required=False))
    wanted={k for row in requests for k in row["missing_image_aliases"]}
    pngs={}
    q=verify_missing_images(dict(missing_distinct_aliases=len(wanted),visual_gap_details=requests),
        adrn,real,palette,emit_png=lambda key,png:pngs.__setitem__(key,png))
    records={r["alias"]:r for r in q["records"] if r["status"]=="strict"}
    # Previously proven equivalent duplicate aliases, not arbitrary duplicate selection.
    extras={}
    eq=verify_equivalent(adrn,real,palette,emit_png=lambda key,png:extras.__setitem__(key,png))
    for k in wanted & set(eq):
        require(k not in records,"duplicate overlaps strict")
        records[k]=eq[k]
        pngs[k]=extras[k]
    require(set(records)==set(pngs),"pixel inventory mismatch")
    images={}
    for k,row in records.items():
        raw=pngs[k]
        require(sha256(raw).hexdigest()==row["candidate_png_sha256"],"candidate PNG hash")
        with Image.open(BytesIO(raw)) as im:
            require(im.mode=="P" and im.size==(row["width"],row["height"]) and
                sha256(im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()).hexdigest()==row["indices_sha256"],
                "candidate pixel readback")
            images[k]=im.convert("RGBA")
    profile=_profile_from_recovered25_adrn(adrn)
    relevant={v for _,_,t,p,_,_,_,_ in floors.values() for v in set(t)|set(p) if v>99 or 60<=v<=79}
    sigs,counts=collision_signatures(adrn.read_bytes(),relevant)
    out=[]
    for f,(w,h,t,p,e,digest,keys,positions) in floors.items():
        missing=sorted(keys-set(records))
        collision_keys={v for v in set(t)|set(p) if v>99 or 60<=v<=79}
        absent=sorted(collision_keys-set(sigs))
        conflict=sorted(k for k in collision_keys if len(sigs.get(k,()))>1)
        hit=None
        if not absent and not conflict:
            hit=build_client_hit_map(width=w,height=h,tile=t,parts=p,event=e,profile=profile)
        frames=[]
        if not missing:
            for x,y in positions:
                data=region(f,w,h,t,p,e,digest,x,y)
                rows=placements(data)
                frame=render(images,records,rows,False,True,False,
                    [320-(x+y)*32,240-(y-x)*24],(640,480))
                require(frame.size==(640,480),"candidate frame extent")
                frames.append(dict(center=[x,y],drawn_positions=len(rows),
                    frame_sha256=sha256(frame.tobytes()).hexdigest()))
        out.append(dict(floor=f,geometry=[w,h],source_sha256=digest,visual_aliases=len(keys),
                        missing_same_source_pixels=missing,collision_missing=absent,
                        collision_conflicts=conflict,client_collision_candidate=hit is not None,
                        hit_sha256=sha256(bytes(hit.cells)).hexdigest() if hit else None,
                        sample_frames=frames))
    return dict(schema="stoneage.map-world.twenty-visual-candidate.r1",
        original_DATs_verified=len(out),same_source_unique_strict_aliases=q["status_counts"].get("strict",0),
        equivalent_aliases_used=sorted(wanted&set(eq)),
        complete_same_source_sampled_floors=[r["floor"] for r in out if r["sample_frames"]],
        collision_candidate_floors=[r["floor"] for r in out if r["client_collision_candidate"]],
        rows=out,production_topology_changed=False,actual_arrival_ids=[],
        original_renderer_verified=False,raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("bundle","adrn","real","palette"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.adrn,a.real,a.palette),sort_keys=True))
