"""Replay seven accepted 30689 terminal arrivals and the original 117 exit.

Only ordinary movement and the separately accepted paid reference are used.
Initial 30689 anchor is synthetic. No authentic event completion, ticket
acquisition, native full transaction or production activation is claimed.
"""
import argparse
import json
from pathlib import Path

from tools.stoneage_map_world_inventory_audit import ROOT,require
from tools.stoneage_map_world_30689_runtime_component import run
from tools.stoneage_map_world_preserved_corridors import follow,approach_117,save
from tools.stoneage_map_world_117_return_chain import evidence,dispatch,fee,SITE,TARGET
from tools.stoneage_map_world_117_chatroom_return import inspect as chatroom
from tools.stoneage_map_world_start import make_facade
from tools.stoneage_map_world_real_start_smoke import position_row

RECEIPT=ROOT/"STONEAGE-MAP-WORLD-30689-RUNTIME-CI-20261221.json"


def continuation(args,trial,other,rows):
    evidence(args.npc_dir)
    terminals=[r for r in rows if r["destination"][0] in (30691,30692)]
    require(len(terminals)==7,"external destination count")
    first,second=make_facade(args),make_facade(args)
    result=[]
    arrivals={}
    for row in terminals:
        line=row["line"];slot=f"30689-arrival-{line}"
        start=first.continue_game(slot)
        require(start==second.continue_game(slot)==trial.continue_game(slot)
                and position_row(start.player_position)==list(row["destination"]),"accepted saved arrival")
        ordinary=follow(first,second,start,117)
        require(ordinary["end"]==[117,180,99],"original 117 landing")
        arrival=first.continue_game(f"leg-{start.player_position.floor_id}-117")
        require(arrival==second.continue_game(f"leg-{start.player_position.floor_id}-117")
                and position_row(arrival.player_position)==ordinary["end"],"ordinary arrival reopen")
        approach=approach_117(args,first,second,arrival)
        at=first.continue_game("near-117")
        face=(SITE.x-at.player_position.x,SITE.y-at.player_position.y)
        require(abs(face[0])+abs(face[1])==1,"cardinal approach")
        gold=at.player_state.character.fields["gold"]
        require(type(gold) is int and gold>0,"fresh seed balance")
        require(dispatch(first,at,facing=face,selected=True,confirmed=False)==
                (at,"CONFIRMATION_REQUIRED",0),"unconfirmed changed state")
        moved,status,cost=dispatch(first,at,facing=face,selected=True,confirmed=True)
        require((moved,status,cost)==dispatch(second,at,facing=face,selected=True,confirmed=True)
                and moved.player_position==TARGET and cost==fee(gold)
                and moved.player_state.character.fields["gold"]==gold-cost
                and moved.world_flags==at.world_flags,"paid reference drift")
        moved=save(first,second,f"30689-paid-{line}",moved)
        require(arrivals.setdefault(start.player_position.floor_id,moved)==moved,"terminal reference drift")
        result.append(dict(line=line,terminal=row["destination"],ordinary_to_117=ordinary,
                           approach_commands=approach["commands"],reference_fee=cost,
                           reference_balance=gold-cost,reference_target=position_row(moved.player_position)))
    require(len(arrivals)==2 and len(set(position_row(v.player_position)[0] for v in arrivals.values()))==1,
            "terminal scope")
    # Same seed balance and fields arrive via either terminal. Only ticket fixtures
    # may complete a chatroom return; retain the no-ticket refusal as evidence.
    values=list(arrivals.values())
    require(values[0]==values[1],"terminal return differs")
    exits=chatroom(first,second,values[0],args.npc_dir)
    return dict(rows=result,reference_returns_to_110=len(result),chatroom_controls=exits,
                legitimate_ticket_acquisition_verified=False,legitimate_birth_return_verified=False)


def inspect(a):
    prior=json.loads(RECEIPT.read_bytes())
    require(prior["head"]=="0df554e5e96acfda798db29bfd50768af65420f8"
            and prior["run_id"]==50729651801 and prior["job_id"]==156540362039,
            "accepted portal receipt identity")
    report,extra=run(a,inspect_return=continuation)
    require(json.loads(json.dumps(report))==prior["result"],"accepted runtime component drift")
    return dict(schema="stoneage.map-world.30689-return.r1",accepted_component_equal=True,
                synthetic_anchor=True,authentic_ingress_verified=False,
                native_full_transaction_verified=False,new_active_edges=0,
                production_topology_changed=False,temporary_saves_only=True,**extra)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(inspect(p.parse_args()),sort_keys=True))
