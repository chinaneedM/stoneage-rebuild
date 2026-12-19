"""Isolated collision reconstruction from two matching later-version sources.

Only dual-version full ADRN attribute and original RD hash equality qualifies
a missing-alias candidate. Not proof of recovered25 native collision. Do not
alter production routing, original source bytes, or real player state.
"""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import struct
from collections import Counter
from tools.stoneage_map_world_twenty_visual_candidate import (
    ROOT,ACQUISITION,require,extract,qualify_carrier,pinned,collision_signatures,
)
from tools.stoneage_map_world_tw85_155_pixels import CAT,CAT_BLOB
from tools.stoneage_recovered25_client_collision_provider import _profile_from_recovered25_adrn
from tools.stoneage_client_hitmap_core import ClientCollisionAttr,ClientCollisionProfile,build_client_hit_map
from tools.stoneage_server_static_map import parse_mapset_collision_profile

RECEIPT="research/recovered/STONEAGE-MAP-WORLD-MIXED-101-VISUAL-CI-20261219.json"
LATE="research/recovered/STONEAGE-MAP-WORLD-TW85-155-PIXELS-CI-20261219.json"


def consensus(catalog,actual):
    later={r["alias"]:r["candidates"][0] for r in catalog["tw85_patch_join"]["rows"]
           if len(r["candidates"])==1}
    pixels={r["alias"]:r["candidates"][0] for r in actual["rows"]
            if r["unique_strict_later_pixel_candidate"]}
    result={}
    for row in catalog["catalogs"]["CN50"]:
        if row["status"]!="CROSS_VERSION_EFFECTIVE_ALIAS_CANDIDATE":
            continue
        k=row["alias"];a=row["effective_collision_record"];rd=row["adrn_record"]
        b=later.get(k)
        if b is None:
            continue
        if (rd["attr_sha256"]!=b["attr_sha256"] or rd["rd_block_sha256"]!=b["rd_sha256"]
                or any(a[key]!=b[key] for key in ("atari_x","atari_y","hit_raw"))):
            continue
        c=pixels.get(k)
        if c is None:
            continue
        require(c["exact_repair_native_match"] and c["decode_status"]=="strict" and
                c["indexed_png_readback"] and c["attr_sha256"]==b["attr_sha256"] and
                c["rd_sha256"]==b["rd_sha256"],"actual later attribute/RD identity")
        result[k]=dict(alias=k,bitmapno=b["bitmapno"],atari_x=a["atari_x"],
            atari_y=a["atari_y"],hit_raw=a["hit_raw"],height_flag=a["height_flag"],
            attr_sha256=b["attr_sha256"],rd_sha256=b["rd_sha256"],
            source_kind="CN50_TW85_EQUAL_ATTR_AND_RD_CANDIDATE_NOT_RECOVERED25_NATIVE")
    return result


def run(bundle,adrn,mapset):
    qualify_carrier(bundle)
    rec=json.loads((ROOT/RECEIPT).read_bytes())
    require(rec["checks_passed"]==6 and rec["job_id"]==155797428715,"mixed visual CI identity")
    rows=rec["result"]["rows"]
    require(len(rows)==101 and all(r["sample_frames"] and not r["missing_visual_aliases"] and
        not r["original_collision_conflicts"] and not r["exact_server_collision_candidate"]
        and r["original_collision_missing"]==r["late_visual_aliases"] for r in rows),"mixed collision scope")
    late=json.loads((ROOT/LATE).read_bytes())
    require(late["checks_passed"]==5 and late["job_id"]==155775964311,"TW85 pixel receipt")
    catalog=json.loads(pinned(ROOT/CAT,CAT_BLOB))["result"]
    dual=consensus(catalog,late["result"])
    missing={k for row in rows for k in row["original_collision_missing"]}
    require(len(missing)==155 and len(dual)==144 and set(dual)<=missing,"dual scope")
    held=[r for r in rows if not set(r["original_collision_missing"])<=set(dual)]
    ready=[r for r in rows if set(r["original_collision_missing"])<=set(dual)]
    require(len(ready)==97 and {r["floor"] for r in held}=={815,816,8000,8009},"floor partition")
    original_profile=_profile_from_recovered25_adrn(adrn)
    attrs=dict(original_profile.by_map_number)
    require(not (set(attrs)&missing),"missing original collision alias now present")
    # Reconstruct solely in an isolated profile; existing entries are immutable.
    for k,r in dual.items():
        attrs[k]=ClientCollisionAttr(map_number=k,**{f:r[f] for f in
            ("bitmapno","atari_x","atari_y","hit_raw","height_flag")})
    candidate=ClientCollisionProfile(attrs)
    require(all(candidate.by_map_number[k]==v for k,v in original_profile.by_map_number.items()),
            "original collision metadata altered")
    raw_mapset=mapset.read_bytes()
    require(sha256(raw_mapset).hexdigest()=="efc0b793c901509e6387697c6b2c2a706bd7b9a2af09f1260b592566299cc7a6","same-source mapset pin")
    server=parse_mapset_collision_profile(raw_mapset)
    mapset_evidence=[]
    for k in sorted(missing):
        m=server.images.get(k)
        mapset_evidence.append(dict(alias=k,present=m is not None,
            walkable=m.walkable if m is not None else None,
            have_height=m.have_height if m is not None else None,
            duplicate=k in server.duplicate_image_ids))
    # Mapset evidence is reported independently; not translated into client hit flags.
    source=json.loads(pinned(ROOT/ACQUISITION,"0dc27e9528a48847f9d9b8cbfff09c9921ab7daf"))
    pins={}
    for r in ready:
        name=str(r["floor"])+".dat";d=source["members"][name]
        require(d["sha256"]==r["source_sha256"],"DAT receipt identity")
        pins[name]=(d["bytes"],d["sha256"])
    originals=extract(bundle,pins)
    out=[]
    raw_adrn=adrn.read_bytes()
    for r in ready:
        f=r["floor"];raw=originals[str(f)+".dat"]
        w,h=struct.unpack_from("<II",raw);n=w*h
        require(len(raw)==8+6*n and [w,h]==r["geometry"],"original DAT geometry")
        v=struct.unpack_from("<"+str(3*n)+"H",raw,8)
        tile,parts,event=v[:n],v[n:2*n],v[2*n:]
        keys={k for k in set(tile)|set(parts) if k>99 or 60<=k<=79}
        signatures,_=collision_signatures(raw_adrn,keys)
        require(keys-set(signatures)==set(r["original_collision_missing"]) and
                all(len(s)==1 for s in signatures.values()),"original metadata evidence drift")
        hit=build_client_hit_map(width=w,height=h,tile=tile,parts=parts,event=event,profile=candidate)
        counts=Counter(hit.cells)
        out.append(dict(floor=f,geometry=[w,h],source_sha256=r["source_sha256"],
            later_dual_source_collision_aliases=r["original_collision_missing"],
            hit_sha256=sha256(bytes(hit.cells)).hexdigest(),hit_counts=dict(counts),
            all_original_planes_preserved=True,original_collision_entries_unchanged=True))
    return dict(schema="stoneage.map-world.dual-version-collision-candidate.r1",
        requested_floors=101,dual_source_aliases=sorted(dual),
        single_later_source_aliases=sorted(missing-set(dual)),
        original_mapset_metadata=mapset_evidence,rows=out,
        held=[dict(floor=r["floor"],missing_dual_source_aliases=sorted(set(r["original_collision_missing"])-set(dual))) for r in held],
        cn50_effective_catalog_only=True,cn50_actual_native_duplicates_not_rechecked=True,
        original_collision_binary_proof=False,production_topology_changed=False,
        actual_arrivals=[],raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("bundle","adrn","mapset"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.adrn,a.mapset),sort_keys=True))
