"""Re-read the 19 outside-inventory DATs directly from the pinned carrier.

This is a batch source and static collision screen, never a runtime admission.
No DAT, original pixel or raw NPC data is written to the repository or published.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
import tempfile

from tools.stoneage_client_hitmap_core import build_client_hit_map
from tools.stoneage_dat_probe import parse_dat
from tools.stoneage_map08_private_dat_batch import extract
from tools.stoneage_map_world_floor40_qualification import audit as audit40, collision_signatures
from tools.stoneage_map_world_gap_assets import GapAssets
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_regional_transport_frontier import ROOT
from tools.stoneage_recovered25_client_collision_provider import (
    _profile_from_recovered25_adrn, SEMANTIC_PROFILE,
)
from tools.stoneage_versioned_world_geometry_probe import collect_server_map_ids

CANDIDATE_BLOB = "ff4d96ce881b409044f054eda83c80b58d1f7886"
BUNDLE_SHA = "d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def candidate_pins(report):
    rows = report["rows"]
    require(report["original_inventory"]==826 and report["source_screen_count"]==19
            and len(rows)==len({r["floor"] for r in rows})==19, "candidate scope")
    pins = {str(r["floor"])+".dat": (r["bytes"],r["source_sha256"]) for r in rows}
    require("40.dat" in pins, "floor 40 missing from candidate scope")
    return pins


def inspect_planes(dat, row):
    raw = dat.read_bytes()
    require(len(raw)==row["bytes"] and sha256(raw).hexdigest()==row["source_sha256"],
            "DAT identity: "+dat.name)
    w,h,t,p,e = parse_dat(dat)
    n=w*h
    require([w,h]==row["geometry"] and len(t)==len(p)==len(e)==n, "DAT dimensions")
    require(tuple(t)+tuple(p)+tuple(e)==struct.unpack_from("<"+str(3*n)+"H",raw,8),
            "independent DAT read mismatch")
    observed = Counter(list(t)+list(p))
    require(all(observed[int(k)]==count for k,count in row["old_missing_alias_occurrences"].items()),
            "old visual alias occurrences drift: "+dat.name)
    return w,h,t,p,e


def summarize_floor(row, planes, visual_inventory, signatures, counts, profile, server_ids):
    w,h,t,p,e = planes
    values = set(t)|set(p)
    visual_keys = {v for v in values if v>99}
    keys = {v for v in values if v>99 or 60<=v<=79}
    absent = sorted(keys-set(signatures))
    conflicts = sorted(k for k in keys if len(signatures.get(k,()))>1)
    hit = None
    if not absent and not conflicts:
        hit = build_client_hit_map(width=w,height=h,tile=t,parts=p,event=e,profile=profile)
    return dict(floor=row["floor"],dat_identity_verified=True,geometry=[w,h],cells=w*h,
                event_low_counts=dict(Counter(v&0xfff for v in e)),
                missing_visual_aliases=sorted(visual_keys-visual_inventory),
                unresolved_collision_aliases=absent,conflicting_collision_aliases=conflicts,
                duplicate_collision_aliases=sorted(k for k in keys if counts[k]>1),
                client_collision_candidate=hit is not None,
                hit_counts=dict(Counter(hit.cells)) if hit else None,
                hit_sha256=sha256(bytes(hit.cells)).hexdigest() if hit else None,
                matching_server_map=row["floor"] in server_ids,
                indexed_noncustom_create_count=row["create_count"])


def run(bundle, adrn, npc, server, gap):
    with bundle.open("rb") as f:
        digest=sha256()
        for block in iter(lambda:f.read(1024*1024),b""):
            digest.update(block)
    require(bundle.stat().st_size==361255180 and digest.hexdigest()==BUNDLE_SHA,
            "original bundle identity")
    report=json.loads(pinned(ROOT/"STONEAGE-MAP-WORLD-OUTSIDE-826-CANDIDATES-20261219.json",CANDIDATE_BLOB))
    pins=candidate_pins(report)
    # MAP08's previously verified libarchive path normalizes member case and
    # verifies every member size/hash rather than relying on unar's directory view.
    got=extract(bundle,pins)
    profile=_profile_from_recovered25_adrn(adrn)
    base=json.loads(pinned(ROOT/"STONEAGE-MAP09-691-SOURCE-READY-SCENES-R1.json",
                           "137580e7c25aadf3d679b6ebfb5080b79912cc4f"))
    ids,_=collect_server_map_ids(server)
    reader=GapAssets(gap)
    try:
        with tempfile.TemporaryDirectory(prefix="stoneage-outside-dat-") as tmp:
            root=Path(tmp)
            parsed={}
            for row in report["rows"]:
                name=str(row["floor"])+".dat"
                path=root/name
                path.write_bytes(got[name])
                parsed[row["floor"]]=inspect_planes(path,row)
            keys={v for _,_,t,p,_ in parsed.values() for v in set(t)|set(p)}
            relevant={v for v in keys if v>99 or 60<=v<=79}
            signatures,counts=collision_signatures(adrn.read_bytes(),relevant)
            visual=set(map(int,base["qualified_image_aliases"]))
            gap_keys={v for v in keys if v>99 and v in reader.records}
            for key in sorted(gap_keys):
                reader.load(key)
            visual.update(gap_keys)
            rows=[summarize_floor(row,parsed[row["floor"]],visual,signatures,counts,profile,ids)
                  for row in report["rows"]]
            print(json.dumps(dict(schema="stoneage.map-world.outside-inventory-qualification.r1",
                source_bundle_sha256=BUNDLE_SHA,candidate_blob=CANDIDATE_BLOB,
                original_dat_verified=len(rows),old_inventory=826,
                visual_inventory_covered=sum(not r["missing_visual_aliases"] for r in rows),
                client_collision_candidates=sum(r["client_collision_candidate"] for r in rows),
                server_map_matches=sum(r["matching_server_map"] for r in rows),
                collision_semantics=SEMANTIC_PROFILE,base_visual_aliases_metadata_only=True,
                gap_aliases_readback=len(gap_keys),rows=rows,active_topology_changed=False,
                actual_arrival_ids=[],native_collision_verified=False,raw_assets_published=False),
                sort_keys=True),flush=True)
            # Preserve the original failing floor's complete additional checks.
            print(json.dumps(audit40(root/"40.dat",adrn,npc,server,gap),sort_keys=True),flush=True)
    finally:
        reader.close()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("bundle","adrn","npc","server","gap"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    run(a.bundle,a.adrn,a.npc,a.server,a.gap)
