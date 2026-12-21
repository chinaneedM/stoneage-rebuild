"""Complete six remaining ordinary portal continuations on real saved arrivals.

The 5540/5570–5575 closed component is intentionally left for separate
internal itinerary testing. Reopen on actual prior expansion before moving.
No inferred birth ingress or production edge mutation.
"""
import argparse
import json
from pathlib import Path

from tools.stoneage_map_world_inventory_audit import ROOT,require
from tools.stoneage_map_world_table_only_replay import run,floor_reach
from tools.stoneage_map_world_preserved_corridors import follow
from tools.stoneage_map_world_real_start_smoke import position_row

RECEIPT=ROOT/"STONEAGE-MAP-WORLD-TABLE-ONLY-REPLAY-CI-20261221.json"
TARGETS={537:400,538:400,1661:200,1662:200,2940:400,2941:400}


def continuation(args,base,independent,first,second,rows):
    results=[]
    for row in rows:
        n=row["line"]
        if n not in TARGETS:
            continue
        slot=f"table-arrival-{n}-0"
        state=base.continue_game(slot)
        require(state==independent.continue_game(slot)==first.continue_game(slot)
                and position_row(state.player_position)==list(row["destination"]),
                "independent arrival reopen")
        target=TARGETS[n]
        graph=base.coordinator.topology
        reachable=floor_reach(graph,state.player_position.floor_id)
        # Prefer the source region; if there is no graph route choose another
        # explicitly reachable ordinary birth floor, not an invented edge.
        if target not in reachable:
            choices=sorted(reachable&{100,200,300,400})
            if not choices:
                results.append(dict(line=n,status="NO_BASELINE_BIRTH_GRAPH",arrival=row["destination"]))
                continue
            target=choices[0]
        if state.player_position.floor_id==target:
            results.append(dict(line=n,status="REACHED",arrival=row["destination"],target=target,
                continuation=dict(start=position_row(state.player_position),end=position_row(state.player_position),
                                  commands=0,legs=[])))
            continue
        try:
            proof=follow(base,independent,state,target)
        except ValueError as exc:
            results.append(dict(line=n,status="HELD",arrival=row["destination"],target=target,reason=str(exc)[:180]))
            continue
        require(proof["end"][0]==target,"actual onward target drift")
        results.append(dict(line=n,status="REACHED",arrival=row["destination"],target=target,continuation=proof))
    require({r["line"] for r in results}==set(TARGETS),"six directions")
    return results


def inspect(a):
    prior=json.loads(RECEIPT.read_bytes())
    require(prior["head"]=="1fe8cd6f77ef71ff1aa4c96dfcb863251d57a92d"
            and prior["run_id"]==50732591101 and prior["job_id"]==156549695320,"accepted replay identity")
    report,rows=run(a,inspect_continuation=continuation)
    require(json.loads(json.dumps(report))==prior["result"],"accepted local replay drift")
    return dict(schema="stoneage.map-world.table-only-continuation.r1",
                accepted_replay_equal=True,rows=rows,
                reached=sum(r["status"]=="REACHED" for r in rows),
                synthetic_initial_placement=True,legitimate_ingress_verified=False,
                new_active_edges=0,production_topology_changed=False,temporary_saves_only=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(inspect(p.parse_args()),sort_keys=True))
