"""Isolated local reference for the original 117 -> 110 return chain.

The compiled fee slices are accepted evidence, not a full native transaction.
Exercise a modern reference against temporary corridor arrival saves. Do not
consume a ticket or assume a 110 predicate; never enable the held routes.
"""
import argparse
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType

from tools.stoneage_map_world_inventory_audit import ROOT, require
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_original_117_fee_probe import source
from tools.stoneage_map_world_original_117_fee_handoff import RECEIPT
from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA, hash_file
from tools.stoneage_map_world_r3_probe_stack import probes_with_arguments
from tools.stoneage_map_world_preserved_corridors import crossings, onward, approach_117, REPORT
from tools.stoneage_map_world_start import make_facade
from tools.stoneage_singleplayer_domain import MapPosition, PlayerState
from tools.stoneage_singleplayer_persistence import encode_persistent_state, decode_persistent_state

HANDOFF=ROOT/"STONEAGE-MAP-WORLD-ORIGINAL-117-FEE-HANDOFF-CI-20261221.json"
CONDITIONS=ROOT/"STONEAGE-QUEST-STORY-MODULE-02-ORIGINAL-WARPMAN-CONDITION-SOURCE-R1.json"
REPORT_BLOB="c37381be84c679114287b3420347f22a5db36e37"
SITE=MapPosition(117,6,5)
TARGET=MapPosition(110,23,27)
ZERO_TARGET=MapPosition(117,225,13)
LINES=tuple(range(414,423))


def fee(gold):
    require(type(gold) is int and 0<=gold<=0x7fffffff,"gold outside reference domain")
    return gold if gold<10 else gold*9//10


def evidence(npc):
    prior=json.loads(RECEIPT.read_bytes())["result"]
    ci=json.loads(HANDOFF.read_bytes())
    require(ci["head"]=="0200112f7bcbd18a8c23c98bd3dbe1837f96cedd"
            and ci["run_id"]==50716808748 and ci["job_id"]==156499725699
            and ci["result"]["actual_gold_debit"] is False
            and ci["result"]["actual_warp"] is False,"accepted handoff identity")
    rows=prior["rows"]
    require(len(rows)==14 and rows[0]["target"]==[117,225,13]
            and all(fee(r["balance"])==r["fee"] for r in rows[1:]),"accepted fee replay")
    hand=ci["result"]["rows"]
    require(len(hand)==19 and all(r["write"][2]==r["debit"][1]==r["fee"]
                                  for r in hand),"fee handoff receipt")
    spec=[r for r in source(npc) if r["point"]==(117,6,5)]
    require(len(spec)==1 and spec[0]["target"]==(110,23,27)
            and spec[0]["money"]==1,"117 source mismatch")
    idx=json.loads(pinned(CONDITIONS,"006f47a7aed7a565a643d6bf0d1f477a584d63db"))
    refs={r["original_source_script_path"]:r for r in idx["source_create_references"]
          if r["floor_id"]==110}
    gates=[]
    for row in idx["source_control_segments"]:
        path=row["script_path"]
        if path not in refs:
            continue
        ref=refs[path]
        require(sha256((npc/path).read_bytes()).hexdigest()==ref["original_source_script_sha256"]
                and sha256((npc/ref["source_create_path"]).read_bytes()).hexdigest()==ref["source_create_sha256"],
                "110 source identity")
        gates.append(dict(script=path,targets=row["source_warp_coordinate_triples"],
            items=row["source_item_numbers_by_operation"].get("condition_ITEM",[]),
            delete_items=row["source_item_numbers_by_operation"].get("DelItem",[])))
    require(len(gates)==5 and all(g["items"] for g in gates),"110 gate scope")
    return gates


def with_gold(session,gold):
    state=decode_persistent_state(encode_persistent_state(session.player_state))
    fields=dict(state.character.fields)
    fields["gold"]=gold
    state.character=PlayerState(MappingProxyType(fields))
    return replace(session,player_state=state)


def dispatch(facade,session,*,facing,selected,confirmed):
    """Reference-only selection then confirmation; zero branch precedes confirmation."""
    p=session.player_position
    dx,dy=SITE.x-p.x,SITE.y-p.y
    if session.world_profile!="recovered25" or p.floor_id!=117 or abs(dx)+abs(dy)!=1 or facing!=(dx,dy):
        return session,"POSITION_OR_FACING_REQUIRED",0
    if selected is not True:
        return session,"SELECTION_REQUIRED",0
    char=session.player_state.character
    gold=char.fields.get("gold") if char is not None else None
    if type(gold) is not int or not 0<=gold<=0x7fffffff:
        return session,"UNKNOWN_STONE",0
    if gold==0:
        result=replace(session,player_position=ZERO_TARGET)
        facade.read_viewport(result,radius=1)
        return result,"ZERO_REFERENCE_RELOCATION",0
    if confirmed is not True:
        return session,"CONFIRMATION_REQUIRED",0
    cost=fee(gold)
    result=replace(with_gold(session,gold-cost),player_position=TARGET)
    facade.read_viewport(result,radius=1)
    return result,"REFERENCE_COMPLETE",cost


def verify(a, *, inspect_return=None):
    require(a.bundle.stat().st_size==361255180 and hash_file(a.bundle)==CARRIER_SHA,"carrier identity")
    gates=evidence(a.npc)
    prior=json.loads(pinned(REPORT,REPORT_BLOB))
    with TemporaryDirectory(prefix="return117-") as folder:
        tmp=Path(folder)
        args=argparse.Namespace(saves=tmp/"trial",client_dat_dir=a.client,npc_dir=a.npc,
            server_map_root=a.server,setup=a.setup,mapset=a.mapset,client_adrn=a.adrn)
        args,rows,control,trial,other=probes_with_arguments(args,tmp)
        chosen=[r for r in rows if r["line"] in LINES]
        require(len(chosen)==9,"held corridor scope")
        records,sessions,routes=crossings(control,trial,other,chosen)
        exits=onward(trial,other,records,sessions,routes)
        require(list(records.values())==[r for r in prior["rows"] if r["terminal"]==117]
                and set(exits)=={117},"held corridor report drift")
        first,second=make_facade(args),make_facade(args)
        require(all(first.continue_game(f"exit-{i}")==second.continue_game(f"exit-{i}")==exits[117]
                    for i in LINES),"arrival saves differ")
        approach=approach_117(args,first,second,exits[117])
        require(approach==prior["onward"]["approach_117"],"117 approach drift")
        start=first.continue_game("near-117")
        face=(SITE.x-start.player_position.x,SITE.y-start.player_position.y)
        require(abs(face[0])+abs(face[1])==1,"cardinal approach required")
        original=encode_persistent_state(start.player_state)
        actual=start.player_state.character.fields["gold"]
        outcomes=[]
        for balance in sorted({0,1,9,10,11,100,99999,actual}):
            session=with_gold(start,balance)
            raw=encode_persistent_state(session.player_state)
            require(dispatch(first,session,facing=face,selected=False,confirmed=True)==
                    (session,"SELECTION_REQUIRED",0),"unselected changed state")
            require(dispatch(first,session,facing=(-face[0],-face[1]),selected=True,confirmed=True)==
                    (session,"POSITION_OR_FACING_REQUIRED",0),"wrong facing changed state")
            if balance:
                require(dispatch(first,session,facing=face,selected=True,confirmed=False)==
                        (session,"CONFIRMATION_REQUIRED",0),"unconfirmed changed state")
            result,status,cost=dispatch(first,session,facing=face,selected=True,confirmed=bool(balance))
            require(dispatch(second,session,facing=face,selected=True,confirmed=bool(balance))==(result,status,cost)
                    and encode_persistent_state(session.player_state)==raw,"independent transaction drift")
            require(result.player_position==(TARGET if balance else ZERO_TARGET)
                    and result.player_state==with_gold(session,balance-cost).player_state
                    and result.world_flags==session.world_flags and result.contract_id==session.contract_id,
                    "unexpected changed fields")
            key=f"return117-{balance}"
            first.save_game(key,result)
            require(second.continue_game(key)==result,"return save reopen")
            outcomes.append(dict(balance=balance,fee=cost,target=[result.player_position.floor_id,
                result.player_position.x,result.player_position.y],status=status))
        require(encode_persistent_state(start.player_state)==original,"source session changed")
        graph=first.coordinator.topology
        reachable={110}
        while True:
            extended=reachable|{e.destination.floor_id for e in graph.legacy_warps
                                  if e.active and e.time_token is None and e.source.floor_id in reachable}
            if extended==reachable:
                break
            reachable=extended
        require(reachable==set(range(110,117)),"110 ordinary component drift")
        report=dict(schema="stoneage.map-world.117-return-chain-reference.r1",
            held_arrival_saves=9,approach_commands=approach["commands"],balances=outcomes,
            ordinary_component=sorted(reachable),conditional_110_gates=gates,
            local_reference_transaction_verified=True,native_full_transaction_verified=False,
            synthetic_test_origins=True,external_ingress_verified=False,return_to_birth_verified=False,
            new_active_edges=0,production_topology_changed=False,raw_assets_published=False)
        if inspect_return is not None:
            return report,inspect_return(first,second,first.continue_game(f"return117-{actual}"),a.npc)
        return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(verify(p.parse_args()),sort_keys=True))
