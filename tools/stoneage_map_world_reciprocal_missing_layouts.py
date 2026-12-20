"""Extend reciprocal layout source search outside the residual-170 scope.

Pinned later files, original DAT, strict parser. Invalid sources remain held.
No official or active route admission.
"""
import argparse
from collections import defaultdict,Counter
from hashlib import sha1,sha256
import json
from pathlib import Path
import struct
from zipfile import ZipFile
from tools.stoneage_map_world_inventory_audit import ROOT,require,unique,dat_inventory
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_eden_race_local_layout import SOURCE,diff_window
from tools.stoneage_server_static_map import parse_ls2map

FILES=[[7100,"EDEN/earth/7100","6696fb69d3b24f229941f6dd8042f531e5ce14a5",40044],[7106,"EDEN/earth/7106","0c9282fd19ade82e98b8eecac7b56f3d95d37a3e",844],[7108,"EDEN/earth/7108","fc58f0ab4e6b899250c5d5364644c06393de3b48",1544],[7110,"EDEN/earth/7110","5154b635e885392ccfc9320a9e820b32c412bcde",844],[7118,"EDEN/earth/7118","ceaf148769897d42b09a5eb029399b81320097e8",9644],[7122,"EDEN/earth/7122","3c980e8d3bc039e64937456e5a675cf53ab675bb",944],[7123,"EDEN/earth/7123","107d24419e407273c717c8e8a5486f2cf0323f89",620],[7124,"EDEN/earth/7124","bf5d80d924bd054479abe476f5f3ba3848111dc8",944],[7125,"EDEN/earth/7125","51f4ab1a2cc4265078032506a666b62ec0251600",1004],[7126,"EDEN/earth/7126","a7c7eeed4200366559f89088197fd1334b889737",684],[7127,"EDEN/earth/7127","d914ba710cfcf45051cd27b201bdfebea1556945",620],[60063,"EDEN/eden/dungeon/60063","032ad14752ad25f7ac0bad8697573699af7a9127",32444],[60066,"EDEN/eden/dungeon/60066","71f0046eb5c0a24cfbb143d383c5c260b8dda7ed",14444],[60032,"EDEN/edenpark/dungeon/60032","040fa941ce6599a054f96fe8322fe5f9a78b429f",2544],[3015,"EDEN/fuck/3015","b3a6f42f25fadd92eba26098054e2795cf00afe4",1244],[7200,"EDEN/water/7200","d653163b88bda2c1a5337ca4aca8cf4c42aefa9b",90044],[8038,"family/800/8038","7604ad8b436cad5c30964da3a1e13ae7993bfd89",1644]]
WARP="STONEAGE-MAP-WORLD-LATER-WARP-CROSSCHECK-CI-20261220.json"
IDENTITY="STONEAGE-MAP-WORLD-LATER-SERVER-IDENTITY-CI-20261220.json"

def select():
    warp=json.loads(pinned(ROOT/WARP,"0365b5dc6bcae1e2998a3e302686866c8f4c2dfa"))
    identity=json.loads(pinned(ROOT/IDENTITY,"d6906e2c2393ce86a4be4b5c570c31e2f0f3419d"))
    rows=[dict(zip(warp["row_columns"],r)) for r in warp["rows"]]
    by=defaultdict(list)
    for r in rows:by[tuple(r["origin"])].append(r)
    qualified={r["floor"] for r in identity["result"]["rows"] if any(
        c["relation"] in ("EXACT_TWO_PLANES","SAME_DIMENSION_DIFFERENT_PLANES")
        for c in r["server_candidates"])}
    selected=[]
    for r in rows:
        a,b=map(tuple,(r["origin"],r["destination"]))
        if a[0]==b[0] or len(by[a])!=1 or len(by[b])!=1:continue
        q=by[b][0]
        if tuple(q["destination"])!=a or r["both_endpoints_exact_later_layouts"]:continue
        if {a[0],b[0]}<=qualified:continue
        if r["flags"]!=["NONE","NULL","NULL"] or q["flags"]!=r["flags"] or r["original_same_geometry_lines"] or q["original_same_geometry_lines"]:continue
        require(r["later_reverse_geometry_present"] and q["later_reverse_geometry_present"],"reverse identity")
        selected.append(r)
    targets={p[0] for r in selected for p in (r["origin"],r["destination"])}-qualified
    require(len(selected)==128 and targets=={r[0] for r in FILES} and len(targets)==17,"scope")
    return warp,selected,targets

def audit(client,archive):
    warp,selected,targets=select()
    valid,_,_,_=dat_inventory()
    points=defaultdict(set)
    for r in selected:
        for p in (r["origin"],r["destination"]):
            if p[0] in targets:points[p[0]].add(tuple(p))
    paths=unique((p.name.casefold(),p) for p in client.iterdir() if p.is_file())
    results=[]
    with ZipFile(archive) as z:
        for f,path,blob,size in sorted(FILES):
            raw=paths[f"{f}.dat"].read_bytes()
            nbytes,digest,_,(w,h)=valid[f]
            require(len(raw)==nbytes and sha256(raw).hexdigest()==digest and
                struct.unpack_from("<II",raw)==(w,h),"original DAT identity")
            n=w*h
            p=struct.unpack_from(f"<{3*n}H",raw,8)
            visual=(p[:n],p[n:2*n])
            for _,x,y in points[f]:
                i=y*w+x
                c=warp["dat_points"][f"{f},{x},{y}"]
                require(c["dat_sha256"]==digest and [p[i],p[n+i],p[2*n+i]]==
                    [c["tile"],c["object"],c["event"]],"original endpoint receipt")
            data=z.read(SOURCE+path)
            require(len(data)==size and sha1(b"blob %d"%len(data)+bytes(1)+data).hexdigest()==blob,
                    "later source identity")
            row=dict(floor=f,path=path,git_blob=blob,dat_sha256=digest,geometry=[w,h],
                source_bytes=size,source_sha256=sha256(data).hexdigest(),endpoints=[])
            try:m=parse_ls2map(data)
            except ValueError:
                row.update(status="INVALID_LS2MAP",magic_exact=data.startswith(b"LS2MAP"),
                    embedded_floor=struct.unpack_from(">H",data,6)[0] if len(data)>=8 else None,
                    declared_geometry=list(struct.unpack_from(">HH",data,40)) if len(data)>=44 else None)
                results.append(row);continue
            if (m.floor_id,m.width,m.height)!=(f,w,h):
                row.update(status="IDENTITY_OR_GEOMETRY_MISMATCH",embedded_floor=m.floor_id,
                           declared_geometry=[m.width,m.height]);results.append(row);continue
            later=(m.tile_ids,m.object_ids)
            total=diff_window(w,h,visual,later,0,0,max(w,h))
            row.update(status="EXACT_TWO_PLANES" if total["exact"] else "SAME_DIMENSION_DIFFERENT_PLANES",
                       global_diff=total,endpoints=[dict(point=[f,x,y],
                           windows={str(rad):diff_window(w,h,visual,later,x,y,rad) for rad in (0,1,2,4,8)})
                           for _,x,y in sorted(points[f])])
            results.append(row)
    return dict(schema="stoneage.map-world.reciprocal-missing-layouts.r1",rows=results,
        source_records=[r["line"] for r in selected],status_counts=dict(Counter(r["status"] for r in results)),
        missing_side_endpoints=sum(len(v) for v in points.values()),
        exact_radius8_missing_side_endpoints=sum(p["windows"]["8"]["exact"] for r in results for p in r["endpoints"]),
        other_side_recheck_required=True,selected_server_variants=[],new_active_edges=0,actual_arrivals=[],
        official_deployment_verified=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--client",type=Path,required=True)
    p.add_argument("--archive",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(audit(a.client,a.archive),sort_keys=True))
