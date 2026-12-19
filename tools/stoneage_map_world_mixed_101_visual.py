"""Actual 101-floor mixed-version visual candidates; collision remains separate.

Earlier original images win. Only strictly absent early aliases may use the
hash-pinned later original PNG. No later collision metadata is consumed.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import struct
from PIL import Image
from tools.stoneage_map_world_twenty_visual_candidate import (
    ROOT,ACQUISITION,SECOND,require,region,extract,qualify_carrier,pinned,
    sample_positions,verify_missing_images,verify_equivalent,collision_signatures,
    placements,render,
)
from tools.stoneage_map_world_tw85_155_pixels import run as later_pixels
from tools.stoneage_server_static_map import parse_ls2map,parse_mapset_collision_profile,summarize_static_collision

LATE_RECEIPT="research/recovered/STONEAGE-MAP-WORLD-TW85-155-PIXELS-CI-20261219.json"


def choose_later(wanted,early_rows,later_rows):
    absent={r["alias"] for r in early_rows if r["status"]=="ABSENT"}
    late={r["alias"]:r["candidates"][0] for r in later_rows
          if r["unique_strict_later_pixel_candidate"]}
    return {k:late[k] for k in wanted&absent&set(late)}


def scan_servers(server,floors,mapset):
    matches={f:[] for f in floors}
    for path in sorted(server.rglob("*")):
        if not path.is_file():continue
        with path.open("rb") as stream:
            header=stream.read(8)
        if len(header)!=8 or header[:6]!=b"LS2MAP":continue
        f=int.from_bytes(header[6:8],"big")
        if f not in matches:continue
        raw=path.read_bytes()
        row=dict(path=path.relative_to(server).as_posix(),sha256=sha256(raw).hexdigest())
        try:m=parse_ls2map(raw)
        except ValueError as exc:row.update(valid=False,error=str(exc)[:180])
        else:
            w,h,t,p,*_=floors[f]
            exact=(m.width,m.height,m.tile_ids,m.object_ids)==(w,h,t,p)
            row.update(valid=True,geometry=[m.width,m.height],exact_static_planes=exact,
                       missing_mapset_aliases=sorted(m.used_image_ids-set(mapset.images)))
        matches[f].append(row)
    return matches


def run(bundle,adrn,real,palette,server,mapset):
    qualify_carrier(bundle)
    source=json.loads(pinned(ROOT/ACQUISITION,"0dc27e9528a48847f9d9b8cbfff09c9921ab7daf"))
    second=json.loads((ROOT/SECOND).read_bytes())
    prior=json.loads((ROOT/LATE_RECEIPT).read_bytes())
    require(second["checks_passed"]==prior["checks_passed"]==5 and prior["job_id"]==155775964311,
            "source receipts")
    ids=set(prior["result"]["candidate_complete_floors"])
    gaps={r["floor"]:set(r["remaining_unqualified"]) for r in second["result"]["rows"] if r["remaining_unqualified"]}
    require(len(ids)==101 and ids==set(gaps),"candidate scope")
    pins={str(f)+".dat":(source["members"][str(f)+".dat"]["bytes"],source["members"][str(f)+".dat"]["sha256"]) for f in ids}
    originals=extract(bundle,pins)
    floors={};requests=[]
    for f in sorted(ids):
        name=str(f)+".dat";raw=originals[name]
        w,h=struct.unpack_from("<II",raw);n=w*h
        require(len(raw)==8+6*n,"DAT extent")
        values=struct.unpack_from("<"+str(3*n)+"H",raw,8)
        t,p,e=values[:n],values[n:2*n],values[2*n:]
        keys,positions,_=sample_positions(w,h,t,p)
        # Ensure a representative frame actually touches a later-fallback alias.
        hit=next((i for plane in (t,p) for i,k in enumerate(plane) if k in gaps[f]),None)
        require(hit is not None,"late gap not present")
        positions=sorted(set(positions)|{(hit%w,hit//w)})
        floors[f]=(w,h,t,p,e,pins[name][1],set(keys),positions)
        requests.append(dict(floor_id=f,missing_image_aliases=keys,client_crosswalk_required=False))
    wanted={k for row in requests for k in row["missing_image_aliases"]}
    pngs={}
    early=verify_missing_images(dict(missing_distinct_aliases=len(wanted),visual_gap_details=requests),
        adrn,real,palette,emit_png=lambda k,png:pngs.__setitem__(k,png))
    records={r["alias"]:r for r in early["records"] if r["status"]=="strict"}
    extras={}
    eq=verify_equivalent(adrn,real,palette,emit_png=lambda k,png:extras.__setitem__(k,png))
    for k in wanted&set(eq):
        require(k not in records,"equivalent overlaps strict")
        records[k]=eq[k];pngs[k]=extras[k]
    later_pngs={}
    later=later_pixels(emit_png=lambda k,png:later_pngs.__setitem__(k,png))
    require(later==prior["result"],"actual later receipt drift")
    late=choose_later(wanted,early["records"],later["rows"])
    require(set(late)==set().union(*gaps.values()) and not set(late)&set(records),"fallback exact absence scope")
    for k,row in late.items():
        records[k]={**row,"candidate_png_sha256":row["png_sha256"]}
        pngs[k]=later_pngs[k]
    require(set(records)==set(pngs),"image inventory")
    images={}
    for k,row in records.items():
        raw=pngs[k]
        require(sha256(raw).hexdigest()==row["candidate_png_sha256"],"PNG identity")
        with Image.open(BytesIO(raw)) as im:
            require(im.mode=="P" and im.size==(row["width"],row["height"]) and
                    sha256(im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()).hexdigest()==row["indices_sha256"],
                    "indexed image identity")
            images[k]=im.convert("RGBA")
    relevant={v for _,_,t,p,_,_,_,_ in floors.values() for v in set(t)|set(p) if v>99 or 60<=v<=79}
    sigs,_=collision_signatures(adrn.read_bytes(),relevant)
    mapset_raw=mapset.read_bytes()
    require(sha256(mapset_raw).hexdigest()=="efc0b793c901509e6387697c6b2c2a706bd7b9a2af09f1260b592566299cc7a6","mapset pin")
    servers=scan_servers(server,floors,parse_mapset_collision_profile(mapset_raw))
    out=[]
    for f,(w,h,t,p,e,digest,keys,positions) in floors.items():
        missing=sorted(keys-set(records))
        collision_keys={v for v in set(t)|set(p) if v>99 or 60<=v<=79}
        absent=sorted(collision_keys-set(sigs))
        conflict=sorted(k for k in collision_keys if len(sigs.get(k,()))>1)
        copies=servers[f];valid=[r for r in copies if r["valid"]]
        exact_server=bool(valid and len({r["sha256"] for r in valid})==1 and
                        all(r["exact_static_planes"] and not r["missing_mapset_aliases"] for r in valid))
        frames=[]
        if not missing:
            for x,y in positions:
                data=region(f,w,h,t,p,e,digest,x,y)
                placements_=placements(data)
                frame=render(images,records,placements_,False,True,False,
                             [320-(x+y)*32,240-(y-x)*24],(640,480))
                require(frame.size==(640,480),"frame extent")
                frames.append(dict(center=[x,y],drawn_positions=len(placements_),
                    late_aliases=sorted({r["image_key"] for r in placements_}&set(late)),
                    frame_sha256=sha256(frame.tobytes()).hexdigest()))
            require(any(r["late_aliases"] for r in frames),"no fallback witnessed")
        out.append(dict(floor=f,geometry=[w,h],source_sha256=digest,
            late_visual_aliases=sorted(keys&set(late)),missing_visual_aliases=missing,
            original_collision_missing=absent,original_collision_conflicts=conflict,
            exact_server_collision_candidate=exact_server,server_copies=copies,sample_frames=frames))
    return dict(schema="stoneage.map-world.mixed-101-visual.r1",original_DATs_verified=len(out),
        late_visual_aliases_used=len(late),strict_early_aliases=early["status_counts"].get("strict",0),
        sampled_floors=[r["floor"] for r in out if r["sample_frames"]],
        exact_server_collision_candidates=[r["floor"] for r in out if r["exact_server_collision_candidate"]],
        original_client_collision_metadata_complete=[r["floor"] for r in out if not r["original_collision_missing"] and not r["original_collision_conflicts"]],
        rows=out,early_collision_changed=False,cross_version_equivalence_verified=False,
        production_topology_changed=False,actual_arrivals=[],raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("bundle","adrn","real","palette","server","mapset"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.adrn,a.real,a.palette,a.server,a.mapset),sort_keys=True))
