"""Audit exact original 2981 mapwarp rows against the actual 1067 startup.

Distinguish missing endpoints, nonplain flags, source conflicts, already
active geometry, and unresolved ordinary candidates. Preserve exact line
identity and independent CREATE scope. Default to the current desktop.
Use --historical-2808 only for the archived r1 comparison. No saves are changed.
"""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_inventory_audit import ROOT,require
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA,hash_file
from tools.stoneage_map_world_mapwarp_frontier import preserved,PLAIN
from tools.stoneage_map_world_1067_warp_census import signature
from tools.stoneage_versioned_world_geometry_probe import _parse_create_geometry
from tools.stoneage_map_world_start import make_facade
from tools.stoneage_singleplayer_domain import MapPosition

RECEIPT=ROOT/"STONEAGE-MAP-WORLD-30689-RETURN-CI-20261221.json"


def point(p):
    return (p.floor_id,p.x,p.y)


def audit(graph,table,raw):
    active=defaultdict(list)
    for e in graph.legacy_warps:
        if e.active:
            active[point(e.source)].append((point(e.destination),e.time_token))
    by_source=defaultdict(list)
    for row in table:
        by_source[row["origin"]].append(row)
    geometry=defaultdict(set)
    for r in raw:
        a,x,y,x2,y2,b,u,v,timed=signature(r)
        geometry[a].add((x,y,x2,y2,b,u,v,timed))
    counts=Counter();details=[];matched=set()
    for row in table:
        a,b=row["origin"],row["destination"]
        existing=active.get(a,[])
        matching=[t for t in existing if t[0]==b]
        f,x,y=a;g,u,v=b
        create=geometry[f]
        same=[r for r in create if r[:4]==(x,y,x,y) and r[4:7]==(g,u,v)]
        overlapping=[r for r in create if r[0]<=x<=r[2] and r[1]<=y<=r[3]]
        if row["flags"]==PLAIN and (b,None) in existing:
            status="ACTIVE_EXACT_PLAIN";matched.add((a,b,None))
        elif matching:
            status="ACTIVE_GEOMETRY_FLAG_REVIEW"
        elif existing:
            status="ACTIVE_SOURCE_CONFLICT"
        elif f not in graph.maps or g not in graph.maps:
            status="ENDPOINT_FLOOR_MISSING"
        elif not graph.is_valid_position(MapPosition(*a)) or not graph.is_valid_position(MapPosition(*b)):
            status="ENDPOINT_OUT_OF_BOUNDS"
        elif row["flags"]!=PLAIN:
            status="NONPLAIN_FLAGS_HELD"
        elif len({(r["destination"],r["flags"]) for r in by_source[a]})!=1:
            status="TABLE_SOURCE_CONFLICT"
        elif 130 in (f,g):
            status="FLOOR130_VARIANT_HELD"
        elif f==30689:
            status="30689_CONDITIONAL_RETURN_HELD"
        elif f==g:
            status="SAME_FLOOR_REVIEW"
        elif same and (len(overlapping)!=1 or any(r[-1] for r in same)):
            status="CLASSIC_SOURCE_CONFLICT_OR_TIME_HELD"
        elif same:
            status="CLASSIC_PLAIN_CANDIDATE"
        elif overlapping:
            status="CLASSIC_OVERLAP_HELD"
        else:
            status="TABLE_ONLY_PLAIN_CANDIDATE"
        counts[status]+=1
        if status!="ACTIVE_EXACT_PLAIN":
            details.append(dict(line=row["line"],origin=list(a),destination=list(b),
                flags=list(row["flags"]),line_sha256=row["line_sha256"],status=status,
                exact_create_count=len(same),overlapping_create_count=len(overlapping)))
    active_only=[dict(origin=list(a),destination=list(b),time_token=t)
        for a,targets in sorted(active.items()) for b,t in targets if (a,b,t) not in matched]
    require(sum(counts.values())==len(table)==2981,"source partition")
    require(counts["30689_CONDITIONAL_RETURN_HELD"] in (7,32),"30689 held scope")
    return counts,details,active_only


HISTORICAL = ROOT / "STONEAGE-MAP-WORLD-ACTIVE-SOURCE-DIFFERENCE-CI-20261221.json"
HISTORICAL_BLOB = "b9888a3aaef358fb11408e6c7d811ab891b25ce5"
CANDIDATE = "TABLE_ONLY_PLAIN_CANDIDATE"


def reconcile(previous, current, additions):
    """Account for every original row, including duplicates of one direction."""
    groups = {}
    for edge in additions:
        pair = (point(edge.source), point(edge.destination))
        require(edge.active and edge.time_token is None and pair not in groups,
                "unexpected inactive, timed or duplicate addition")
        groups[pair] = []
    require(previous["active_profile_edges"] == 2808 and
            current["active_profile_edges"] == 2808 + len(groups) and bool(groups),
            "current expansion did not advance from the historical profile")
    remaining = []
    counts = Counter(previous["counts"])
    for row in previous["non_exact_rows"]:
        pair = (tuple(row["origin"]), tuple(row["destination"]))
        if pair not in groups:
            remaining.append(row)
            continue
        require(row["status"] == CANDIDATE and tuple(row["flags"]) == PLAIN,
                "new direction is not a plain candidate")
        groups[pair].append(row["line"])
        counts[CANDIDATE] -= 1
        counts["ACTIVE_EXACT_PLAIN"] += 1
    require(all(groups.values()), "active direction without a matching source")
    require(counts[CANDIDATE] >= 0 and current["non_exact_rows"] == remaining
            and current["counts"] == dict(+counts),
            "unrelated source row or count changed")
    for field in ("maps", "original_table_rows", "original_create_rows", "active_not_exact_plain_table"):
        require(current[field] == previous[field], f"unrelated source change: {field}")
    return dict(historical_edges=previous["active_profile_edges"], added_directions=len(groups),
                matched_source_rows=sum(map(len, groups.values())),
                admitted_line_groups=sorted(groups.values()),
                remaining_candidate_lines=[r["line"] for r in remaining if r["status"] == CANDIDATE])


def run(a, *, historical_2808=False):
    prior=json.loads(RECEIPT.read_bytes())
    require(prior["head"]=="b5a96bd6de5c32769720bf83666e18029eef3802"
            and prior["job_id"]==156545332230 and prior["result"]["reference_returns_to_110"]==7
            and not prior["result"]["legitimate_birth_return_verified"],"accepted return boundary")
    require(a.bundle.stat().st_size==361255180 and hash_file(a.bundle)==CARRIER_SHA,"carrier identity")
    with TemporaryDirectory(prefix="active-source-difference-") as folder:
        args=argparse.Namespace(saves=Path(folder),client_dat_dir=a.client,npc_dir=a.npc,
            server_map_root=a.server,setup=a.setup,mapset=a.mapset,client_adrn=a.adrn,
            expansion_1067=True,expansion_carrier=a.bundle)
        facade=make_facade(args,historical_2808=historical_2808);graph=facade.coordinator.topology
        require(len(graph.maps)==1067, "expansion map extent")
        if historical_2808:
            require(len(graph.legacy_warps)==2808, "historical expansion extent")
        table=preserved(a.server/"mapwarp.txt")
        _,raw=_parse_create_geometry(a.npc,set(graph.maps))
        counts,rows,active_only=audit(graph,table,raw)
        report=dict(schema="stoneage.map-world.active-source-difference.r1",maps=len(graph.maps),
            active_profile_edges=len(graph.legacy_warps),original_table_rows=len(table),original_create_rows=len(raw),
            counts=dict(sorted(counts.items())),non_exact_rows=rows,
            active_not_exact_plain_table=active_only,
            new_active_edges=0,production_topology_changed=False,
            native_execution_verified=False,raw_assets_published=False)
        previous=json.loads(pinned(HISTORICAL, HISTORICAL_BLOB))["result"]
        if historical_2808:
            require(report==previous,"historical difference drift")
        else:
            report["schema"]="stoneage.map-world.active-source-difference.r2"
            report["delta"]=reconcile(previous,report,graph.legacy_warps[2808:])
        return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--historical-2808", action="store_true", help="replay the exact archived r1 report")
    args=p.parse_args()
    print(json.dumps(run(args,historical_2808=args.historical_2808),sort_keys=True))
