"""Four held DATs: original server walkability plus exact later-client footprint.

This is a separate reconstruction candidate, not an original 2.5 client
collision proof. Check the 97-floor evidence boundary and explicitly quantify
sensitivity to a hypothetical one-cell footprint. Never activate that
counterfactual or modify the original profile or player saves.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
from tools.stoneage_map_world_dual_version_collision_candidate import (
    ROOT,ACQUISITION,RECEIPT,LATE,CAT,CAT_BLOB,require,pinned,extract,
    qualify_carrier,consensus,collision_signatures,
)
from tools.stoneage_map_world_late_alias_metadata import PATCH,PINS,verified_rows,FIELDS
from tools.stoneage_recovered25_client_collision_provider import _profile_from_recovered25_adrn
from tools.stoneage_client_hitmap_core import ClientCollisionAttr,ClientCollisionProfile,build_client_hit_map
from tools.stoneage_server_static_map import parse_mapset_collision_profile

DUAL="research/recovered/STONEAGE-MAP-WORLD-DUAL-COLLISION-CI-20261219.json"
HELD={815,816,8000,8009}
SINGLE={11801,11802,11803,11804,11805,11806,11807,11809,11810,11820,11821}


def agrees_walkability(hit_raw,walkable,duplicate):
    # Only compare literal 0/1 decisions. Other server values and client
    # override semantics cannot be translated by this check.
    return not duplicate and walkable in (0,1) and hit_raw%100==walkable


def exact_patch_attrs(wanted,refs):
    out={}
    total=0
    for row in verified_rows(ROOT/PATCH,PINS["patch"],FIELDS):
        require(int(row["index"])==total,"patch physical order")
        total+=1
        k=int(row["map_number"])
        if k not in wanted:continue
        require(k not in out,"duplicate patch alias")
        b=refs[k]
        require(int(row["index"])==b["patch_index"] and
            row["record_sha256"]==b["record_sha256"] and row["attr_sha256"]==b["attr_sha256"] and
            all(int(row[key])==b[key] for key in ("bitmapno","atari_x","atari_y","hit_raw")),"patch exact identity")
        out[k]=dict(alias=k,bitmapno=int(row["bitmapno"]),atari_x=int(row["atari_x"]),
            atari_y=int(row["atari_y"]),hit_raw=int(row["hit_raw"]),height_flag=int(row["height_flag"]),
            attr_sha256=row["attr_sha256"],record_sha256=row["record_sha256"],
            source_kind="TW85_FOOTPRINT_WITH_ORIGINAL25_SERVER_WALKABILITY_CORROBORATION")
    require(total==389698 and set(out)==wanted,"patch inventory/scope")
    return out


def run(bundle,adrn,mapset):
    qualify_carrier(bundle)
    q=json.loads((ROOT/DUAL).read_bytes())
    require(q["checks_passed"]==5 and q["job_id"]==155810460552,"dual CI receipt")
    prior=q["result"]
    require(len(prior["rows"])==97 and {r["floor"] for r in prior["held"]}==HELD and
            set(prior["single_later_source_aliases"])==SINGLE,"held scope")
    mixed=json.loads((ROOT/RECEIPT).read_bytes())
    late=json.loads((ROOT/LATE).read_bytes())
    catalog=json.loads(pinned(ROOT/CAT,CAT_BLOB))["result"]
    dual=consensus(catalog,late["result"])
    require(set(dual)==set(prior["dual_source_aliases"]),"dual alias drift")
    refs={r["alias"]:r["candidates"][0] for r in catalog["tw85_patch_join"]["rows"]}
    pixels={r["alias"]:r["candidates"][0] for r in late["result"]["rows"]
            if r["unique_strict_later_pixel_candidate"]}
    require(len(refs)==len(pixels)==155,"later evidence extent")
    single=exact_patch_attrs(SINGLE,refs)
    for k,c in single.items():
        v=pixels[k]
        require(v["exact_repair_native_match"] and v["decode_status"]=="strict" and
                v["indexed_png_readback"] and c["record_sha256"]==v["record_sha256"] and
                c["attr_sha256"]==v["attr_sha256"] and refs[k]["rd_sha256"]==v["rd_sha256"],
                "later actual native identity")
    raw=mapset.read_bytes()
    require(sha256(raw).hexdigest()=="efc0b793c901509e6387697c6b2c2a706bd7b9a2af09f1260b592566299cc7a6","original mapset pin")
    ms=parse_mapset_collision_profile(raw)
    require(all(k in ms.images and agrees_walkability(v["hit_raw"],ms.images[k].walkable,
            k in ms.duplicate_image_ids) for k,v in refs.items()),"original/later literal walkability mismatch")
    orig=_profile_from_recovered25_adrn(adrn)
    attrs=dict(orig.by_map_number)
    require(not set(attrs)&set(refs),"missing alias not absent")
    for k,c in {**dual,**single}.items():
        attrs[k]=ClientCollisionAttr(map_number=k,**{f:c[f] for f in
              ("bitmapno","atari_x","atari_y","hit_raw","height_flag")})
    proposed=ClientCollisionProfile(attrs)
    # Sensitivity experiment, not another recovered source.
    hypothetical=dict(attrs)
    for k in SINGLE:
        a=attrs[k]
        hypothetical[k]=ClientCollisionAttr(k,a.bitmapno,1,1,a.hit_raw,a.height_flag)
    counterfactual=ClientCollisionProfile(hypothetical)
    require(all(proposed.by_map_number[k]==v for k,v in orig.by_map_number.items()),"original changed")
    rows=[r for r in mixed["result"]["rows"] if r["floor"] in HELD]
    require({r["floor"] for r in rows}==HELD,"visual scope")
    acq=json.loads(pinned(ROOT/ACQUISITION,"0dc27e9528a48847f9d9b8cbfff09c9921ab7daf"))
    pins={}
    for r in rows:
        name=str(r["floor"])+".dat";d=acq["members"][name]
        require(d["sha256"]==r["source_sha256"],"DAT source identity")
        pins[name]=(d["bytes"],d["sha256"])
    original=extract(bundle,pins)
    out=[]
    raw_adrn=adrn.read_bytes()
    for r in rows:
        f=r["floor"];data=original[str(f)+".dat"]
        w,h=struct.unpack_from("<II",data);n=w*h
        require(len(data)==8+6*n and [w,h]==r["geometry"],"DAT extent")
        vals=struct.unpack_from("<"+str(3*n)+"H",data,8)
        tile,parts,event=vals[:n],vals[n:2*n],vals[2*n:]
        keys={k for k in set(tile)|set(parts) if k>99 or 60<=k<=79}
        sigs,_=collision_signatures(raw_adrn,keys)
        require(keys-set(sigs)==set(r["original_collision_missing"]) and
                all(len(v)==1 for v in sigs.values()),"original metadata drift")
        hit=build_client_hit_map(width=w,height=h,tile=tile,parts=parts,event=event,profile=proposed)
        alt=build_client_hit_map(width=w,height=h,tile=tile,parts=parts,event=event,profile=counterfactual)
        changed=sum(a!=b for a,b in zip(hit.cells,alt.cells))
        out.append(dict(floor=f,geometry=[w,h],source_sha256=r["source_sha256"],
            single_later_aliases=sorted(keys&SINGLE),hit_sha256=sha256(bytes(hit.cells)).hexdigest(),
            hit_counts=dict(Counter(hit.cells)),hypothetical_one_cell_footprint_diff_cells=changed,
            original_planes_preserved=True))
    return dict(schema="stoneage.map-world.four-collision-candidate.r1",
        original_mapset_later_literal_walkability_matches=len(refs),single_later_attrs=list(single.values()),
        previously_verified_dual_floors=97,rows=out,combined_collision_candidate_floors=97+len(out),
        single_later_footprint_original25_proof=False,original_client_collision_binary_proof=False,
        hypothetical_profile_admitted=False,production_topology_changed=False,actual_arrivals=[],
        raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("bundle","adrn","mapset"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.adrn,a.mapset),sort_keys=True))
