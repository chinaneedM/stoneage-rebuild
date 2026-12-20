"""Batch local layout screen for later reciprocal routes with nonexact global layouts.

All available qualified copies are compared separately. No variant selection,
new route, historical deployment inference or raw asset publication.
"""
import argparse
from collections import defaultdict
from hashlib import sha1,sha256
import json
from pathlib import Path
import struct
from zipfile import ZipFile
from tools.stoneage_map_world_inventory_audit import ROOT,require,unique
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_eden_race_local_layout import SOURCE,diff_window
from tools.stoneage_server_static_map import parse_ls2map

WARP="STONEAGE-MAP-WORLD-LATER-WARP-CROSSCHECK-CI-20261220.json"
IDENTITY="STONEAGE-MAP-WORLD-LATER-SERVER-IDENTITY-CI-20261220.json"
QUALIFIED={"EXACT_TWO_PLANES","SAME_DIMENSION_DIFFERENT_PLANES"}

def select(warp,identity):
    rows=[dict(zip(warp["row_columns"],r)) for r in warp["rows"]]
    by=defaultdict(list)
    for r in rows:by[tuple(r["origin"])].append(r)
    floors={r["floor"]:r for r in identity["result"]["rows"]}
    def available(f):
        return any(c["relation"] in QUALIFIED for c in floors.get(f,{}).get("server_candidates",[]))
    strict=[]
    for r in rows:
        a,b=map(tuple,(r["origin"],r["destination"]))
        if a[0]==b[0] or len(by[a])!=1 or len(by[b])!=1:continue
        reverse=by[b][0]
        if tuple(reverse["destination"])!=a:continue
        if (r["flags"]!=["NONE","NULL","NULL"] or reverse["flags"]!=r["flags"]
            or r["original_same_geometry_lines"] or reverse["original_same_geometry_lines"]):continue
        require(r["later_reverse_geometry_present"] and reverse["later_reverse_geometry_present"],"reverse receipt")
        strict.append(r)
    require(len(strict)==278,"strict reciprocal extent")
    remaining=[r for r in strict if not r["both_endpoints_exact_later_layouts"]]
    require(len(remaining)==232,"remaining extent")
    selected=[r for r in remaining if all(available(p[0]) for p in (r["origin"],r["destination"]))]
    points={tuple(p) for r in selected for p in (r["origin"],r["destination"])}
    used={p[0] for p in points}
    require(len(selected)==len(points)==104 and len(used)==28,"selected scope")
    require(len({tuple(sorted((r["origin"][0],r["destination"][0]))) for r in selected})==19,"floor pair scope")
    return selected,points,{f:floors[f] for f in used}

def load():
    warp=json.loads(pinned(ROOT/WARP,"0365b5dc6bcae1e2998a3e302686866c8f4c2dfa"))
    identity=json.loads(pinned(ROOT/IDENTITY,"d6906e2c2393ce86a4be4b5c570c31e2f0f3419d"))
    return warp,select(warp,identity)

def audit(client,archive):
    warp,(records,points,expected)=load()
    byfloor=defaultdict(set)
    for f,x,y in points:byfloor[f].add((x,y))
    paths=unique((p.name.casefold(),p) for p in client.iterdir() if p.is_file())
    output=[]
    with ZipFile(archive) as z:
        for f,xy in sorted(byfloor.items()):
            r=expected[f];raw=paths[f"{f}.dat"].read_bytes()
            require(sha256(raw).hexdigest()==r["dat_sha256"],"DAT SHA")
            w,h=struct.unpack_from("<II",raw);n=w*h
            require([w,h]==r["geometry"] and len(raw)==8+6*n,"DAT dimensions")
            p=struct.unpack_from(f"<{3*n}H",raw,8);visual=(p[:n],p[n:2*n])
            candidates=[]
            for c in r["server_candidates"]:
                if c["relation"] not in QUALIFIED:continue
                v=z.read(SOURCE+c["path"])
                require(sha1(b"blob %d"%len(v)+bytes(1)+v).hexdigest()==c["git_blob"]
                        and sha256(v).hexdigest()==c["payload_sha256"],"later copy identity")
                m=parse_ls2map(v)
                require((m.floor_id,m.width,m.height)==(f,w,h),"later geometry")
                later=(m.tile_ids,m.object_ids)
                total=diff_window(w,h,visual,later,0,0,max(w,h))
                require(total["exact"]==(c["relation"]=="EXACT_TWO_PLANES"),"global relation")
                endpoint=[]
                for x,y in sorted(xy):
                    i=y*w+x;prior=warp["dat_points"][f"{f},{x},{y}"]
                    require([p[i],p[n+i],p[2*n+i]]==[prior["tile"],prior["object"],prior["event"]],"endpoint receipt")
                    endpoint.append(dict(point=[f,x,y],event=p[2*n+i],
                        windows={str(rad):diff_window(w,h,visual,later,x,y,rad) for rad in (0,1,2,4,8)}))
                candidates.append(dict(path=c["path"],git_blob=c["git_blob"],global_diff=total,endpoints=endpoint))
            require(candidates,"no qualified copy")
            output.append(dict(floor=f,dat_sha256=r["dat_sha256"],candidates=candidates))
    exact={rad:set() for rad in ("0","1","2","4","8")}
    for row in output:
        for rad in exact:
            each=[{tuple(p["point"]) for p in c["endpoints"] if p["windows"][rad]["exact"]}
                  for c in row["candidates"]]
            exact[rad].update(set.intersection(*each))
    summary={rad:dict(endpoints=len(ps),directed_records=sum(tuple(r["origin"]) in ps and
             tuple(r["destination"]) in ps for r in records)) for rad,ps in exact.items()}
    return dict(schema="stoneage.map-world.reciprocal-local-layout-batch.r1",rows=output,
                selected_records=[r["line"] for r in records],summary_all_qualified_copies=summary,
                selected_server_variants=[],collision_verified=False,official_deployment_verified=False,
                raw_assets_published=False,new_active_edges=0,actual_arrivals=[])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--client",type=Path,required=True)
    p.add_argument("--archive",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(audit(a.client,a.archive),sort_keys=True))
