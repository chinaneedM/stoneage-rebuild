"""Source-qualified diagonal ingress references for the two quiz branches.

Actual birth-to-standing movement; isolated level/item controls. Native
facing prefix is evidenced, not native predicate or settlement execution.
No item issuance, debit, quiz dispatch, production activation or user saves.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType

from tools.stoneage_map_world_inventory_audit import ROOT, require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_map_world_blocked_gate_walk import gate_records
from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA, hash_file
from tools.stoneage_map_world_start import make_facade
from tools.stoneage_map_world_priority_ingress_walk import planned_walk
from tools.stoneage_map_world_preserved_corridors import follow, replay, save
from tools.stoneage_map_world_shop import CARRIED_SLOTS
from tools.stoneage_singleplayer_domain import MapPosition, PlayerState, InventorySlot, InventoryItem, ItemTemplateId
from tools.stoneage_singleplayer_persistence import encode_persistent_state, decode_persistent_state

FACING=ROOT/"STONEAGE-MAP-WORLD-FACING-PROBE-CI-20261220.json"
SPECS={
    811:(2,MapPosition(811,31,21),7,2755,MapPosition(800,14,26)),
    851:(4,MapPosition(851,28,21),1,2757,MapPosition(840,14,26)),
}


def eligible(gate,level,items):
    if gate==811:
        return type(level) is int and 29<level<50 and 2755 in items
    if gate==851:
        return type(level) is int and level>69 and 2757 in items
    return False


def dispatch(facade,session,gate,*,direction,confirmed):
    _,point,facing,ticket,target=SPECS[gate]
    if session.world_profile!="recovered25" or session.player_position!=point or direction!=facing:
        return session,"POSITION_OR_FACING_REQUIRED"
    if confirmed is not True:
        return session,"CONFIRMATION_REQUIRED"
    state=session.player_state
    if state.character is None or not eligible(gate,state.character.fields.get("level"),
                {i.template_id.value for i in state.inventory.values()}):
        return session,"CONDITION_NOT_MET"
    result=replace(session,player_position=target)
    facade.read_viewport(result,radius=1)
    return result,"REFERENCE_COMPLETE"


def fixture(session,level,ticket=None):
    state=decode_persistent_state(encode_persistent_state(session.player_state))
    fields=dict(state.character.fields);fields["level"]=level
    state.character=PlayerState(MappingProxyType(fields))
    if ticket is not None:
        slot=next(InventorySlot(i) for i in range(CARRIED_SLOTS) if InventorySlot(i) not in state.inventory)
        state.inventory[slot]=InventoryItem(slot,ItemTemplateId(ticket),
                                           MappingProxyType({"reference_kind":"SYNTHETIC_GATE_CONTROL"}))
    return replace(session,player_state=state)


def inspect(a):
    require(a.bundle.stat().st_size==361255180 and hash_file(a.bundle)==CARRIER_SHA,"carrier identity")
    q=pinned(FACING,"59249b01090f45d8de661a33378c5ff5d1734002")
    require(q["job_id"]==156110695254 and q["source_head"]=="839ae37b2e3374b2ab391de2160d2d954698e964",
            "accepted native prefix identity")
    gates=gate_records(a.npc)
    require(gates[811]["simple_terms"]==[["LV",">",29],["LV","<",50],["ITEM","=",2755]]
            and gates[851]["simple_terms"]==[["LV",">",69],["ITEM","=",2757]]
            and all(gates[g]["money_is_negative_one"] for g in SPECS),"gate conditions")
    with TemporaryDirectory(prefix="quiz-ingress-") as folder:
        args=argparse.Namespace(saves=Path(folder),client_dat_dir=a.client,npc_dir=a.npc,
            server_map_root=a.server,setup=a.setup,mapset=a.mapset,client_adrn=a.adrn)
        first,second=make_facade(args),make_facade(args)
        rows=[]
        for gate,(birth,point,direction,ticket,target) in SPECS.items():
            observed=[r for r in q["result"]["observed"] if r["gate"][0]==gate]
            require(len(observed)==2 and all(r["standing_cell"]==[point.floor_id,point.x,point.y]
                    and r["by_direction"]==["single" if i==direction else "refused" for i in range(8)]
                    for r in observed),"native facing prefix")
            start=first.new_game(birth)
            require(start==second.new_game(birth),"birth state")
            entry=follow(first,second,start,gate)
            arrived=first.continue_game(f"leg-{birth*1000+6}-{gate}")
            require(arrived==second.continue_game(f"leg-{birth*1000+6}-{gate}"),"arrival reopen")
            got,path,expanded,status,_=planned_walk(first,arrived,rect=(point.x,point.y,point.x,point.y))
            require(status=="REACHED_SOURCE_RECT" and got.player_position==point
                    and replay(first,second,arrived,path)==got,"diagonal approach")
            got=save(first,second,f"quiz-diagonal-{gate}",got)
            require(dispatch(first,got,gate,direction=direction,confirmed=True)==(got,"CONDITION_NOT_MET"),
                    "unqualified fresh player passed")
            snapshot=encode_persistent_state(got.player_state)
            checks=[]
            for level in (29,30,49,50,69,70,80):
                for item in (None,ticket,2757 if ticket==2755 else 2755):
                    state=fixture(got,level,item)
                    result,reason=dispatch(first,state,gate,direction=direction,confirmed=True)
                    allowed=eligible(gate,level,set() if item is None else {item})
                    require((result,reason)==dispatch(second,state,gate,direction=direction,confirmed=True)
                            and (reason=="REFERENCE_COMPLETE")==allowed
                            and result.player_state==state.player_state and result.world_flags==state.world_flags,
                            "independent condition control")
                    require(result.player_position==(target if allowed else point),"conditional landing")
                    checks.append(dict(level=level,item=item,allowed=allowed))
            qualified=fixture(got,30 if gate==811 else 70,ticket)
            for face in range(8):
                if face!=direction:
                    require(dispatch(first,qualified,gate,direction=face,confirmed=True)[0]==qualified,
                            "wrong direction passed")
            require(dispatch(first,qualified,gate,direction=direction,confirmed=False)[0]==qualified,
                    "unconfirmed passed")
            landed,reason=dispatch(first,qualified,gate,direction=direction,confirmed=True)
            require(reason=="REFERENCE_COMPLETE" and encode_persistent_state(got.player_state)==snapshot,
                    "reference landing or seed mutation")
            save(first,second,f"quiz-diagonal-positive-{gate}",landed)
            rows.append(dict(gate=gate,birth=birth,entry=entry,approach_commands=len(path),
                approach_expanded=expanded,standing=[point.floor_id,point.x,point.y],native_facing_direction=direction,
                target=[target.floor_id,target.x,target.y],controls=checks,actual_fresh_state_refused=True,
                fixture_landing_reopened=True))
        return dict(schema="stoneage.map-world.quiz-diagonal-ingress.r1",rows=rows,
            native_facing_prefix_evidence=True,actual_birth_approaches=len(rows),
            condition_fixtures_only=True,legitimate_ticket_acquisition_verified=False,
            native_full_dialogue_verified=False,new_active_edges=0,production_topology_changed=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(inspect(p.parse_args()),sort_keys=True))
