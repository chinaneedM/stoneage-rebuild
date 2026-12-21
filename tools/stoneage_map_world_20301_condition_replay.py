"""20301 event-gated corridor: source-qualified, isolated reference only.

Do not grant event completion, implement quests, or activate a free portal.
Explicit predicate fixtures are not authentic player event history.
"""
import argparse
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_inventory_audit import ROOT, require
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_blocked_gate_walk import gate_records
from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA, hash_file
from tools.stoneage_map_world_start import make_facade
from tools.stoneage_map_world_priority_ingress_walk import planned_walk
from tools.stoneage_map_world_preserved_corridors import follow, replay, save
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_persistence import encode_persistent_state

SOURCE=MapPosition(20301,200,39)
APPROACH=MapPosition(20301,200,38)
TARGET=MapPosition(20301,200,41)
SCOPE=set(range(20302,20310))
ACCESS=ROOT/"STONEAGE-MAP-WORLD-ACCESS-EVIDENCE-CI-20261220.json"
TERMS=[[["LV",">",0],["ENDEV","=",4],["ENDEV","=",40]],
       [["LV",">",0],["ENDEV","=",4],["NOWEV","=",40]]]


def predicate(level, ended, active):
    """Explicit fixture inputs, not an interpreter for arbitrary event scripts."""
    require(type(level) is int and isinstance(ended,frozenset) and isinstance(active,frozenset),
            "unsupported reference input")
    return level>0 and 4 in ended and (40 in ended or 40 in active)


def dispatch(facade,session,*,facing,confirmed,ended,active):
    if session.player_position!=APPROACH or facing!=(0,1) or session.world_profile!="recovered25":
        return session,"POSITION_OR_FACING_REQUIRED"
    if confirmed is not True:
        return session,"CONFIRMATION_REQUIRED"
    char=session.player_state.character
    level=char.fields.get("level") if char is not None else None
    if type(level) is not int or not predicate(level,ended,active):
        return session,"CONDITION_NOT_MET"
    result=replace(session,player_position=TARGET)
    facade.read_viewport(result,radius=1)
    return result,"REFERENCE_COMPLETE"


def inspect(a, *, inspect_returns=None):
    require(a.bundle.stat().st_size==361255180 and hash_file(a.bundle)==CARRIER_SHA,"carrier identity")
    prior=json.loads(pinned(ACCESS,"db6a36018fa76bbc7dcdcd2a26527c9c5d924381"))
    gates=gate_records(a.npc)
    expected={r["point"][0]:r for r in prior["gate_walk"]["gates"]}
    require(gates==expected and gates[20301]["comma_segments"]==TERMS
            and gates[20301]["money_is_negative_one"],"original gate source drift")
    with TemporaryDirectory(prefix="cave20301-") as folder:
        args=argparse.Namespace(saves=Path(folder),client_dat_dir=a.client,npc_dir=a.npc,
            server_map_root=a.server,setup=a.setup,mapset=a.mapset,client_adrn=a.adrn)
        first,second=make_facade(args),make_facade(args)
        graph=first.coordinator.topology
        require(len(graph.maps)==826 and len(graph.legacy_warps)==2724,"ordinary baseline")
        start=first.new_game(3)
        require(start==second.new_game(3),"fresh birth mismatch")
        entry=follow(first,second,start,20301)
        # follow saves each leg using the original starting floor.
        arrived=first.continue_game("leg-3006-20301")
        require(arrived==second.continue_game("leg-3006-20301"),"arrival save")
        got,path,expanded,status,_=planned_walk(first,arrived,rect=(200,38,200,38),limit=32768)
        require(status=="REACHED_SOURCE_RECT" and got.player_position==APPROACH
                and replay(first,second,arrived,path)==got,"actual gate approach")
        got=save(first,second,"20301-reference-approach",got)
        original=encode_persistent_state(got.player_state)
        checks=[]
        for ended,active in (((),()),((4,),()),((40,),()),((),(40,)),
                             ((4,40),()),((4,),(40,)),((4,40),(40,))):
            e,n=frozenset(ended),frozenset(active)
            result,reason=dispatch(first,got,facing=(0,1),confirmed=True,ended=e,active=n)
            require((result,reason)==dispatch(second,got,facing=(0,1),confirmed=True,ended=e,active=n),
                    "independent predicate fixture")
            allow=predicate(got.player_state.character.fields["level"],e,n)
            require((reason=="REFERENCE_COMPLETE")==allow and
                    (result.player_position==TARGET if allow else result==got),"condition reference drift")
            require(result.player_state==got.player_state and result.world_flags==got.world_flags,
                    "fixture mutated persistent data")
            checks.append(dict(ended=list(ended),active=list(active),allowed=allow))
        e,n=frozenset({4,40}),frozenset()
        for facing,confirmed in (((0,-1),True),((0,1),False)):
            require(dispatch(first,got,facing=facing,confirmed=confirmed,ended=e,active=n)[0]==got,
                    "rejected interaction mutated state")
        landed,reason=dispatch(first,got,facing=(0,1),confirmed=True,ended=e,active=n)
        require(reason=="REFERENCE_COMPLETE" and encode_persistent_state(got.player_state)==original,
                "positive reference")
        landed=save(first,second,"20301-reference-landing",landed)
        # Fork from the independently reopened landing for each target;
        # record movement failures rather than manufacturing a route.
        reached=[]
        held=[]
        arrivals={}
        for floor in sorted(SCOPE):
            try:
                tail=follow(first,second,landed,floor)
            except ValueError as exc:
                held.append(dict(floor=floor,reason=str(exc)[:180]))
                continue
            reached.append(dict(floor=floor,tail=tail))
            if inspect_returns is not None:
                state=first.continue_game(f"leg-20301-{floor}")
                require(state==second.continue_game(f"leg-20301-{floor}"),"arrival reopen drift")
                arrivals[floor]=save(first,second,f"20301-return-start-{floor}",state)
        report=dict(schema="stoneage.map-world.20301-condition-replay.r1",
            source=gates[20301],fresh_birth_entry=entry,approach_commands=len(path),
            approach_expanded=expanded,checks=checks,reached=reached,held=held,
            condition_fixtures_only=True,authentic_event_progress_verified=False,
            local_reference_transaction_verified=True,native_full_transaction_verified=False,
            new_active_edges=0,production_topology_changed=False,raw_assets_published=False)
        if inspect_returns is not None:
            return report,inspect_returns(first,second,arrivals)
        return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(inspect(p.parse_args()),sort_keys=True))
