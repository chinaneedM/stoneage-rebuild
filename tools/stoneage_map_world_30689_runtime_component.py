"""Replay original 30689 portal component on an isolated diagnostic overlay.

Start at the exact held original WarpMan destination, not a legitimate
player arrival. Recheck every CREATE source and independent preserved
mapwarp row, then use canonical movement and temporary disk checkpoints.
Never mutate production topology, event flags or authentic saves.
"""
import argparse
from collections import deque
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA,hash_file
from tools.stoneage_map_world_30689_portal_component import inspect,RECEIPT,FLOOR,ANCHOR,TARGETS
from tools.stoneage_map_world_mapwarp_frontier import preserved,PLAIN
from tools.stoneage_map_world_r3_probe_stack import extended,overlay
from tools.stoneage_map_world_start import facade_from_stack
from tools.stoneage_map_world_preserved_corridors import adjacent,replay,save
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_map_world_real_start_smoke import position_row
from tools.stoneage_singleplayer_domain import MapPosition

BLOB="e874e64b0cdd2c0b06838829ad666a242afb9727"


def routes(graph,coordinator,start):
    """Stop when a target floor is entered; preserve actual trigger commands."""
    queue=deque([start])
    paths={start:()}
    portals={}
    while queue:
        p=queue.popleft()
        for q in adjacent(graph,p):
            if not collision(coordinator,p,q).allowed:
                continue
            edge=graph.active_warp_at(q)
            if edge is not None:
                if not edge.active or edge.time_token is not None:
                    continue
                portals.setdefault(q,paths[p]+(q,))
                nxt=edge.destination
            else:
                nxt=q
            if nxt.floor_id==FLOOR and nxt not in paths:
                paths[nxt]=paths[p]+(q,)
                queue.append(nxt)
    return portals,len(paths)


def run(a, *, inspect_return=None):
    require(a.bundle.stat().st_size==361255180 and hash_file(a.bundle)==CARRIER_SHA,"carrier identity")
    with TemporaryDirectory(prefix="30689-portal-replay-") as folder:
        args=argparse.Namespace(saves=Path(folder),client_dat_dir=a.client,npc_dir=a.npc,
            server_map_root=a.server,setup=a.setup,mapset=a.mapset,client_adrn=a.adrn)
        stack=extended(args)
        evidence=inspect(stack,a.npc)
        require(evidence["original_portals"]==32 and evidence["conditional_anchor"]==list(ANCHOR)
                and not evidence["condition_evaluated"],"source component drift")
        rows=[r for r in json.loads(pinned(RECEIPT,BLOB))["result"]["rows"] if r["source"][0]==FLOOR]
        table=preserved(a.server/"mapwarp.txt")
        chosen=[]
        for i,r in enumerate(rows):
            p=tuple(r["source"][:3]);q=tuple(r["destination"])
            require(r["source"][1:3]==r["source"][3:5] and not r["timed"],"portal rectangle")
            matches=[v for v in table if v["origin"]==p]
            chosen.append(dict(line=i,origin=p,destination=q,
                exact_plain=any(v["destination"]==q and v["flags"]==PLAIN for v in matches),
                conflicting=any(v["destination"]!=q or v["flags"]!=PLAIN for v in matches),
                original_table_lines=[v["line"] for v in matches]))
        require(len(chosen)==32 and len({r["origin"] for r in chosen})==32,"unique source extent")
        first=facade_from_stack(overlay(stack,chosen),args)
        second=facade_from_stack(overlay(extended(args),chosen),args)
        graph=first.coordinator.topology
        require(len(graph.legacy_warps)==2756 and first.coordinator.stack.collision_router is not second.coordinator.stack.collision_router,
                "independent overlay extent")
        seed=replace(first.new_game(1),player_position=MapPosition(FLOOR,*ANCHOR))
        seed=save(first,second,"30689-anchor",seed)
        paths,visited=routes(graph,first.coordinator,seed.player_position)
        results=[]
        for row in chosen:
            point=MapPosition(*row["origin"]);target=MapPosition(*row["destination"])
            path=paths.get(point)
            if path is None:
                results.append(dict(row,status="NOT_REACHED_FROM_ANCHOR"))
                continue
            end=save(first,second,f"30689-arrival-{row['line']}",replay(first,second,seed,path))
            require(end.player_position==target and end.player_state==seed.player_state
                    and end.world_flags==seed.world_flags,"canonical arrival drift")
            triggers=[position_row(p) for p in path if graph.active_warp_at(p) is not None]
            results.append(dict(row,status="REACHED",commands=len(path),triggers=triggers,
                                landing=position_row(end.player_position)))
        reached=[r for r in results if r["status"]=="REACHED"]
        extra=inspect_return(args,first,second,reached) if inspect_return is not None else None
        report=dict(schema="stoneage.map-world.30689-runtime-component.r1",
            original_source_binding_verified=True,conditional_anchor=list(ANCHOR),
            visited_internal_positions=visited,rows=results,reached_portals=len(reached),
            reached_same_floor=sum(r["destination"][0]==FLOOR for r in reached),
            reached_external=sum(r["destination"][0] in TARGETS for r in reached),
            external_floor_ids=sorted({r["destination"][0] for r in reached if r["destination"][0] in TARGETS}),
            synthetic_initial_placement=True,condition_evaluated=False,authentic_ingress_verified=False,
            native_retrigger_verified=False,new_active_edges=0,production_topology_changed=False,
            temporary_saves_only=True)
        return (report,extra) if inspect_return is not None else report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(run(p.parse_args()),sort_keys=True))
