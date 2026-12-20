"""Source-bound local layout comparison for the Eden race facility.

Local visual agreement does not prove collision, entry semantics, or deployment.
"""
import argparse
from hashlib import sha1,sha256
import json
from pathlib import Path
import struct
from zipfile import ZipFile
from tools.stoneage_map_world_inventory_audit import ROOT,require,unique
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_server_static_map import parse_ls2map

SOURCE="StoneAge-1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/data/map/"
CENTERS={7000:((87,134),(87,135)),7005:((0,25),(0,26))}
IDENTITY="STONEAGE-MAP-WORLD-LATER-SERVER-IDENTITY-CI-20261220.json"
WARP="STONEAGE-MAP-WORLD-LATER-WARP-CROSSCHECK-CI-20261220.json"

def diff_window(w,h,client,server,x,y,radius):
    require(0<=x<w and 0<=y<h and radius>=0,"window center")
    rect=[max(0,x-radius),max(0,y-radius),min(w-1,x+radius),min(h-1,y+radius)]
    indices=[j*w+i for j in range(rect[1],rect[3]+1) for i in range(rect[0],rect[2]+1)]
    tile=sum(client[0][i]!=server[0][i] for i in indices)
    obj=sum(client[1][i]!=server[1][i] for i in indices)
    return dict(rect=rect,cells=len(indices),tile_diff=tile,object_diff=obj,
                any_diff=sum(any(client[k][i]!=server[k][i] for k in (0,1)) for i in indices),
                exact=not(tile or obj))

def inspect_floor(f,raw,server_raw,expected,points):
    require(sha256(raw).hexdigest()==expected["dat_sha256"],"historical DAT hash")
    c=expected["server_candidates"]
    require(len(c)==1,"single candidate scope")
    c=c[0]
    require(sha1(b"blob %d"%len(server_raw)+bytes(1)+server_raw).hexdigest()==c["git_blob"]
            and sha256(server_raw).hexdigest()==c["payload_sha256"],"later server identity")
    w,h=struct.unpack_from("<II",raw);n=w*h
    require(len(raw)==8+6*n and [w,h]==expected["geometry"],"DAT extent")
    p=struct.unpack_from(f"<{3*n}H",raw,8)
    visual=(p[:n],p[n:2*n])
    s=parse_ls2map(server_raw)
    require((s.floor_id,s.width,s.height)==(f,w,h),"server floor geometry")
    later=(s.tile_ids,s.object_ids)
    total=diff_window(w,h,visual,later,0,0,max(w,h))
    require(total["exact"]==(c["relation"]=="EXACT_TWO_PLANES"),"prior layout relation")
    rows=[]
    for x,y in CENTERS[f]:
        i=y*w+x
        prior=points[f"{f},{x},{y}"]
        require([p[i],p[n+i],p[2*n+i]]==[prior["tile"],prior["object"],prior["event"]]
                and prior["dat_sha256"]==expected["dat_sha256"],"prior endpoint receipt")
        diffs=[(j%w,j//w) for j in range(n) if any(visual[k][j]!=later[k][j] for k in (0,1))]
        rows.append(dict(point=[x,y],client_event=p[2*n+i],
            nearest_visual_difference_manhattan=min((abs(x-u)+abs(y-v) for u,v in diffs),default=None),
            windows={str(rad):diff_window(w,h,visual,later,x,y,rad) for rad in (0,1,2,4,8)}))
    return dict(floor=f,geometry=[w,h],dat_sha256=expected["dat_sha256"],
                later_git_blob=c["git_blob"],global_diff=total,endpoints=rows)

def audit(client,archive):
    identity=json.loads(pinned(ROOT/IDENTITY,"d6906e2c2393ce86a4be4b5c570c31e2f0f3419d"))["result"]
    warp=json.loads(pinned(ROOT/WARP,"0365b5dc6bcae1e2998a3e302686866c8f4c2dfa"))
    targets={r["floor"]:r for r in identity["rows"] if r["floor"] in CENTERS}
    require(set(targets)==set(CENTERS),"target extent")
    routes=[dict(zip(warp["row_columns"],r)) for r in warp["rows"] if r[0] in (686,687,688,689)]
    require([(r["origin"],r["destination"]) for r in routes]==[
        ([7000,87,134],[7005,0,25]),([7005,0,25],[7000,87,134]),
        ([7000,87,135],[7005,0,26]),([7005,0,26],[7000,87,135])],"race config coordinates")
    files=unique((p.name.casefold(),p) for p in client.iterdir() if p.is_file())
    with ZipFile(archive) as z:
        result=[inspect_floor(f,files[f"{f}.dat"].read_bytes(),
                z.read(SOURCE+r["server_candidates"][0]["path"]),r,warp["dat_points"])
                for f,r in sorted(targets.items())]
    return dict(schema="stoneage.map-world.eden-race-local-layout.r1",rows=result,
                source_config_lines=[686,687,688,689],historical_guide_point=[7000,87,135],
                december_archive_reextracted=False,collision_verified=False,event_semantics_verified=False,
                original_direction_authenticated=False,official_deployment_verified=False,
                raw_assets_published=False,new_active_edges=0,actual_arrivals=[])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--client",type=Path,required=True)
    p.add_argument("--archive",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(audit(a.client,a.archive),sort_keys=True))
