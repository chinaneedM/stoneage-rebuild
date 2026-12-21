"""Admit the independently replayed internal 103 corridor on the 1067 profile.

The component has no verified legitimate exterior ingress. No new birth
reachable floors, original native runtime proof or changes to the default
826 profile. Keep the previous 2771 edges byte-for-byte in order.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_inventory_audit import ROOT, require
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_103_corridor_replay import RECEIPT,BLOB,SCOPE,selected,chain
from tools.stoneage_map_world_mapwarp_frontier import preserved,PLAIN,reachable
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalWorldTopology,LegacyWarpEdge

ACCEPTED=ROOT/"STONEAGE-MAP-WORLD-103-CORRIDOR-REPLAY-CI-20261221.json"
BEFORE=2771
AFTER=2805


def qualified(mapwarp):
    proof=json.loads(ACCEPTED.read_bytes())
    require(proof["head"]=="9e87b3582a0e19a639fc3174979c7047e7052dce"
            and proof["run_id"]==50727632389 and proof["job_id"]==156533988047,"accepted replay identity")
    report=proof["result"]
    rows=selected(json.loads(pinned(RECEIPT,BLOB))["result"])
    require(report["source_census_equal"] and report["local_direction_count"]==34
            and report["continuous_floors"]==sorted(SCOPE) and report["returned_to_seed_landing"]
            and not report["unvisited_directions"] and report["tested_onward"]==112
            and report["continuous_commands"]==1329 and report["new_active_edges"]==0
            and report["synthetic_initial_placement"] and not report["birth_ingress_verified"],
            "accepted replay boundary")
    table=preserved(mapwarp)
    require(len(report["records"])==len(report["mapwarp_comparisons"])==len(rows)==34,"receipt extent")
    for row,witness,comparison in zip(rows,report["records"],report["mapwarp_comparisons"]):
        require(witness["line"]==comparison["scan_placement"]==row["line"]
                and tuple(witness["origin"])==row["origin"] and tuple(witness["landing"])==row["destination"]
                and witness["reentry"]=="RECIPROCAL" and comparison["exact_plain"] and not comparison["conflicting"],
                "receipt endpoints")
        matches=[r for r in table if r["origin"]==row["origin"]]
        require(len(matches)==1 and matches[0]["destination"]==row["destination"] and matches[0]["flags"]==PLAIN,
                "original mapwarp conflict")
        require(comparison["mapwarp_matches"]==[dict(line=matches[0]["line"],
                    destination=list(matches[0]["destination"]),plain=True)],"source crosscheck drift")
    return rows,report


def admit(stack,mapwarp):
    rows,_=qualified(mapwarp)
    adapter=stack.world_adapter;old=adapter.topology
    require(len(old.maps)==1067 and len(old.legacy_warps)==BEFORE,"prior expansion extent")
    require(not any(e.active and (e.source.floor_id in SCOPE or e.destination.floor_id in SCOPE)
                    for e in old.legacy_warps),"unexpected pre-existing corridor route")
    edges=[]
    for row in rows:
        source,target=MapPosition(*row["origin"]),MapPosition(*row["destination"])
        require(old.is_valid_position(source) and old.is_valid_position(target)
                and old.active_warp_at(source) is None,"source conflict")
        edges.append(LegacyWarpEdge(source=source,destination=target,time_token=None,active=True))
    topology=HistoricalWorldTopology.from_provenance_maps(old.maps,legacy_warps=old.legacy_warps+tuple(edges))
    raw=dict(adapter.profile.raw)
    raw["world"]=dict(raw["world"],active_classic_warp_count=len(topology.legacy_warps))
    candidate=replace(adapter,profile=replace(adapter.profile,raw=raw),
                      runtime=replace(adapter.runtime,topology=topology))
    candidate._validate()
    require(topology.maps==old.maps and len(topology.legacy_warps)==AFTER
            and topology.legacy_warps[:BEFORE]==old.legacy_warps,"existing route mutation")
    return replace(stack,profile=candidate.profile,world_adapter=candidate)


def birth_reachable(graph):
    return reachable({1006,2006,3006,4006},[(e.source.floor_id,e.destination.floor_id)
            for e in graph.legacy_warps if e.active and e.time_token is None],graph.maps.keys())


def verify(a):
    from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA,hash_file
    from tools.stoneage_map_world_start import make_facade,facade_from_stack
    from tools.stoneage_map_world_r3_probe_stack import extended
    from tools.stoneage_map_world_preserved_corridors import crossings,replay,save
    require(a.bundle.stat().st_size==361255180 and hash_file(a.bundle)==CARRIER_SHA,"carrier identity")
    rows,prior=qualified(a.server/"mapwarp.txt")
    with TemporaryDirectory(prefix="admitted-103-") as folder:
        args=argparse.Namespace(saves=Path(folder),client_dat_dir=a.client,npc_dir=a.npc,
            server_map_root=a.server,setup=a.setup,mapset=a.mapset,client_adrn=a.adrn,
            expansion_1067=True,expansion_carrier=a.bundle)
        first,second=make_facade(args),make_facade(args)
        graph=first.coordinator.topology
        require(len(graph.legacy_warps)==len(second.coordinator.topology.legacy_warps)==2814
                and first.coordinator.stack.collision_router is not second.coordinator.stack.collision_router,
                "actual production expansion profile")
        control=facade_from_stack(extended(args),args)
        records,sessions,routes=crossings(control,first,second,rows)
        require(list(records.values())==prior["records"],"accepted local replay drift")
        for at,links in routes.items():
            for nxt,path in links.items():
                require(replay(first,second,sessions[at],path)==sessions[nxt],"onward replay drift")
        at=min(records);state=sessions[at];steps=0
        for i,nxt in enumerate(prior["continuous_steps"]):
            path=routes[at][nxt]
            state=save(first,second,f"103-active-{i}",replay(first,second,state,path))
            require(state==sessions[nxt],"continuous active replay drift")
            steps+=len(path);at=nxt
        require(at==min(records) and steps==prior["continuous_commands"],"active return drift")
        old=HistoricalWorldTopology.from_provenance_maps(graph.maps,legacy_warps=graph.legacy_warps[:BEFORE])
        batch=HistoricalWorldTopology.from_provenance_maps(graph.maps,legacy_warps=graph.legacy_warps[:AFTER])
        require(birth_reachable(old)==birth_reachable(batch) and not (birth_reachable(graph)&SCOPE),
                "unexpected birth route expansion")
        args.expansion_1067=False
        default=make_facade(args)
        require(len(default.coordinator.topology.maps)==826
                and len(default.coordinator.topology.legacy_warps)==2724,"default profile drift")
        return dict(schema="stoneage.map-world.103-corridor-admission.r1",
                expansion_edges=len(graph.legacy_warps),default_edges=2724,admitted_edges=34,
                actual_replays=len(records),onward_replays=sum(map(len,routes.values())),
                continuous_commands=steps,returned_to_seed_landing=True,
                new_birth_reachable_floors=[],legitimate_ingress_verified=False,
                synthetic_initial_placement=True,raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(verify(p.parse_args()),sort_keys=True))
