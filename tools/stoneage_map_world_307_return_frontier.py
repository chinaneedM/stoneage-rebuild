"""Bounded diagnostic frontier from the accepted 30703 arrival.

Strict traversal uses the same command restrictions as the accepted replay.
Relaxation is a read-only counterfactual, never a walk, authorization or
change to source occupancy, map collisions, conditions or production topology.
"""
import argparse
from collections import Counter, deque
from hashlib import sha256
import json
from pathlib import Path

from tools.stoneage_map_world_inventory_audit import ROOT, require
from tools.stoneage_map_world_region300_held_reference import inspect, find
from tools.stoneage_map_world_region300_birth_walk import EXIT, BLOCKED, SHARED
from tools.stoneage_map_world_preserved_corridors import adjacent, replay, save
from tools.stoneage_map_world_real_start_smoke import position_row
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_map_world_gate_sources import char_index
from tools.stoneage_singleplayer_domain import MapPosition

RECEIPT=ROOT/"STONEAGE-MAP-WORLD-REGION300-HELD-REFERENCE-CI-20261221.json"


def scan(graph,start,region,forbidden,allowed,*,limit=250000):
    seen={start};todo=deque([start]);triggers=set();cuts=set()
    while todo:
        p=todo.popleft()
        if p==EXIT:
            continue
        for cmd in adjacent(graph,p):
            if cmd==BLOCKED:
                continue
            e=graph.active_warp_at(cmd)
            if e is not None and (not e.active or e.time_token is not None):
                continue
            q=e.destination if e else cmd
            if q.floor_id not in region and q!=EXIT:
                continue
            if cmd in forbidden:
                if allowed(p,cmd):
                    cuts.add((p,cmd,"COMMAND"))
                continue
            if q in forbidden:
                reverse=graph.active_warp_at(q)
                if not (q in SHARED and e is not None and reverse is not None
                        and reverse.active and reverse.time_token is None and reverse.destination==cmd):
                    if allowed(p,cmd):
                        cuts.add((p,q,"LANDING"))
                    continue
            if q in seen and (e is None or cmd in triggers):
                continue
            if not allowed(p,cmd):
                continue
            if e is not None:
                triggers.add(cmd)
            if q not in seen:
                require(len(seen)<limit,"incomplete frontier")
                seen.add(q);todo.append(q)
    return seen,triggers,cuts


def source_scope(npc):
    idx=char_index()
    files={r[0]:r[2] for r in idx["source_files"]}
    rows=[r for r in idx["create_rows"] if r[5] in (30701,30702,30703)]
    require(len(rows)==6 and all(r[11]=="npcgen_warp" and not r[15] for r in rows),
            "unexpected source NPC or script")
    result=[]
    for r in rows:
        raw=(npc/r[0]).read_bytes()
        require(sha256(raw).hexdigest()==files[r[0]]
                and sha256(raw[r[2]:r[3]]).hexdigest()==r[4],"source CREATE bytes")
        result.append(dict(floor=r[5],point=r[7],ordinal=r[1],source=r[0],block_sha256=r[4]))
    return result


def frontier(first,second,session,region,gates,npc):
    graph=first.coordinator.topology
    require(session.player_position.floor_id==30703,"terminal state drift")
    allowed=lambda p,q:collision(first.coordinator,p,q).allowed
    strict,triggers,cuts=scan(graph,session.player_position,region,gates,allowed)
    require(len(strict)==12552 and EXIT not in strict,"accepted exhausted frontier drift")
    gate_rows=[]
    for gate in sorted(gates,key=position_row):
        # A reachable adjacent cell is not permission to interact.
        approaches=sorted((p for p in adjacent(graph,gate) if p in strict),key=position_row)
        if not approaches:
            continue
        chosen=approaches[0]
        path,point,_,status=find(graph,session.player_position,region,gates,allowed,lambda q:q==chosen)
        require(status=="REACHED" and point==chosen,"strict standing witness missing")
        state=save(first,second,"307-frontier-gate-"+str(gate.floor_id)+"-"+str(gate.x)+"-"+str(gate.y),
                   replay(first,second,session,path))
        require(state.player_position==chosen and state.player_state==session.player_state,"standing drift")
        gate_rows.append(dict(gate=position_row(gate),standing=position_row(chosen),commands=len(path),
                              adjacent=[position_row(p) for p in approaches]))
    cases=[]
    for name,excluded in [("all_controls",gates),
                          *[("allow_only_"+ "_".join(map(str,position_row(g))),gates-{g})
                            for g in sorted({q for _,q,_ in cuts},key=position_row)],
                          ("none",frozenset())]:
        if name=="all_controls":
            cells,used=strict,triggers
        else:
            cells,used,_=scan(graph,session.player_position,region,excluded,allowed)
        cases.append(dict(case=name,cells=len(cells),floors=sorted({p.floor_id for p in cells}),
                          triggers=len(used),exit_reachable=EXIT in cells))
    return dict(start=position_row(session.player_position),strict_cells=len(strict),
                strict_floor_counts=dict(sorted(Counter(p.floor_id for p in strict).items())),
                source_create=source_scope(npc),strict_gate_approaches=gate_rows,
                restricted_boundary=[dict(origin=position_row(p),site=position_row(q),kind=k)
                                     for p,q,k in sorted(cuts,key=lambda r:(position_row(r[1]),position_row(r[0]),r[2]))],
                counterfactuals=cases,strict_exit_verified=False,relaxed_routes_executed=False)


def run(a, *, inspect_occupancy=None):
    accepted=json.loads(RECEIPT.read_bytes())
    require(accepted["head"]=="e63e49c7aca79997437b64ee9182b4d8902bd07c"
            and accepted["job_id"]==156525676819,"accepted source identity")
    extra_result=None
    def callback(first,second,session,region,gates,npc):
        nonlocal extra_result
        result=frontier(first,second,session,region,gates,npc)
        if inspect_occupancy is not None:
            extra_result=inspect_occupancy(first,second,session,region,gates,npc)
        return result
    report,extra=inspect(a,inspect_frontier=callback)
    require(json.loads(json.dumps(report))==accepted["result"],"accepted report drift")
    result=dict(schema="stoneage.map-world.307-return-frontier.r1",frontier=extra,
                accepted_replay_equal=True,new_active_edges=0,production_topology_changed=False,
                native_occupancy_or_event_priority_verified=False,temporary_saves_only=True)
    return (result,extra_result) if inspect_occupancy is not None else result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(run(p.parse_args()),sort_keys=True))
