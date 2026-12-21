"""Continuous isolated movement through two source-pinned quiz corridors.

Initial placement and quiz/janken success outcomes are explicit fixtures.
No questions, random result, item consumption or entry eligibility is
implemented. The actual intervening movement and saves use the existing game.
"""
import argparse
from collections import deque
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_inventory_audit import ROOT, require
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_gate_sources import char_index
from tools.stoneage_map_world_blocked_gate_walk import gate_records
from tools.stoneage_map_world_conditional_components import QUIZ, QUIZ_BLOB, quiz_controls
from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA, hash_file
from tools.stoneage_map_world_preserved_corridors import adjacent, commands, local_transfer_path, replay, save
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_map_world_start import make_facade
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_persistence import encode_persistent_state

BRANCHES={811:800,851:840}


def cardinal(p,site):
    return p.floor_id==site.floor_id and abs(p.x-site.x)+abs(p.y-site.y)==1


def approach(graph,start,site,allowed):
    require(start.floor_id==site.floor_id and start!=site,"invalid source")
    parents={start:None}
    todo=deque([start])
    while todo:
        p=todo.popleft()
        if cardinal(p,site):
            return (() if p==start else commands(parents,parents[p][0],p)),p,len(parents)
        for q in adjacent(graph,p):
            if q in parents or q==site or graph.active_warp_at(q) is not None or not allowed(p,q):
                continue
            require(len(parents)<65536,"approach bound")
            parents[q]=(p,q)
            todo.append(q)
    raise ValueError("no cardinal approach")


def apply_success_fixture(facade,session,site,landing):
    require(cardinal(session.player_position,site),"fixture requires real adjacent position")
    require(landing.floor_id==site.floor_id and landing!=site,"fixture target scope")
    require(facade.coordinator.topology.is_valid_position(landing),"fixture target out of bounds")
    result=replace(session,player_position=landing)
    facade.read_viewport(result,radius=1)
    return result


def inspect(a, *, inspect_returns=None):
    require(a.bundle.stat().st_size==361255180 and hash_file(a.bundle)==CARRIER_SHA,"carrier identity")
    prior=json.loads(pinned(ROOT/QUIZ,QUIZ_BLOB))
    gates=gate_records(a.npc)
    controls=quiz_controls(a.npc,prior,char_index())
    with TemporaryDirectory(prefix="quiz-corridors-") as folder:
        args=argparse.Namespace(saves=Path(folder),client_dat_dir=a.client,npc_dir=a.npc,
            server_map_root=a.server,setup=a.setup,mapset=a.mapset,client_adrn=a.adrn)
        first,second=make_facade(args),make_facade(args)
        graph=first.coordinator.topology
        require(len(graph.maps)==826 and len(graph.legacy_warps)==2724,"baseline scope")
        require(first.coordinator.stack.collision_router is not second.coordinator.stack.collision_router,
                "shared collision router")
        initial=first.new_game(1)
        require(initial==second.new_game(1),"birth state")
        snapshot=encode_persistent_state(initial.player_state)
        def allowed(p,q):
            return collision(first.coordinator,p,q).allowed
        results=[]
        terminals={}
        for gate,entry in BRANCHES.items():
            anchor=MapPosition(*gates[gate]["conditional_target"])
            require(anchor.floor_id==entry,"gate source")
            state=save(first,second,f"quiz-fixture-{entry}",replace(initial,player_position=anchor))
            rows=[]
            for f in range(entry,entry+10):
                spec,landing=controls[f]
                require(state.player_position.floor_id==f,"continuous floor sequence")
                site=MapPosition(f,*spec["source_xy"])
                path,point,expanded=approach(graph,state.player_position,site,allowed)
                at=replay(first,second,state,path)
                require(at.player_position==point,"actual approach drift")
                at=save(first,second,f"quiz-{f}-approach",at)
                target=MapPosition(*landing)
                after=apply_success_fixture(first,at,site,target)
                require(after==apply_success_fixture(second,at,site,target),"independent outcome fixture")
                after=save(first,second,f"quiz-{f}-fixture",after)
                steps,count,outcome=local_transfer_path(graph,after.player_position,f+1,allowed)
                require(outcome=="REACHED" and steps,"ordinary next-floor transfer")
                end=replay(first,second,after,steps)
                require(end.player_position.floor_id==f+1 and
                        encode_persistent_state(end.player_state)==snapshot and
                        end.world_flags==initial.world_flags,"ordinary movement changed state")
                state=save(first,second,f"quiz-{f}-next",end)
                rows.append(dict(floor=f,kind=spec["kind"],argument_sha256=spec["argument_sha256"],
                    approach_commands=len(path),approach_expanded=expanded,adjacent=[point.floor_id,point.x,point.y],
                    fixture_landing=list(landing),ordinary_commands=len(steps),ordinary_expanded=count,
                    next_position=[state.player_position.floor_id,state.player_position.x,state.player_position.y]))
            terminals[entry+10]=state
            results.append(dict(gate=gate,entry=entry,terminal=entry+10,rows=rows,
                 walked_floors=list(range(entry,entry+11)),ordinary_commands=sum(r["ordinary_commands"] for r in rows),
                 approach_commands=sum(r["approach_commands"] for r in rows)))
        report=dict(schema="stoneage.map-world.quiz-corridor-continuous.r1",branches=results,
            source_controls_verified=len(controls),fixture_outcomes=20,walked_floor_count=22,
            independent_replay=True,temporary_saves_only=True,synthetic_initial_placement=True,
            legitimate_gate_ingress_verified=False,native_quiz_or_janken_verified=False,
            item_grant_or_consumption_verified=False,new_active_edges=0,production_topology_changed=False)
        if inspect_returns is not None:
            return report,inspect_returns(first,second,terminals,a.npc)
        return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(inspect(p.parse_args()),sort_keys=True))
