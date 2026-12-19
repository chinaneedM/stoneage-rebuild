"""Requalify actual PC source bytes for the ten cross-version numeric tokens.
No payload retention, runtime membership, event interpretation or invented edges.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_tw85_map_payload import parse, report

ROOT=Path(__file__).resolve().parents[1]
TW85="research/recovered/STONEAGE-TW85-MAP-PAYLOAD-STRUCTURE-R1.json"
TW85_BLOB="7b9233aa3876c6a0f3b2b3699964ac5d7f4d94cb"
LATER={1214,1215,7503,8216,9000,61000,61100}
DEC={8008,8100,8101}
DEC_SHA="5f7f58e0d26d596e926a7d551d7c24e8a9a27824d5bdc53be3955b19b0e13abc"

def row(path,number,scope):
    raw=path.read_bytes()
    p=parse(raw)
    return dict(numeric_token=number,source_scope=scope,bytes=len(raw),
                sha256=sha256(raw).hexdigest(),geometry=[p["width"],p["height"]],
                planes=[dict(ordinal=x["ordinal"],sha256=x["sha256"],bytes=x["bytes"],
                             distinct_values=x["distinct_values"],nonzero_cells=x["nonzero_cells"])
                        for x in p["planes"]],native_collision_verified=False,
                authenticated_deployed_floor=False)

def inspect(tw85,dec_root,dec_carrier):
    require(sha256(dec_carrier.read_bytes()).hexdigest()==DEC_SHA,"December carrier identity")
    old=json.loads(pinned(ROOT/TW85,TW85_BLOB))
    actual=report(tw85)
    require(actual["files"]==old["files"],"all 42 original TW85 cache metadata mismatch")
    rows=[]
    by_token={x["filename_numeric_token"]:x for x in old["files"]}
    for number in sorted(LATER):
        pin=by_token[number]
        r=row(tw85/pin["path"],number,"TW85_PRESERVED_MSI_CACHE")
        require(r["sha256"]==pin["sha256"] and r["geometry"]==[pin["width"],pin["height"]],
                "TW85 new token identity")
        rows.append(r)
    for number in sorted(DEC):
        matches=[p for p in dec_root.rglob("*") if p.is_file() and p.name.casefold()==str(number)+".dat"]
        require(len(matches)==1,"December exclusive numeric file identity")
        rows.append(row(matches[0],number,"DEC2003_ARCHIVED_MAP_PACKAGE"))
    return dict(schema="stoneage.map-world.cross-version-original-ten.r1",
                tw85_original_42_file_metadata_replayed=True,dec2003_carrier_sha256=DEC_SHA,
                original_files_verified=len(rows),rows=rows,raw_assets_published=False,
                native_collision_verified=False,all_deployed_floors_authenticated=False,
                new_active_edges=0,new_runtime_maps=0,actual_arrivals=[])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("tw85","dec-root","dec-carrier"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(inspect(a.tw85,a.dec_root,a.dec_carrier),sort_keys=True))
