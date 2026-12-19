"""Exact source audit of 102 remaining pinned DAT visual-gap maps.

Read the 102 original members, reconstruct their actual graphic alias inventory
and decode only the missing aliases. This is not a topology admission.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct

from tools.stoneage_map08_private_dat_batch import extract
from tools.stoneage_map_world_gap_assets import (
    load_receipt, strict_records, equivalent_records, DUPLICATE_REPORT,
)
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_regional_transport_frontier import ROOT
from tools.stoneage_map_world_real_start_smoke import verify_missing_images
from tools.stoneage_private_scene_source_r2 import qualify_carrier

PARTITION_BLOB="27f9084ec49c55c3b1d40aa5528d49ca4ca4d9bc"
ACQUISITION_BLOB="0dc27e9528a48847f9d9b8cbfff09c9921ab7daf"
MAP09_BLOB="137580e7c25aadf3d679b6ebfb5080b79912cc4f"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def actual_aliases(raw, size, digest):
    require(len(raw)==size and sha256(raw).hexdigest()==digest,"DAT identity")
    require(len(raw)>=8,"short DAT header")
    w,h=struct.unpack_from("<II",raw)
    n=w*h
    require(0<w<=10000 and 0<h<=10000 and len(raw)==8+6*n,"DAT plane size")
    values=struct.unpack_from("<"+str(3*n)+"H",raw,8)
    return w,h,{v for v in values[:2*n] if v>99}


def make_request(rows):
    keys={k for row in rows for k in row["missing_image_aliases"]}
    return dict(missing_distinct_aliases=len(keys),visual_gap_details=rows)


def run(bundle,adrn,real,palette):
    qualify_carrier(bundle)
    partition=json.loads(pinned(ROOT/"STONEAGE-MAP-WORLD-PINNED-DAT-RESIDUAL-PARTITION-20261219.json",PARTITION_BLOB))
    source=json.loads(pinned(ROOT/"STONEAGE-MAP08-955-DAT-SOURCE-ACQUISITION-R1.json",ACQUISITION_BLOB))
    base=json.loads(pinned(ROOT/"STONEAGE-MAP09-691-SOURCE-READY-SCENES-R1.json",MAP09_BLOB))
    selected=[r for r in partition["remaining"] if r["kind"]=="OTHER_VISUAL_GAP"]
    old_keys={k for r in selected for k in r["residual_aliases"]}
    require(len(selected)==len({r["floor"] for r in selected})==102 and len(old_keys)==158,
            "102 candidate/158 historical alias scope drift")
    known=set(map(int,base["qualified_image_aliases"]))
    known.update(strict_records(load_receipt()))
    known.update(equivalent_records(json.loads(DUPLICATE_REPORT.read_bytes())))
    require(not (old_keys&known),"historical gap already covered by known inventory")
    pins={}
    for row in selected:
        name=str(row["floor"])+".dat"
        m=source["members"][name]
        require(m["sha256"]==row["source_sha256"],"candidate DAT hash drift")
        pins[name]=(m["bytes"],m["sha256"])
    originals=extract(bundle,pins)
    requests=[]
    summaries=[]
    for row in selected:
        name=str(row["floor"])+".dat"
        w,h,keys=actual_aliases(originals[name],*pins[name])
        historical=set(row["residual_aliases"])
        require(historical<=keys,"historical alias missing from real DAT")
        missing=keys-known
        requests.append(dict(floor_id=row["floor"],missing_image_aliases=sorted(missing),
                             client_crosswalk_required=False))
        summaries.append(dict(floor=row["floor"],geometry=[w,h],original_DAT_sha256=pins[name][1],
                              actual_visual_alias_count=len(keys),historical_gap_count=len(historical),
                              additional_aliases=sorted(missing-historical),
                              actual_missing_aliases=sorted(missing)))
    request=make_request(requests)
    result=verify_missing_images(request,adrn,real,palette)
    # Only strict results count. Historical inventory coverage is metadata,
    # not a private full-canvas renderer replay.
    strict={x["alias"] for x in result["records"] if x["status"]=="strict"}
    for row in summaries:
        row["remaining_unqualified"]=sorted(set(row["actual_missing_aliases"])-strict)
    return dict(schema="stoneage.map-world.residual-102-visual-source.r1",
                source_partition_blob=PARTITION_BLOB,original_DATs_verified=len(summaries),
                historical_alias_count=len(old_keys),actual_distinct_gap_count=request["missing_distinct_aliases"],
                new_strict_aliases=len(strict),source_status_counts=result["status_counts"],
                full_visual_inventory_candidates=[r["floor"] for r in summaries if not r["remaining_unqualified"]],
                rows=summaries,decode_records=result["records"],source_pins=result["source_pins"],
                original_renderer_verified=False,client_collision_verified=False,
                base_visual_metadata_only=True,active_topology_changed=False,actual_arrivals=[],
                raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("bundle","adrn","real","palette"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.adrn,a.real,a.palette),sort_keys=True))
