"""Isolated local replay of remaining table-only ordinary candidates.

Keep previously held 117/817 routes excluded. Deduplicate exact repeated
3030 rows without deleting historical evidence. Revalidate the accepted
complete difference receipt on its historical 2808-edge profile. No new active
production edges, external ingress or original native behavior claimed.
"""
import argparse
from collections import defaultdict,deque
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_inventory_audit import ROOT,require
from tools.stoneage_map_world_active_source_difference import run as difference
from tools.stoneage_map_world_mapwarp_frontier import preserved,PLAIN
from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA,hash_file
from tools.stoneage_map_world_start import make_facade,facade_from_stack
from tools.stoneage_map_world_preserved_corridors import adjacent,replay,save,follow,walk
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_map_world_real_start_smoke import position_row
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalWorldTopology,LegacyWarpEdge

RECEIPT=ROOT/"STONEAGE-MAP-WORLD-ACTIVE-SOURCE-DIFFERENCE-CI-20261221.json"
HELD={*range(414,423),*range(2930,2935)}
EXPECTED={*range(401,414),537,538,1661,1662,2940,2941}


def selected(prior,table):
    candidates=[r for r in prior["non_exact_rows"] if r["status"]=="TABLE_ONLY_PLAIN_CANDIDATE"]
    require(len(candidates)==35,"candidate extent")
    original={r["line"]:r for r in table}
    grouped=defaultdict(list)
    for r in candidates:
        n=r["line"];a,b=tuple(r["origin"]),tuple(r["destination"])
        v=original[n]
        require((v["origin"],v["destination"],v["flags"],v["line_sha256"])==
                (a,b,PLAIN,r["line_sha256"]),"raw source mismatch")
        if n not in HELD:
            grouped[a,b].append(n)
    rows=[dict(line=min(ns),source_lines=sorted(ns),origin=a,destination=b)
            for (a,b),ns in grouped.items()]
    require({r["line"] for r in rows}==EXPECTED and len(rows)==len({r["origin"] for r in rows})==19
            and sum(len(r["source_lines"]) for r in rows)==21,"deduplicated scope")
    return sorted(rows,key=lambda r:r["line"])


def overlay(stack,rows):
    adapter=stack.world_adapter;old=adapter.topology
    require(len(old.maps)==1067 and len(old.legacy_warps)==2808,"baseline extent")
    edges=[]
    for r in rows:
        a,b=MapPosition(*r["origin"]),MapPosition(*r["destination"])
        require(old.is_valid_position(a) and old.is_valid_position(b)
                and old.active_warp_at(a) is None,"source conflict")
        edges.append(LegacyWarpEdge(source=a,destination=b,time_token=None,active=True))
    graph=HistoricalWorldTopology.from_provenance_maps(old.maps,legacy_warps=old.legacy_warps+tuple(edges))
    raw=dict(adapter.profile.raw)
    raw["world"]=dict(raw["world"],active_classic_warp_count=len(graph.legacy_warps))
    candidate=replace(adapter,profile=replace(adapter.profile,raw=raw),
                      runtime=replace(adapter.runtime,topology=graph))
    candidate._validate()
    require(graph.maps==old.maps and graph.legacy_warps[:2808]==old.legacy_warps
            and len(graph.legacy_warps)==2827,"overlay extent")
    return replace(stack,profile=candidate.profile,world_adapter=candidate)


def floor_reach(graph,start):
    edges=defaultdict(set)
    for e in graph.legacy_warps:
        if e.active and e.time_token is None:
            edges[e.source.floor_id].add(e.destination.floor_id)
    q=deque([start]);seen={start}
    while q:
        for f in sorted(edges[q.popleft()]):
            if f not in seen:
                seen.add(f);q.append(f)
    return seen


def run(a, *, inspect_continuation=None):
    ci=json.loads(RECEIPT.read_bytes())
    require(ci["head"]=="b52358124bf8c0b4bc81e923936053062ed331a4"
            and ci["run_id"]==50732162611 and ci["job_id"]==156548327136,"accepted difference identity")
    prior=ci["result"]
    require(json.loads(json.dumps(difference(a,historical_2808=True)))==prior,"accepted complete difference drift")
    rows=selected(prior,preserved(a.server/"mapwarp.txt"))
    with TemporaryDirectory(prefix="table-only-replay-") as folder:
        args=argparse.Namespace(saves=Path(folder),client_dat_dir=a.client,npc_dir=a.npc,
            server_map_root=a.server,setup=a.setup,mapset=a.mapset,client_adrn=a.adrn,
            expansion_1067=True,expansion_carrier=a.bundle)
        control,independent=make_facade(args,historical_2808=True),make_facade(args,historical_2808=True)
        first=facade_from_stack(overlay(control.coordinator.stack,rows),args)
        second=facade_from_stack(overlay(independent.coordinator.stack,rows),args)
        graph=first.coordinator.topology
        require(first.coordinator.stack.collision_router is not second.coordinator.stack.collision_router,
                "independent collision routers")
        seed=first.new_game(1)
        results=[]
        for row in rows:
            source,target=MapPosition(*row["origin"]),MapPosition(*row["destination"])
            approaches=[p for p in adjacent(graph,source) if graph.active_warp_at(p) is None
                       and collision(first.coordinator,p,source).allowed]
            witnesses=[]
            for n,p in enumerate(approaches):
                initial=replace(seed,player_position=p)
                require(walk(control,initial,(source,)).player_position==source,"existing trigger")
                landing=save(first,second,f"table-arrival-{row['line']}-{n}",
                             replay(first,second,initial,(source,)))
                require(landing.player_position==target and landing.player_state==seed.player_state
                        and landing.world_flags==seed.world_flags,"actual landing drift")
                witnesses.append(position_row(p))
            exits=[];reentry=[]
            if approaches:
                for n,p in enumerate(adjacent(graph,target)):
                    if graph.active_warp_at(p) is not None or not collision(first.coordinator,target,p).allowed:
                        continue
                    off=replay(first,second,landing,(p,))
                    exits.append(position_row(off.player_position))
                    if collision(first.coordinator,p,target).allowed:
                        end=save(first,second,f"table-reentry-{row['line']}-{n}",
                                 replay(first,second,off,(target,)))
                        expected=graph.active_warp_at(target)
                        require(end.player_position==(expected.destination if expected else target),"reentry drift")
                        reentry.append(dict(neighbor=position_row(p),destination=position_row(end.player_position)))
            reachable=floor_reach(graph,target.floor_id)
            results.append(dict(row,approaches=witnesses,landing_verified=bool(witnesses),
                exit_neighbors=exits,reentry=reentry,ordinary_floor_graph_reachable=len(reachable),
                ordinary_floor_graph_to_birth=sorted(reachable&{100,200,300,400})))
        extra=inspect_continuation(args,control,independent,first,second,results) if inspect_continuation is not None else None
        report=dict(schema="stoneage.map-world.table-only-replay.r1",
            accepted_difference_equal=True,source_records=21,distinct_directions=19,
            duplicate_source_lines=[2980,2981],held_lines=sorted(HELD),
            actual_landings=sum(r["landing_verified"] for r in results),
            actual_approaches=sum(len(r["approaches"]) for r in results),
            rows=results,synthetic_initial_placement=True,external_ingress_verified=False,
            floor_graph_is_not_walkability=True,new_active_edges=0,
            production_topology_changed=False,temporary_saves_only=True)
        return (report,extra) if inspect_continuation is not None else report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(run(p.parse_args()),sort_keys=True))
