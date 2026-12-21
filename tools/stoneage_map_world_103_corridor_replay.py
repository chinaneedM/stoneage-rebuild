"""Isolated replay of the 34 original classic 10301–10308 warp records.

Reparse exact source geometry, check current 1067 topology, and use two
independent reference facades with a temporary overlay. The original server
mapwarp table is an independent source, not silently substituted. No
legitimate external ingress, native original server or new active edge claim.
"""
import argparse
from collections import deque
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_inventory_audit import ROOT, require
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_1067_warp_census import inspect
from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA, hash_file
from tools.stoneage_map_world_mapwarp_frontier import preserved, PLAIN
from tools.stoneage_map_world_r3_probe_stack import extended, overlay
from tools.stoneage_map_world_start import facade_from_stack, make_facade
from tools.stoneage_map_world_preserved_corridors import crossings, replay, save
from tools.stoneage_singleplayer_domain import MapPosition

SCOPE=set(range(10301,10309))
RECEIPT=ROOT/"STONEAGE-MAP-WORLD-1067-WARP-CENSUS-CI-20261220.json"
BLOB="9a2485eb8907297a3b7cb40d4fa094b638024dff"


def selected(report):
    rows=[r for r in report["rows"] if r["source"][0] in SCOPE or r["destination"][0] in SCOPE]
    # Same-floor references are not ordinary inter-floor edges.
    rows=[r for r in rows if r["status"]=="ORDINARY_GEOMETRY_CANDIDATE"]
    require(len(rows)==34 and all(r["source"][0] in SCOPE and r["destination"][0] in SCOPE
                 and r["source"][1:3]==r["source"][3:5] and not r["timed"]
                 and r["competing_signatures"]==1 and r["static_allowed_approaches"]>0 for r in rows),
            "original candidate scope")
    result=[dict(line=r["scan_placement"],origin=tuple(r["source"][:3]),destination=tuple(r["destination"]))
            for r in rows]
    pairs={(r["origin"],r["destination"]) for r in result}
    require(len(pairs)==len({a for a,b in pairs})==34 and all((b,a) in pairs for a,b in pairs),
            "reciprocal source geometry")
    return result


def chain(routes,start,goals):
    queue=deque([(start,())]);seen={start}
    while queue:
        at,steps=queue.popleft()
        if at in goals:
            return steps
        for nxt in sorted(routes[at]):
            if nxt not in seen:
                seen.add(nxt);queue.append((nxt,steps+(nxt,)))
    return None


def run(a):
    require(a.bundle.stat().st_size==361255180 and hash_file(a.bundle)==CARRIER_SHA,"carrier identity")
    old=json.loads(pinned(RECEIPT,BLOB))["result"]
    expected=selected(old)
    with TemporaryDirectory(prefix="103-corridors-") as folder:
        args=argparse.Namespace(saves=Path(folder),client_dat_dir=a.client,npc_dir=a.npc,
            server_map_root=a.server,setup=a.setup,mapset=a.mapset,client_adrn=a.adrn,
            expansion_1067=True,expansion_carrier=a.bundle)
        actual=make_facade(args)
        graph=actual.coordinator.topology
        require(len(graph.maps)==1067 and len(graph.legacy_warps)==2771,"current runtime topology")
        actual_sources={tuple((e.source.floor_id,e.source.x,e.source.y)) for e in graph.legacy_warps if e.active}
        require(not any(r["origin"] in actual_sources for r in expected),"already-active candidate")
        del actual
        base_stack=extended(args)
        report=inspect(base_stack,a.npc)
        require(selected(report)==expected,"original source candidate drift")
        table=preserved(a.server/"mapwarp.txt")
        comparisons=[]
        for r in expected:
            matches=[v for v in table if v["origin"]==r["origin"]]
            comparisons.append(dict(scan_placement=r["line"],mapwarp_matches=[
                dict(line=v["line"],destination=list(v["destination"]),plain=v["flags"]==PLAIN) for v in matches],
                exact_plain=any(v["destination"]==r["destination"] and v["flags"]==PLAIN for v in matches),
                conflicting=any(v["destination"]!=r["destination"] or v["flags"]!=PLAIN for v in matches)))
        first=facade_from_stack(overlay(base_stack,expected),args)
        second=facade_from_stack(overlay(extended(args),expected),args)
        control=facade_from_stack(base_stack,args)
        require(first.coordinator.stack.collision_router is not second.coordinator.stack.collision_router,
                "independent overlay router")
        records,sessions,routes=crossings(control,first,second,expected)
        require(len(records)==34 and all(r["reentry"]=="RECIPROCAL" for r in records.values()),
                "reciprocal runtime drift")
        for at,links in routes.items():
            for nxt,path in links.items():
                require(replay(first,second,sessions[at],path)==sessions[nxt],"actual onward transition drift")
        entry=min(records)
        state=sessions[entry]
        cursor=entry;visited={entry};steps=[];commands=0
        while set(records)-visited:
            remaining=set(records)-visited
            seq=chain(routes,cursor,remaining)
            if seq is None:
                break
            for nxt in seq:
                path=routes[cursor][nxt]
                state=save(first,second,f"103-chain-{len(steps)}",replay(first,second,state,path))
                require(state==sessions[nxt],"continuous checkpoint drift")
                steps.append(nxt);visited.add(nxt);commands+=len(path);cursor=nxt
        back=chain(routes,cursor,{entry})
        returned=back is not None
        if returned:
            for nxt in back:
                path=routes[cursor][nxt]
                state=save(first,second,f"103-return-{len(steps)}",replay(first,second,state,path))
                require(state==sessions[nxt],"return checkpoint drift")
                steps.append(nxt);commands+=len(path);cursor=nxt
            require(state==sessions[entry],"return origin drift")
        return dict(schema="stoneage.map-world.103-corridor-replay.r1",
            source_census_equal=True,production_edges_before=2771,overlay_edges=2758,
            local_direction_count=len(records),reciprocal_pairs=17,
            mapwarp_comparisons=comparisons,records=list(records.values()),
            tested_onward=sum(map(len,routes.values())),continuous_directions=sorted(visited),
            continuous_floors=sorted({records[n]["landing"][0] for n in visited}),
            continuous_commands=commands,continuous_steps=steps,returned_to_seed_landing=returned,
            unvisited_directions=sorted(set(records)-visited),
            synthetic_initial_placement=True,birth_ingress_verified=False,
            production_topology_changed=False,new_active_edges=0,temporary_saves_only=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(run(p.parse_args()),sort_keys=True))
