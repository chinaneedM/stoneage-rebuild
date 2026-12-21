"""Test actual local approach from 117's 110 landing to each chatroom exit.

Reuse the accepted chatroom reference. The no-ticket session is the real
temporary corridor transaction result; matching and mismatched tickets are
explicit isolated test fixtures, not acquired along the corridor.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
from types import MappingProxyType

from tools.stoneage_map_world_117_return_chain import verify, require, ROOT
from tools.stoneage_map_world_chatroom_approach import PINS
from tools.stoneage_map_world_chatroom_reference import ChatroomReference, dispatch_reference, ALL_TICKETS
from tools.stoneage_map_world_shop import CARRIED_SLOTS
from tools.stoneage_map_world_priority_ingress_walk import planned_walk
from tools.stoneage_map_world_preserved_corridors import replay, save, follow
from tools.stoneage_singleplayer_domain import MapPosition, InventorySlot, InventoryItem, ItemTemplateId
from tools.stoneage_singleplayer_persistence import encode_persistent_state, decode_persistent_state

RECEIPT=ROOT/"STONEAGE-MAP-WORLD-117-RETURN-CHAIN-CI-20261221.json"


def fixture(session,ticket):
    state=decode_persistent_state(encode_persistent_state(session.player_state))
    require(not any(i.template_id.value in ALL_TICKETS|{2609} for i in state.inventory.values()),
            "unexpected carried ticket in no-ticket seed")
    slot=next(InventorySlot(i) for i in range(CARRIED_SLOTS) if InventorySlot(i) not in state.inventory)
    state.inventory[slot]=InventoryItem(slot,ItemTemplateId(ticket),
                                      MappingProxyType({"reference_kind":"SYNTHETIC_EXIT_CONTROL"}))
    return replace(session,player_state=state)


def inspect(first,second,arrival,npc):
    require(arrival.player_position==MapPosition(110,23,27),"117 landing drift")
    require(not any(i.template_id.value in ALL_TICKETS|{2609}
                    for i in arrival.player_state.inventory.values()),"unexpected ticket on corridor seed")
    left,right=ChatroomReference.from_original(npc),ChatroomReference.from_original(npc)
    results=[]
    for floor,ticket,y,*_ in PINS:
        target=MapPosition(110,36,y-1)
        got,path,expanded,status,_=planned_walk(first,arrival,rect=(target.x,target.y,target.x,target.y))
        require(status=="REACHED_SOURCE_RECT" and got.player_position==target
                and replay(first,second,arrival,path)==got,"110 approach failed")
        got=save(first,second,f"117-return-gate-{floor}",got)
        def dispatch(s,confirmed=True,facing=(1,0)):
            a=dispatch_reference(first,s,left,"inbound",floor,facing=facing,confirmed=confirmed)
            b=dispatch_reference(second,s,right,"inbound",floor,facing=facing,confirmed=confirmed)
            require(a==b,"independent gate result drift")
            return a
        denied=dispatch(got)
        require(not denied.allowed and denied.reason=="ONE_MATCHING_TICKET_REQUIRED"
                and denied.session==got,"no-ticket exit changed state")
        wrong=fixture(got,2521+(ticket-2521+1)%4)
        mismatch=dispatch(wrong)
        require(not mismatch.allowed and mismatch.session==wrong,"wrong ticket allowed")
        valid=fixture(got,ticket)
        for confirmation,facing in ((False,(1,0)),(True,(-1,0))):
            control=dispatch(valid,confirmation,facing)
            require(not control.allowed and control.session==valid,"confirmation/facing control changed state")
        complete=dispatch(valid)
        require(complete.allowed and complete.session.player_position==MapPosition(floor,13,13)
                and complete.session.player_state==got.player_state
                and complete.session.world_flags==got.world_flags and complete.removed_ids==(ticket,),
                "matching ticket reference did not restore seed inventory")
        returned=save(first,second,f"117-return-positive-{floor}",complete.session)
        tail=follow(first,second,returned,floor//1000*1000+6)
        results.append(dict(floor=floor,ticket=ticket,approach_commands=len(path),expanded=expanded,
            no_ticket_refused=True,wrong_ticket_refused=True,synthetic_matching_ticket_consumed=True,
            synthetic_return_tail=tail))
    return results


def run(a):
    prior=json.loads(RECEIPT.read_bytes())
    require(prior["head"]=="955a7de96a01ea8d22e89d71607307c070dfd1ad"
            and prior["job_id"]==156514112842,"accepted return receipt identity")
    report,rows=verify(a,inspect_return=inspect)
    require(json.loads(json.dumps(report))==prior["result"],"accepted 117 report drift")
    return dict(schema="stoneage.map-world.117-chatroom-return-controls.r1",rows=rows,
        accepted_117_replay_equal=True,actual_no_ticket_gate_approaches=len(rows),
        matching_ticket_fixtures_only=True,legitimate_ticket_acquisition_on_corridor=False,
        legitimate_return_to_birth_verified=False,new_active_edges=0,production_topology_changed=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(run(p.parse_args()),sort_keys=True))
