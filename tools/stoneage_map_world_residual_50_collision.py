"""Evidence-scoped collision candidates for the last 50 client DAT maps.

Physical TW85 pixel/record receipts bind the exact later attributes. Saved CN50
effective metadata is not a physical duplicate check. Independently report
original server literal WALKABLE corroboration. Only dual-catalog equality or
literal same-carrier server corroboration may produce an isolated grid here;
physical CN50 validation and actual visual replay remain separate gates.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_map_world_inventory_audit import dat_inventory,require,server_hashes
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_residual_alias_catalog import ROOT,PINS,inspect_catalog,verified_rows
from tools.stoneage_map_world_late_alias_metadata import BASE,PINS as LP,PATCH,FIELDS,PAIR_FIELDS,NATIVE_FIELDS,inspect
from tools.stoneage_map_world_floor40_qualification import collision_signatures
from tools.stoneage_map_world_four_collision_candidate import agrees_walkability
from tools.stoneage_dat_probe import parse_dat
from tools.stoneage_recovered25_client_collision_provider import _profile_from_recovered25_adrn
from tools.stoneage_client_hitmap_core import ClientCollisionAttr,ClientCollisionProfile,build_client_hit_map
from tools.stoneage_server_static_map import parse_mapset_collision_profile

SEED="research/recovered/STONEAGE-MAP-WORLD-RESIDUAL-50-COLLISION-SEED-20261219.json"
BLOB="ecfe6ce11004cc2c3a3e4cd0236dd8cf25cd0b9d"
FIELDS_ATTR=("bitmapno","atari_x","atari_y","hit_raw","height_flag")


def seed():
    q=json.loads(pinned(ROOT/SEED,BLOB))
    require(q["jobs"]==dict(tw85=155834449601,catalog=155833227419),"source jobs")
    actual={r["alias"]:r for r in q["actual"]}
    require(len(q["rows"])==50 and len(actual)==len(q["actual"])==2069 and
            set(actual)==set().union(*(set(r["missing_collision_aliases"]) for r in q["rows"])),
            "collision scope")
    return q,actual


def equal_cn50(c,a):
    if c["status"]!="CROSS_VERSION_EFFECTIVE_ALIAS_CANDIDATE":return False
    rd=c["adrn_record"];m=c["effective_collision_record"]
    return (rd["attr_sha256"]==a["attr_sha256"] and rd["rd_block_sha256"]==a["rd_sha256"]
            and all(m[k]==a[k] for k in FIELDS_ATTR))


def qualify(a,cn,mapset):
    m=mapset.images.get(a["alias"])
    dual=equal_cn50(cn,a)
    server=(m is not None and agrees_walkability(a["hit_raw"],m.walkable,a["alias"] in mapset.duplicate_image_ids))
    return dict(alias=a["alias"],cn50_effective_equal=dual,server_literal_walkability_equal=server,
                server_walkable=m.walkable if m is not None else None,
                server_have_height=m.have_height if m is not None else None,
                server_duplicate=a["alias"] in mapset.duplicate_image_ids,
                source_kind=("TW85_ACTUAL_CN50_EFFECTIVE_EQUAL" if dual else
                             "TW85_ACTUAL_ORIGINAL_SERVER_LITERAL_WALKABILITY" if server else
                             "HELD_UNCORROBORATED_LATER_ATTR"))


def later_attrs(actual):
    wanted=set(actual)
    joined=inspect(verified_rows(ROOT/PATCH,LP["patch"],FIELDS),
                   verified_rows(BASE/"PAIRS-R1.tsv.gz",LP["pairs"],PAIR_FIELDS),
                   verified_rows(BASE/"NATIVE-R1.tsv.gz",LP["native"],NATIVE_FIELDS),
                   wanted=sorted(wanted))
    refs={r["alias"]:r["candidates"][0] for r in joined["rows"] if len(r["candidates"])==1}
    require(set(refs)==wanted,"patch exact scope")
    attrs={}
    for i,row in enumerate(verified_rows(ROOT/PATCH,LP["patch"],FIELDS)):
        require(int(row["index"])==i,"patch order")
        k=int(row["map_number"])
        if k not in wanted:continue
        ref=refs[k];a=actual[k]
        require(k not in attrs and i==ref["patch_index"] and a["index"]==ref["native_index"] and
                all(row[f]==a[f]==ref[f] for f in ("record_sha256","attr_sha256")) and
                a["rd_sha256"]==ref["rd_sha256"] and
                all(int(row[f])==a[f]==ref[f] for f in ("bitmapno","width","height","xoff","yoff")),
                "later physical identity")
        attrs[k]=dict(alias=k,**{f:int(row[f]) for f in FIELDS_ATTR},
                      attr_sha256=a["attr_sha256"],rd_sha256=a["rd_sha256"])
    require(set(attrs)==wanted,"later attribute closure")
    return attrs


def run(client,adrn,mapset):
    q,actual=seed();attrs=later_attrs(actual)
    dirname,ap,cp,ac,cc=PINS["CN50"]
    cn={r["alias"]:r for r in inspect_catalog(ROOT/"research/recovered"/dirname,ap,cp,ac,cc,set(attrs))}
    raw=mapset.read_bytes()
    require(sha256(raw).hexdigest()==server_hashes()["mapset.txt"],"original mapset identity")
    ms=parse_mapset_collision_profile(raw)
    evidence={k:qualify(a,cn[k],ms) for k,a in attrs.items()}
    eligible={k for k,r in evidence.items() if r["cn50_effective_equal"] or r["server_literal_walkability_equal"]}
    orig=_profile_from_recovered25_adrn(adrn)
    require(not set(orig.by_map_number)&set(attrs),"missing original attributes now present")
    dat,_,_,_=dat_inventory()
    files={p.name.casefold():p for p in client.iterdir() if p.is_file()}
    raw_adrn=adrn.read_bytes()
    out=[];held=[]
    for r in q["rows"]:
        f=r["floor"];path=files[f"{f}.dat"];raw=path.read_bytes()
        size,digest,_,geo=dat[f]
        require((len(raw),sha256(raw).hexdigest())==(size,digest) and digest==r["source_sha256"],"DAT identity")
        w,h,t,p,e=parse_dat(path)
        require([w,h]==geo==r["geometry"] and len(t)==len(p)==len(e)==w*h,"DAT geometry")
        keys={v for v in set(t)|set(p) if v>99 or 60<=v<=79}
        sigs,_=collision_signatures(raw_adrn,keys)
        missing=keys-sigs.keys()
        conflicts={k for k in keys if len(sigs.get(k,()))>1}
        require(sorted(missing)==r["missing_collision_aliases"] and sorted(conflicts)==r["conflicting_collision_aliases"],
                "original collision evidence changed")
        if conflicts or missing-eligible:
            held.append(dict(floor=f,uncorroborated_aliases=sorted(missing-eligible),conflicts=sorted(conflicts)))
            continue
        # Scope supplements to the particular original DAT only.
        supplements={k:ClientCollisionAttr(map_number=k,**{f:attrs[k][f] for f in FIELDS_ATTR})
                     for k in missing}
        profile=ClientCollisionProfile(dict(orig.by_map_number)|supplements)
        require(all(profile.by_map_number[k]==v for k,v in orig.by_map_number.items()),"original attribute changed")
        hit=build_client_hit_map(width=w,height=h,tile=t,parts=p,event=e,profile=profile)
        out.append(dict(floor=f,geometry=[w,h],source_sha256=digest,hit_sha256=sha256(bytes(hit.cells)).hexdigest(),
                        hit_counts=dict(Counter(hit.cells)),candidate_aliases=sorted(missing),
                        dual_effective_count=sum(evidence[k]["cn50_effective_equal"] for k in missing),
                        server_only_corroborated_count=sum(not evidence[k]["cn50_effective_equal"] for k in missing),
                        original_planes_preserved=True))
    return dict(schema="stoneage.map-world.residual-50-collision.r1",rows=out,held=held,
                requested_aliases=len(attrs),dual_effective_aliases=sorted(k for k,r in evidence.items() if r["cn50_effective_equal"]),
                server_literal_aliases=sorted(k for k,r in evidence.items() if r["server_literal_walkability_equal"]),
                uncorroborated_aliases=sorted(set(attrs)-eligible),
                alias_evidence=[dict(attrs=attrs[k],**r) for k,r in sorted(evidence.items())],
                cn50_physical_recheck_in_this_job=False,original_native_collision_verified=False,
                production_topology_changed=False,actual_arrivals=[],raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("client","adrn","mapset"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.client,a.adrn,a.mapset),sort_keys=True))
