"""Exact original DAT event-plane versus preserved mapwarp endpoint audit.

An event marker is not a destination or proof of executable server behavior.
The three descendant headers motivate the type mask; no later route is added.
Only numeric derived counts and the 817 marker coordinates are reported.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from tools.stoneage_dat_probe import parse_dat
from tools.stoneage_map_world_inventory_audit import dat_inventory, require, unique
from tools.stoneage_map_world_mapwarp_frontier import preserved
from tools.stoneage_map_world_later_warp_crosscheck import event_cells
from tools.stoneage_map_world_missing_floor_audit import pinned

ROOT=Path(__file__).resolve().parents[1]/"research/recovered"
PRIOR=ROOT/"STONEAGE-MAP-WORLD-PRESERVED-817-EXIT-20261221.json"
TYPE_MASK=0x0fff
WARP_TYPE=3
HEADER_LINEAGES=(
    ("BismarckDD/Stoneage","2f736808ff4361f5429ee919b718c88fabb60346",
     "client/stoneage/systeminc/map.h","f0f570834aae92f760943ba98b4d9a87a05d0971"),
    ("Signally190/sking-sacli","40cb67ef090ebc0cffd57ca947871bdfd0b18331",
     "systeminc/map.h","581dbc049271e0be48cbf51317f4b31fdfda1edd"),
    ("anson1788/stoneage","1997fc20456dbda36d181b9680ae10bed2e9cdf9",
     "石器时代8.5客户端最新源代码/石器源码/systeminc/map.h","870bf64a0afcde8462c3d171d72259d8d781be64"),
)


def incidence(rows):
    incoming=defaultdict(list)
    outgoing=defaultdict(list)
    for r in rows:
        outgoing[tuple(r["origin"])].append(r["line"])
        incoming[tuple(r["destination"])].append(r["line"])
    return incoming,outgoing


def endpoint_kind(point,incoming,outgoing):
    return ("BOTH" if point in incoming and point in outgoing else
            "IN_ONLY" if point in incoming else "OUT_ONLY" if point in outgoing else "NO_TABLE_ENDPOINT")


def summary(rows,cells):
    out={}
    for side in ("origin","destination"):
        counts=Counter()
        exact=Counter()
        for r in rows:
            cell=cells[r[side]]
            status=cell["status"]
            if status!="IN_DAT":
                counts[status]+=1
                continue
            event=cell["event"]
            counts["TYPE_"+str(event&TYPE_MASK)]+=1
            exact[str(event)]+=1
        require(sum(counts.values())==len(rows),"endpoint accounting")
        out[side]=dict(record_count=len(rows),type_counts=dict(counts),exact_value_counts=dict(exact))
    return out


def qualified_paths(client):
    return unique((p.name.casefold(),p) for p in client.iterdir() if p.is_file())


def floor_markers(paths,f,valid,incoming,outgoing):
    key=str(f)+".dat"
    require(key in paths,"qualified DAT missing: "+key)
    path=paths[key]
    size,digest,_,geometry=valid[f]
    raw=path.read_bytes()
    require(len(raw)==size and sha256(raw).hexdigest()==digest,"DAT identity")
    w,h,_,_,events=parse_dat(path)
    require((w,h)==tuple(geometry) and len(events)==w*h,"DAT geometry")
    points=[]
    counts=Counter()
    types=Counter()
    for i,event in enumerate(events):
        types[str(event&TYPE_MASK)]+=1
        if event&TYPE_MASK!=WARP_TYPE:
            continue
        point=(f,i%w,i//w)
        kind=endpoint_kind(point,incoming,outgoing)
        counts[kind]+=1
        if f==817:
            points.append(dict(point=point,event=event,kind=kind,
                               incoming=incoming.get(point,[]),outgoing=outgoing.get(point,[])))
    return dict(floor=f,dat_sha256=digest,geometry=[w,h],event_type_counts=dict(types),
                type3_marker_count=sum(counts.values()),marker_table_incidence=dict(counts),points=points)


def audit(client,mapwarp):
    rows=preserved(mapwarp)
    incoming,outgoing=incidence(rows)
    valid,_,_,_=dat_inventory()
    cells=event_cells(client,rows)
    counts=summary(rows,cells)
    paths=qualified_paths(client)
    floors=[floor_markers(paths,f,valid,incoming,outgoing) for f in (117,200,300,817)]
    f=floors[-1]
    prior=json.loads(PRIOR.read_bytes())
    require(prior["schema"]=="stoneage.map-world.preserved-817-exit.r1"
            and prior["ordinary_return_verified"] is False,"prior evidence boundary")
    require(f["type3_marker_count"]>=prior["client_49155_total"]==20
            and sum(p["event"]==49155 for p in f["points"])==20,"817 event count")
    points={tuple(p["point"]):p for p in f["points"]}
    require(points[tuple(prior["landing"])]["incoming"]==list(range(2930,2935))
            and points[tuple(prior["other_reachable_event"])]["event"]==49155
            and all(p[0]!=817 for p in outgoing),"817 prior source drift")
    require(all(p["kind"] in ("IN_ONLY","NO_TABLE_ENDPOINT") for p in f["points"]),
            "unexpected original 817 outgoing record")
    return dict(schema="stoneage.map-world.817-event-plane-audit.r1",
                original_table_rows=len(rows),unique_endpoints=len(cells),endpoint_counts=counts,
                floors=floors,header_lineages=HEADER_LINEAGES,
                descendant_type_interpretation_only=True,scripted_event_semantics_verified=False,
                original_817_outgoing_table_rows=0,ordinary_return_verified=False,
                actual_arrivals=[],new_active_edges=0,raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--client",type=Path,required=True)
    p.add_argument("--mapwarp",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(audit(a.client,a.mapwarp),sort_keys=True))
