"""Actual source qualification of 65 unique residual server-only floors.

Keep floor 147's two divergent copies as independent evidence. Server static
layers do not supply a client event plane. No candidate warp or save creation.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

from PIL import Image
from tools.stoneage_map_world_inventory_audit import ci_result, server_hashes, unique, require
from tools.stoneage_server_static_map import parse_ls2map, parse_mapset_collision_profile, summarize_static_collision
from tools.stoneage_map_world_owner_visual_acceptance import sample_positions
from tools.stoneage_map_world_twenty_visual_candidate import plane_slice
from tools.stoneage_map_world_real_start_smoke import verify_missing_images
from tools.stoneage_map_world_gap_assets import verify_equivalent
from tools.stoneage_map_world_viewport import placements
from tools.stoneage_scene21_town1000 import render
from tools.stoneage_recovered25_region_payload import (
    EngineNeutralMapRegion, SERVER_LS2MAP_TWO_PLANE, EVENT_PLANE_SEPARATE,
)


def partition(census):
    rows = {r["floor"]:r for r in census["outside_server_only"]}
    require(len(rows)==66 and set(rows)<=set(census["server_only_ids"]), "server-only remainder scope")
    held = {f for f,r in rows.items() if len(r["copies"])!=1}
    require(held=={147} and len(rows[147]["copies"])==2, "divergent partition")
    require(all(c["missing_mapset_entries"]==0 for r in rows.values() for c in r["copies"]),
            "incomplete mapset metadata")
    require(sum(r["local_create_count"]>0 for f,r in rows.items() if f not in held)==10,
            "NPC create scope")
    return rows


def server_region(m,x,y,radius=8):
    a,b=max(0,x-radius),max(0,y-radius)
    c,d=min(m.width-1,x+radius),min(m.height-1,y+radius)
    return EngineNeutralMapRegion(floor_id=m.floor_id,map_width=m.width,map_height=m.height,
        x1=a,y1=b,x2=c,y2=d,tile_ids=plane_slice(m.tile_ids,m.width,a,b,c,d),
        object_ids=plane_slice(m.object_ids,m.width,a,b,c,d),event_ids=None,
        source_kind=SERVER_LS2MAP_TWO_PLANE,event_plane_status=EVENT_PLANE_SEPARATE,
        payload_sha256=m.payload_sha256)


def run(server,adrn,real,palette):
    expected=partition(ci_result("SOURCE-CENSUS"))
    hashes=server_hashes()
    paths=unique((p.relative_to(server).as_posix().casefold(),p)
                 for p in server.rglob("*") if p.is_file())
    require(paths.keys()==hashes.keys(),"server inventory membership")
    raw=paths["mapset.txt"].read_bytes()
    require(sha256(raw).hexdigest()==hashes["mapset.txt"],"mapset source identity")
    mapset=parse_mapset_collision_profile(raw)
    groups={f:[] for f in expected}
    for name,path in sorted(paths.items()):
        with path.open("rb") as stream:
            header=stream.read(8)
        if len(header)!=8 or header[:6]!=b"LS2MAP":continue
        f=int.from_bytes(header[6:8],"big")
        if f not in expected:continue
        raw=path.read_bytes()
        require(sha256(raw).hexdigest()==hashes[name],"server source identity")
        try:m=parse_ls2map(raw)
        except ValueError:continue
        groups[f].append((name,m))
    for f,items in groups.items():
        actual=[dict(sha256=m.payload_sha256,geometry=[m.width,m.height],
                     missing_mapset_entries=len(m.used_image_ids-mapset.images.keys())) for _,m in items]
        require(sorted(actual,key=lambda r:r["sha256"])==
                sorted(expected[f]["copies"],key=lambda r:r["sha256"]),"server variant replay")
    floors={f:items[0] for f,items in groups.items() if f!=147}
    scans={f:sample_positions(m.width,m.height,m.tile_ids,m.object_ids)
           for f,(_,m) in floors.items()}
    requests=[dict(floor_id=f,missing_image_aliases=keys,client_crosswalk_required=False)
              for f,(keys,_,_) in sorted(scans.items())]
    wanted={k for r in requests for k in r["missing_image_aliases"]}
    pngs={}
    q=verify_missing_images(dict(missing_distinct_aliases=len(wanted),visual_gap_details=requests),
        adrn,real,palette,emit_png=lambda k,p:pngs.__setitem__(k,p))
    records={r["alias"]:r for r in q["records"] if r["status"]=="strict"}
    extras={}
    eq=verify_equivalent(adrn,real,palette,emit_png=lambda k,p:extras.__setitem__(k,p))
    for k in wanted & set(eq):
        require(k not in records,"strict/equivalent overlap")
        records[k]=eq[k];pngs[k]=extras[k]
    require(set(records)==set(pngs),"pixel membership")
    out=[]
    for f,(name,m) in sorted(floors.items()):
        keys,positions,_=scans[f]
        missing=sorted(set(keys)-records.keys())
        summary=summarize_static_collision(m,mapset)
        require(not summary.missing_image_ids and summary.ordinary_walkable_cells is not None
                and summary.flying_walkable_cells is not None,"static collision qualification")
        frames=[]
        if not missing:
            for x,y in positions:
                rows=placements(server_region(m,x,y))
                used={r["image_key"] for r in rows}
                images={}
                for k in used:
                    row=records[k];raw=pngs[k]
                    require(sha256(raw).hexdigest()==row["candidate_png_sha256"],"PNG identity")
                    with Image.open(BytesIO(raw)) as im:
                        require(im.mode=="P" and im.size==(row["width"],row["height"]) and
                            sha256(im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()).hexdigest()==
                            row["indices_sha256"],"pixel readback")
                        images[k]=im.convert("RGBA")
                frame=render(images,records,rows,False,True,False,
                    [320-(x+y)*32,240-(y-x)*24],(640,480))
                require(frame.size==(640,480),"frame extent")
                frames.append(dict(center=[x,y],drawn_positions=len(rows),
                    frame_sha256=sha256(frame.tobytes()).hexdigest()))
        out.append(dict(floor=f,server_path=name,source_sha256=m.payload_sha256,
                        geometry=[m.width,m.height],visual_aliases=len(keys),missing_pixels=missing,
                        ordinary_walkable_cells=summary.ordinary_walkable_cells,
                        flying_walkable_cells=summary.flying_walkable_cells,
                        mapset_sha256=summary.mapset_sha256,local_create_count=expected[f]["local_create_count"],
                        source_kind=SERVER_LS2MAP_TWO_PLANE,event_plane_status=EVENT_PLANE_SEPARATE,
                        sample_frames=frames))
    return dict(schema="stoneage.map-world.server-residual-visual.r1",unique_server_maps=len(out),
                complete_sampled_floor_ids=[r["floor"] for r in out if r["sample_frames"]],
                strict_aliases=q["status_counts"].get("strict",0),equivalent_aliases=sorted(wanted&set(eq)),
                missing_visual_aliases=sorted(wanted-records.keys()),
                held_147=[dict(path=name,sha256=m.payload_sha256,geometry=[m.width,m.height])
                          for name,m in groups[147]],selected_147_variant=None,
                rows=out,production_topology_changed=False,actual_arrivals=[],
                historical_client_equivalence_verified=False,native_collision_verified=False,
                raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("server","adrn","real","palette"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.server,a.adrn,a.real,a.palette),sort_keys=True))
