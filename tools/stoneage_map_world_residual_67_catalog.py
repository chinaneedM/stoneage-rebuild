"""Source-side remaining 50 DAT / 17 LS2MAP asset catalog, no runtime admission.

Separate visual aliases (>99) from collision-only control aliases. Do not
mistake effective metadata or patch-to-native join for actual original pixels.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_map_world_inventory_audit import ci_result, dat_inventory, unique, require
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_floor40_qualification import collision_signatures
from tools.stoneage_map_world_residual_alias_catalog import ROOT, PINS, inspect_catalog, verified_rows
from tools.stoneage_map_world_late_alias_metadata import BASE, PINS as LATE_PINS, PATCH, FIELDS, PAIR_FIELDS, NATIVE_FIELDS, inspect
from tools.stoneage_map_world_real_start_smoke import verify_missing_images
from tools.stoneage_map_world_gap_assets import verify_equivalent
from tools.stoneage_dat_probe import parse_dat

SERVER_SEED="research/recovered/STONEAGE-MAP-WORLD-SERVER-17-GAP-EXTRACT-20261219.json"
SERVER_BLOB="a86e80e8540ef7ba8f6bc6f375933ce60d087021"


def partition(census, seed):
    clients={r["floor"]:r for r in census["outside_client"] if r["client_hit_sha256"] is None}
    servers={r["floor"]:r for r in seed["rows"]}
    expected={r["floor"]:r for r in census["outside_server_only"]}
    require(len(clients)==50 and len(servers)==17 and not clients.keys()&servers.keys(),"residual partition")
    require(seed["job_id"]==155830576825 and seed["pr"]==1042,"server receipt identity")
    require(all(f!=147 and len(expected[f]["copies"])==1 and
                expected[f]["copies"][0]["sha256"]==r["source_sha256"] and r["missing_pixels"]
                for f,r in servers.items()),"server gap identity")
    require(len(set().union(*(r["missing_pixels"] for r in servers.values())))==463,"server gap union")
    return clients,servers


def source_client_rows(client,adrn,real,palette,expected):
    dat,_,_,_=dat_inventory()
    files=unique((p.name.casefold(),p) for p in client.iterdir() if p.is_file() and p.suffix.casefold()==".dat")
    rows=[];requests=[];absent=set()
    raw=adrn.read_bytes()
    for f,prior in sorted(expected.items()):
        path=files[f"{f}.dat"]
        size,digest,_,geometry=dat[f]
        data=path.read_bytes()
        require((len(data),sha256(data).hexdigest())==(size,digest),"DAT pin")
        w,h,t,p,e=parse_dat(path)
        require([w,h]==geometry and len(t)==len(p)==len(e)==w*h,"DAT geometry")
        aliases={v for v in set(t)|set(p) if v>99 or 60<=v<=79}
        hits,_=collision_signatures(raw,aliases)
        missing=aliases-hits.keys()
        conflicts={k for k in aliases if len(hits.get(k,()))>1}
        require((len(missing),len(conflicts))==(prior["missing_count"],prior["conflict_count"]),
                "collision source replay")
        absent.update(missing)
        visual={v for v in set(t)|set(p) if v>99}
        requests.append(dict(floor_id=f,missing_image_aliases=sorted(visual),client_crosswalk_required=False))
        rows.append(dict(floor=f,source_sha256=digest,geometry=geometry,visual_alias_count=len(visual),
                         missing_collision_aliases=sorted(missing),conflicting_collision_aliases=sorted(conflicts)))
    require(absent==set(ci_result("SOURCE-CENSUS")["absent_aliases"]),"client absent union drift")
    wanted={k for r in requests for k in r["missing_image_aliases"]}
    q=verify_missing_images(dict(missing_distinct_aliases=len(wanted),visual_gap_details=requests),adrn,real,palette)
    strict={r["alias"] for r in q["records"] if r["status"]=="strict"}
    equivalent=set(verify_equivalent(adrn,real,palette))&wanted
    require(not strict&equivalent,"strict/equivalent overlap")
    for r,req in zip(rows,requests):
        require(r["floor"]==req["floor_id"],"request order")
        r["missing_pixels"]=sorted(set(req["missing_image_aliases"])-strict-equivalent)
    return rows,dict(strict_aliases=len(strict),equivalent_aliases=sorted(equivalent),
                     status_counts=q["status_counts"],client_absent_collision_count=len(absent))


def catalog_screen(clients,servers):
    wanted=set().union(*(set(r["missing_pixels"])|set(r["missing_collision_aliases"]) for r in clients),
                       *(set(r["missing_pixels"]) for r in servers))
    require(bool(wanted),"empty source gap")
    catalogs={}
    for v,(directory,ap,cp,ac,cc) in PINS.items():
        catalogs[v]=inspect_catalog(ROOT/"research/recovered"/directory,ap,cp,ac,cc,wanted)
    later=inspect(verified_rows(ROOT/PATCH,LATE_PINS["patch"],FIELDS),
                  verified_rows(BASE/"PAIRS-R1.tsv.gz",LATE_PINS["pairs"],PAIR_FIELDS),
                  verified_rows(BASE/"NATIVE-R1.tsv.gz",LATE_PINS["native"],NATIVE_FIELDS),
                  wanted=sorted(wanted))
    available={v:{r["alias"] for r in rows if r["status"]=="CROSS_VERSION_EFFECTIVE_ALIAS_CANDIDATE"}
               for v,rows in catalogs.items()}
    available["TW85_PATCH_JOIN"]={r["alias"] for r in later["rows"] if r["candidates"]}
    union=set().union(*available.values())
    def classify(r):
        v=set(r["missing_pixels"])
        c=set(r.get("missing_collision_aliases",()))
        return dict(floor=r["floor"],visual_gap_count=len(v),collision_gap_count=len(c),
                    visual_missing_all=sorted(v-union),collision_missing_all=sorted(c-union),
                    complete_visual_catalogs=[k for k,a in available.items() if v<=a],
                    complete_collision_catalogs=[k for k,a in available.items() if c<=a],
                    visual_union_candidate=v<=union,collision_union_candidate=c<=union)
    # Emit compact exact match membership, not huge per-record duplicated metadata.
    return dict(requested=sorted(wanted),found_by_catalog={k:sorted(v) for k,v in available.items()},
                missing_all_catalogs=sorted(wanted-union),
                client_rows=[classify(r) for r in clients],server_rows=[classify(r) for r in servers],
                tw85_native_only_aliases_scanned=False,physical_duplicate_inventory_verified=False,
                later_pixels_redecoded=False,cross_version_collision_equivalence_verified=False)


def run(client,adrn,real,palette):
    seed=json.loads(pinned(ROOT/SERVER_SEED,SERVER_BLOB))
    clients,servers=partition(ci_result("SOURCE-CENSUS"),seed)
    rows,stats=source_client_rows(client,adrn,real,palette,clients)
    return dict(schema="stoneage.map-world.residual-67-catalog.r1",client_source_rows=rows,
                server_source_rows=list(servers.values()),source_stats=stats,
                screening=catalog_screen(rows,list(servers.values())),
                held_147=True,actual_arrivals=[],production_topology_changed=False,raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("client","adrn","real","palette"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.client,a.adrn,a.real,a.palette),sort_keys=True))
