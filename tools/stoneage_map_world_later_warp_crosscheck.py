"""Compare later mapwarp configuration with preserved25 raw mapwarp and DAT cells.

Neither configuration proves deployed official routes. No warp activation.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha1,sha256
import json
from pathlib import Path
import re
import struct
from zipfile import ZipFile
from tools.stoneage_map_world_inventory_audit import ROOT, require, unique, dat_inventory
from tools.stoneage_map_world_missing_floor_audit import pinned

RECEIPT=ROOT/"STONEAGE-MAP-WORLD-LATER-SERVER-IDENTITY-CI-20261220.json"
BLOB="d6906e2c2393ce86a4be4b5c570c31e2f0f3419d"
ORIGINAL_SHA="b7b50f42efa8e5a3f740d49a8d0c01cbf994d1bb66151b16ff5b5e7c14e7595c"
LATER_BLOB="617d2d02cbf17561d0eafc379a015d949055e922"
LATER_PATH="StoneAge-1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/data/map/mapwarp.txt"

def parse(raw):
    rows=[]
    for line_no,line in enumerate(raw.splitlines(),1):
        if not line.strip():
            continue
        parts=line.split(b":")
        require(len(parts)==5,"warp source fields")
        require(all(re.fullmatch(rb"[0-9]+,[0-9]+,[0-9]+",p) for p in parts[2:4]),"warp coordinate syntax")
        a,b=(tuple(map(int,p.split(b","))) for p in parts[2:4])
        flags=tuple(p.decode("ascii","strict") for p in (parts[0],parts[1],parts[4]))
        rows.append(dict(line=line_no,origin=a,destination=b,flags=flags,line_sha256=sha256(line).hexdigest()))
    return rows

def geometry_key(r):
    return (r["origin"],r["destination"])

def config_key(r):
    return (*geometry_key(r),r["flags"])

def compare(old,later,exact):
    original_by_geometry=defaultdict(list)
    for r in old:
        original_by_geometry[geometry_key(r)].append(r)
    later_geometry={geometry_key(r) for r in later}
    records=[]
    for r in later:
        a,b=geometry_key(r)
        if not ({a[0],b[0]}&exact):
            continue
        old_refs=original_by_geometry[geometry_key(r)]
        same=[q["line"] for q in old_refs if config_key(q)==config_key(r)]
        records.append(dict(r,original_exact_config_lines=same,
            original_same_geometry_lines=[q["line"] for q in old_refs],
            original_exact_line_hash_matches=[q["line"] for q in old_refs if q["line_sha256"]==r["line_sha256"]],
            later_reverse_geometry_present=(b,a) in later_geometry,
            both_endpoints_exact_later_layouts=a[0] in exact and b[0] in exact))
    return records

def event_cells(client,records):
    valid,_,_,_=dat_inventory()
    paths=unique((p.name.casefold(),p) for p in client.iterdir() if p.is_file())
    targets=defaultdict(set)
    for r in records:
        for p in (r["origin"],r["destination"]):
            targets[p[0]].add(p)
    cells={}
    for f,points in sorted(targets.items()):
        if f not in valid:
            cells.update((p,dict(status="NO_QUALIFIED_DAT")) for p in points)
            continue
        size,digest,_,(w,h)=valid[f]
        raw=paths[str(f)+".dat"].read_bytes()
        require(len(raw)==size and sha256(raw).hexdigest()==digest and struct.unpack_from("<II",raw)==(w,h),"DAT identity")
        n=w*h
        for p in points:
            _,x,y=p
            if not(0<=x<w and 0<=y<h):
                cells[p]=dict(status="OUTSIDE_DAT",geometry=[w,h],dat_sha256=digest)
                continue
            index=y*w+x
            tile,obj,event=(struct.unpack_from("<H",raw,8+2*(k*n+index))[0] for k in range(3))
            cells[p]=dict(status="IN_DAT",geometry=[w,h],dat_sha256=digest,tile=tile,object=obj,event=event)
    return cells

def audit(client,mapwarp,archive):
    prior=json.loads(pinned(RECEIPT,BLOB))["result"]
    exact={r["floor"] for r in prior["rows"] if r["later_name_status"]=="EXACT_LAYOUT_ENCODING_UNVERIFIED"}
    require(len(exact)==73 and prior["encoding_authority_verified"] is False,"layout evidence scope")
    raw=mapwarp.read_bytes()
    require(sha256(raw).hexdigest()==ORIGINAL_SHA,"original mapwarp identity")
    old=parse(raw)
    with ZipFile(archive) as z:
        raw=z.read(LATER_PATH)
    require(len(raw)==202465 and sha1(b"blob %d"%len(raw)+bytes(1)+raw).hexdigest()==LATER_BLOB,"later mapwarp identity")
    later=parse(raw)
    require(len(old)==2981 and len(later)==5457,"mapwarp record extent")
    records=compare(old,later,exact)
    require(len(records)==505,"later target record scope")
    cells=event_cells(client,records)
    for r in records:
        r["source_dat_cell"]=cells[r["origin"]]
        r["destination_dat_cell"]=cells[r["destination"]]
    counts=dict(Counter("EXACT_CONFIG" if r["original_exact_config_lines"] else
                        "GEOMETRY_ONLY" if r["original_same_geometry_lines"] else
                        "NO_ORIGINAL_MAPWARP_GEOMETRY" for r in records))
    return dict(schema="stoneage.map-world.later-warp-crosscheck.r1",rows=records,
        original_count=len(old),later_count=len(later),target_floors=len(exact),counts=counts,
        both_endpoints_exact=sum(r["both_endpoints_exact_later_layouts"] for r in records),
        reverse_geometry_present=sum(r["later_reverse_geometry_present"] for r in records),
        unique_dat_points=len(cells),dat_point_status=dict(Counter(v["status"] for v in cells.values())),
        event_semantics_verified=False,collision_verified=False,official_deployment_verified=False,
        new_active_edges=0,actual_arrivals=[],raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("client","mapwarp","archive"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(audit(a.client,a.mapwarp,a.archive),sort_keys=True))
