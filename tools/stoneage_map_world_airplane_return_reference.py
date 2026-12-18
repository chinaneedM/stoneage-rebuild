"""Isolated third-route reverse endpoint fixture; not original transport execution."""
from dataclasses import dataclass,replace
from types import MappingProxyType
import json,re
from tools.stoneage_map_world_airplane_approach import source_rows,exact_field,PINS
from tools.stoneage_map_world_airplane_reference import CREATE_SHA
from tools.stoneage_transport_usage_probe import merge_file
from tools.stoneage_map_world_chatroom_approach import require,position
from tools.stoneage_map_world_regional_transport_frontier import turnaround_reference
from tools.stoneage_singleplayer_domain import MapPosition,PlayerState
from tools.stoneage_singleplayer_persistence import encode_persistent_state,decode_persistent_state

STATION=MapPosition(6000,42,84)
TARGET=MapPosition(5100,43,37)
FEE=1000
WAIT=180
FLAGS=("independent_replay_verified","independent_disk_reopen_verified","payload_verified","player_state_preserved")

@dataclass(frozen=True)
class ReverseEndpointReference:
    denied: tuple

    @classmethod
    def from_original(cls,npc_dir):
        row=next(r for r in source_rows(npc_dir) if r["source_floor"]==5100)
        require(row["create_sha256"]==CREATE_SHA and row["create_ordinal"]==2
                and row["argument_sha256"]==PINS[2][2] and row["first"]==position(TARGET)
                and row["last"]==position(STATION) and row["source_rect"]==[43,37,43,37]
                and row["controls"]==dict(routenum=1,waittime=WAIT,needstone=FEE,oneway=0)
                and row["route_point_count"]==16 and not any(row["optional_fields_present"].values()),
                "third route original identity drift")
        model=turnaround_reference(16,0,WAIT)
        require(model["reverse_waiting_mode"] is True and model["reverse_first_index"]==15
                and model["native_execution"] is False,"descendant return fixture drift")
        raw=exact_field(merge_file(npc_dir/row["argument_path"]),b"denieditem")
        require(raw is not None,"third route denieditem missing")
        ids=tuple(sorted(set(int(x) for x in re.findall(rb"\d+",raw))))
        require(403 in ids and 2403 not in ids,"third route original denieditem drift")
        return cls(ids)

    def dispatch(self,facade,session,*,confirmed,elapsed_fixture):
        denied=lambda reason:(session,reason,0)
        p=session.player_position
        if session.world_profile!="recovered25" or p.floor_id!=STATION.floor_id or abs(p.x-STATION.x)+abs(p.y-STATION.y)!=1:
            return denied("ADJACENT_REFERENCE_STATION_REQUIRED")
        if confirmed is not True:return denied("CONFIRMATION_REQUIRED")
        if type(elapsed_fixture) is not int or elapsed_fixture!=WAIT:return denied("WAIT_FIXTURE_REQUIRED")
        state=session.player_state
        if state.character is None:return denied("NO_CHARACTER")
        gold=state.character.fields.get("gold")
        if type(gold) is not int or gold<FEE:return denied("INSUFFICIENT_OR_UNKNOWN_STONE")
        if any(i.template_id.value in self.denied for i in (*state.inventory.values(),*state.equipment.values())):
            return denied("DENIED_ITEM")
        facade.read_viewport(session,radius=1)
        copy=decode_persistent_state(encode_persistent_state(state))
        fields=dict(copy.character.fields);fields["gold"]=gold-FEE
        copy.character=PlayerState(MappingProxyType(fields))
        candidate=replace(session,player_state=copy,player_position=TARGET)
        facade.read_viewport(candidate,radius=1)
        return candidate,"REVERSE_REFERENCE_ENDPOINT",FEE

def verify_reverse_endpoint(facade,independent,approach,npc_dir):
    left=ReverseEndpointReference.from_original(npc_dir)
    right=ReverseEndpointReference.from_original(npc_dir)
    route=approach["source_route"]
    require(approach["candidate_station"]==position(STATION) and approach["candidate_destination"]==position(TARGET)
            and route["argument_sha256"]==PINS[2][2] and route["create_sha256"]==CREATE_SHA
            and approach["native_transport_execution"] is False and approach["reverse_boarding_verified"] is False,
            "return approach receipt drift")
    result=dict(schema="stoneage.map-world.airplane-reverse-endpoint-reference.r1",
                station=position(STATION),target=position(TARGET),status=approach["status"],fee=0,
                reference_arrival_floor_ids=[],descendant_turnaround_fixture=True,
                wait_parameter_fixture_only=True,native_transport_execution=False,
                reverse_boarding_verified=False,intermediate_route_executed=False,
                desktop_enabled=False,new_active_edges=0,newly_verified_floor_ids=[])
    if approach["status"]!="ADJACENT_REACHED":return result,{}
    require(all(approach.get(k) is True for k in FLAGS)
            and approach["approach_save"]=="airplane-return-5100-approach","unverified return approach")
    key=approach["approach_save"];a=facade.continue_game(key);b=independent.continue_game(key)
    require(a==b and position(a.player_position)==approach["approach"],"return approach reopen drift")
    require(left.dispatch(facade,a,confirmed=False,elapsed_fixture=WAIT)==(a,"CONFIRMATION_REQUIRED",0)
            and left.dispatch(facade,a,confirmed=True,elapsed_fixture=WAIT-1)==(a,"WAIT_FIXTURE_REQUIRED",0),
            "return reference negative gate drift")
    arrived,reason,fee=left.dispatch(facade,a,confirmed=True,elapsed_fixture=WAIT)
    require((arrived,reason,fee)==right.dispatch(independent,b,confirmed=True,elapsed_fixture=WAIT),
            "return reference independent execution drift")
    result.update(status=reason,fee=fee)
    if reason!="REVERSE_REFERENCE_ENDPOINT":return result,{}
    copy=decode_persistent_state(encode_persistent_state(a.player_state))
    fields=dict(copy.character.fields);fields["gold"]-=FEE
    copy.character=PlayerState(MappingProxyType(fields))
    require(arrived.player_state==copy and arrived.world_flags==a.world_flags and arrived.player_position==TARGET
            and facade.read_viewport(arrived,radius=1)==independent.read_viewport(arrived,radius=1),
            "return reference arrival state/payload drift")
    slot="airplane-reverse-reference-5100"
    facade.save_game(slot,arrived)
    require(independent.continue_game(slot)==arrived,"return reference disk reopen drift")
    result.update(reference_arrival_floor_ids=[5100],arrival=position(TARGET),arrival_save=slot,
                  independent_replay_verified=True,payload_verified=True,independent_disk_reopen_verified=True,
                  only_gold_changed=True)
    return result,{slot:TARGET}

def expand_reverse_region(facade,independent,seeds,origins):
    from tools.stoneage_map_world_priority_ingress_walk import expand_priority_arrivals,ordinary_reachable
    from tools.stoneage_map_world_regional_transport_frontier import census,read_pinned,pinned_json,GEOMETRY,COVERAGE,WARP,TRANSIT
    require(not seeds or seeds=={"airplane-reverse-reference-5100":TARGET},"reverse seed drift")
    raw=set(census(read_pinned(GEOMETRY),json.loads(read_pinned(COVERAGE)),pinned_json(WARP),pinned_json(TRANSIT))["raw_region_floor_ids"])
    topology=facade.coordinator.topology
    potential=ordinary_reachable(topology,{5100})-ordinary_reachable(topology,origins)-{5100} if seeds else set()
    require(potential<=raw-{5100},"reverse region active closure outside pinned scope")
    report=expand_priority_arrivals(facade,independent,seeds,origins,max_attempts=32,save_prefix="reverse5100-frontier")
    require(set(report["graph_additional_candidate_floor_ids"])==potential and set(report["newly_verified_floor_ids"])<=potential,
            "reverse expansion receipt drift")
    for row in report["attempts"]:
        if row["status"]!="REACHED":continue
        start=facade.continue_game(row["origin_save"]);end=facade.continue_game(row["destination_save"])
        require(start.player_state==end.player_state and start.world_flags==end.world_flags,"reverse region paid state drift")
    return dict(**report,reference_seed=True,native_transport_execution=False,desktop_enabled=False)
