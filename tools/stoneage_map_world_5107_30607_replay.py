"""Independent local replay of three original one-way classic portal records.

Only a diagnostic overlay; no inferred reverse edge or external ingress.
Actual canonical movement and independent saved landings are mandatory.
If the original destination has a portal, leaving and reentering it is
reported separately, not assumed to trigger on arrival.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA,hash_file
from tools.stoneage_map_world_5107_30607_portal_boundaries import inspect,EXPECTED
from tools.stoneage_map_world_mapwarp_frontier import preserved,PLAIN
from tools.stoneage_map_world_r3_probe_stack import extended,overlay
from tools.stoneage_map_world_start import facade_from_stack
from tools.stoneage_map_world_preserved_corridors import adjacent,replay,save,follow
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_map_world_real_start_smoke import position_row
from tools.stoneage_singleplayer_domain import MapPosition


def run(a):
    require(a.bundle.stat().st_size==361255180 and hash_file(a.bundle)==CARRIER_SHA,"carrier identity")
    with TemporaryDirectory(prefix="5107-30607-replay-") as folder:
        args=argparse.Namespace(saves=Path(folder),client_dat_dir=a.client,npc_dir=a.npc,
            server_map_root=a.server,setup=a.setup,mapset=a.mapset,client_adrn=a.adrn)
        stack=extended(args)
        evidence=inspect(stack,a.npc)
        require(len(evidence["rows"])==3,"source extent")
        table=preserved(a.server/"mapwarp.txt")
        rows=[]
        for i,row in enumerate(evidence["rows"]):
            source,target=tuple(row["source"]),tuple(row["target"])
            require(EXPECTED[source]==target,"source pair")
            matches=[r for r in table if r["origin"]==source]
            rows.append(dict(line=i,origin=source,destination=target,
                exact_plain=any(r["destination"]==target and r["flags"]==PLAIN for r in matches),
                conflicting=any(r["destination"]!=target or r["flags"]!=PLAIN for r in matches),
                original_table_lines=[r["line"] for r in matches]))
        control=facade_from_stack(stack,args)
        first=facade_from_stack(overlay(stack,rows),args)
        second=facade_from_stack(overlay(extended(args),rows),args)
        graph=first.coordinator.topology
        require(len(graph.legacy_warps)==2727 and first.coordinator.stack.collision_router is not second.coordinator.stack.collision_router,
                "independent diagnostic overlay")
        seed=first.new_game(1)
        results=[]
        for r in rows:
            source,target=MapPosition(*r["origin"]),MapPosition(*r["destination"])
            approaches=[p for p in adjacent(graph,source) if graph.active_warp_at(p) is None
                       and collision(first.coordinator,p,source).allowed]
            require(approaches,"no actual portal approach")
            witnesses=[]
            for n,p in enumerate(approaches):
                initial=replace(seed,player_position=p)
                require(replay(control,control,initial,(source,)).player_position==source,"control trigger")
                end=replay(first,second,initial,(source,))
                require(end.player_position==target and end.player_state==seed.player_state
                        and end.world_flags==seed.world_flags,"actual landing drift")
                save(first,second,f"oneway-{r['line']}-{n}",end)
                witnesses.append(position_row(p))
            landing=end
            exits=[p for p in adjacent(graph,target) if graph.active_warp_at(p) is None
                   and collision(first.coordinator,target,p).allowed]
            reentry=[]
            for n,p in enumerate(exits):
                out=replay(first,second,landing,(p,))
                save(first,second,f"oneway-off-{r['line']}-{n}",out)
                if collision(first.coordinator,p,target).allowed:
                    back=replay(first,second,out,(target,))
                    expected=graph.active_warp_at(target)
                    require(back.player_position==(expected.destination if expected else target),"reentry drift")
                    reentry.append(dict(neighbor=position_row(p),destination=position_row(back.player_position)))
            destination=300 if target.floor_id==5106 else 100
            try:
                tail=follow(first,second,landing,destination)
            except ValueError as exc:
                tail=dict(status="HELD",reason=str(exc)[:180])
            results.append(dict(r,approaches=witnesses,landing=position_row(target),
                exit_neighbors=len(exits),reentry=reentry,continuation=tail))
        return dict(schema="stoneage.map-world.5107-30607-replay.r1",rows=results,
            local_direction_count=len(results),actual_approaches=sum(len(r["approaches"]) for r in results),
            source_boundary_verified=True,synthetic_initial_placement=True,
            birth_ingress_verified=False,new_active_edges=0,production_topology_changed=False,
            native_original_runtime_verified=False,temporary_saves_only=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(run(p.parse_args()),sort_keys=True))
