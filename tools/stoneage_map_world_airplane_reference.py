"""Isolated endpoint reference for exact original Airplane routes.

The original route motion, waittime units and boarding/return semantics are OPEN.
The reference uses an explicit parameter-unit fixture and atomic debit, not a
native transport simulation or an enabled desktop interaction.
"""
from dataclasses import dataclass,replace
from hashlib import sha256
from types import MappingProxyType
import re
from tools.stoneage_map_world_airplane_approach import PINS,CREATE,source_rows,exact_field
from tools.stoneage_transport_usage_probe import merge_file
from tools.stoneage_map_world_chatroom_approach import require,position
from tools.stoneage_singleplayer_domain import MapPosition,PlayerState
from tools.stoneage_singleplayer_persistence import encode_persistent_state,decode_persistent_state

CREATE_SHA="1083c890f2cb8a0218ae5c0d2e05533b3f4ee5660c264889ba8a8ac6068f92bf"
SOURCES=(2000,4000)
FEE=1000
WAIT=180
CHILDREN=frozenset((400,6004,6005,6006,6009))

@dataclass(frozen=True)
class AirplaneEndpointReference:
    denied: tuple

    @classmethod
    def from_original(cls,npc_dir):
        require(sha256((npc_dir/CREATE).read_bytes()).hexdigest()==CREATE_SHA,"Airplane CREATE SHA drift")
        rows=source_rows(npc_dir)
        qualified=[]
        for row in rows:
            if row["source_floor"] not in SOURCES:continue
            require(row["source_rect"]==row["first"][1:]+row["first"][1:]
                    and not any(row["optional_fields_present"].values()),"Airplane source controls drift")
            raw=exact_field(merge_file(npc_dir/row["argument_path"]),b"denieditem")
            require(raw is not None,"Airplane denieditem missing")
            ids=tuple(sorted(set(int(x) for x in re.findall(rb"\d+",raw))))
            require(403 in ids and 2403 not in ids,"Airplane item source drift")
            qualified.append((row["source_floor"],ids))
        require(tuple(x[0] for x in qualified)==SOURCES,"Airplane source qualification drift")
        return cls(tuple(qualified))

    def dispatch(self,facade,session,source,*,confirmed,elapsed_fixture):
        denied=lambda reason:(session,reason,0)
        pin=next((p for p in PINS if p[4][0]==source),None)
        if source not in SOURCES or source not in dict(self.denied) or pin is None or session.world_profile!="recovered25":
            return denied("UNQUALIFIED_SOURCE")
        first,last=pin[4:]
        p=session.player_position
        if p.floor_id!=first[0] or max(abs(p.x-first[1]),abs(p.y-first[2]))!=1:
            return denied("ADJACENT_SOURCE_REQUIRED")
        if confirmed is not True:return denied("CONFIRMATION_REQUIRED")
        if type(elapsed_fixture) is not int or elapsed_fixture!=WAIT:return denied("WAIT_FIXTURE_REQUIRED")
        state=session.player_state
        if state.character is None:return denied("NO_CHARACTER")
        gold=state.character.fields.get("gold")
        if type(gold) is not int or gold<FEE:return denied("INSUFFICIENT_OR_UNKNOWN_STONE")
        # Conservative reference: check both carried and equipped items, do not
        # remove anything or pretend to know the original equipment scope.
        blocked=set(dict(self.denied)[source])
        if any(i.template_id.value in blocked for i in (*state.inventory.values(),*state.equipment.values())):
            return denied("DENIED_ITEM")
        facade.read_viewport(session,radius=1)
        copy=decode_persistent_state(encode_persistent_state(state))
        fields=dict(copy.character.fields);fields["gold"]=gold-FEE
        copy.character=PlayerState(MappingProxyType(fields))
        candidate=replace(session,player_state=copy,player_position=MapPosition(*last))
        facade.read_viewport(candidate,radius=1)
        return candidate,"REFERENCE_ENDPOINT",FEE


def verify_airplane_endpoints(facade,independent,approaches,npc_dir):
    left=AirplaneEndpointReference.from_original(npc_dir)
    right=AirplaneEndpointReference.from_original(npc_dir)
    expected={p[4][0]:p for p in PINS}
    rows=approaches["rows"]
    require(len(rows)==len(expected) and {r["source_floor"] for r in rows}==set(expected),
            "Airplane approach scope drift")
    require(sum(r["status"]=="ADJACENT_REACHED" for r in rows)==approaches["adjacent_reached_count"],
            "Airplane approach count drift")
    result=[];seeds={}
    for row in rows:
        s=row["source_floor"];pin=expected[s];first,last=pin[4:]
        require(row["create_sha256"]==CREATE_SHA and row["create_ordinal"]==pin[0]
                and row["argument_sha256"]==pin[2] and row["first"]==list(first)
                and row["last"]==list(last),"Airplane approach identity drift")
        out=dict(source=s,target=list(last),status=row["status"])
        result.append(out)
        if s not in SOURCES or row["status"]!="ADJACENT_REACHED":continue
        require(all(row.get(k) is True for k in ("independent_replay_verified","independent_disk_reopen_verified",
                    "payload_verified","player_state_preserved","first_coordinate_canonical","last_coordinate_canonical")),
                "Airplane approach unverified")
        key=row["approach_save"];p=MapPosition(*row["approach"])
        require(key==f"airplane-6000-approach-{s}" and p.floor_id==s
                and max(abs(p.x-first[1]),abs(p.y-first[2]))==1,"Airplane approach receipt drift")
        state=facade.continue_game(key);other=independent.continue_game(key)
        require(state==other and state.player_position==p,"Airplane origin save drift")
        require(left.dispatch(facade,state,s,confirmed=False,elapsed_fixture=WAIT)==(state,"CONFIRMATION_REQUIRED",0)
                and left.dispatch(facade,state,s,confirmed=True,elapsed_fixture=WAIT-1)==(state,"WAIT_FIXTURE_REQUIRED",0),
                "Airplane negative gate drift")
        a,reason,fee=left.dispatch(facade,state,s,confirmed=True,elapsed_fixture=WAIT)
        require((a,reason,fee)==right.dispatch(independent,other,s,confirmed=True,elapsed_fixture=WAIT),
                "Airplane independent reference drift")
        out.update(status=reason,fee=fee)
        if reason!="REFERENCE_ENDPOINT":continue
        copy=decode_persistent_state(encode_persistent_state(state.player_state))
        fields=dict(copy.character.fields);fields["gold"]-=FEE
        copy.character=PlayerState(MappingProxyType(fields))
        require(fee==FEE and a.player_position==MapPosition(*last) and a.player_state==copy
                and a.world_flags==state.world_flags,"Airplane endpoint or debit drift")
        require(facade.read_viewport(a,radius=1)==independent.read_viewport(a,radius=1),"Airplane payload drift")
        slot=f"airplane-reference-{s}-6000"
        facade.save_game(slot,a)
        require(independent.continue_game(slot)==a,"Airplane endpoint reopen drift")
        out.update(arrival=position(a.player_position),arrival_save=slot,only_gold_changed=True,
                   independent_replay_verified=True,independent_disk_reopen_verified=True,payload_verified=True)
        seeds[slot]=a.player_position
    return dict(schema="stoneage.map-world.airplane-endpoint-reference.r1",rows=result,
                reference_arrival_floor_ids=sorted({p.floor_id for p in seeds.values()}),
                wait_parameter_fixture_only=True,native_transport_execution=False,intermediate_route_executed=False,
                desktop_enabled=False,new_active_edges=0,newly_verified_floor_ids=[]),seeds


def expand_airplane_endpoints(facade,independent,seeds,ordinary_origins):
    from tools.stoneage_map_world_priority_ingress_walk import expand_priority_arrivals,ordinary_reachable
    expected={f"airplane-reference-{p[4][0]}-6000":MapPosition(*p[5]) for p in PINS if p[4][0] in SOURCES}
    require(all(k in expected and v==expected[k] for k,v in seeds.items()),"Airplane expansion seed drift")
    ordinary=ordinary_reachable(facade.coordinator.topology,ordinary_origins)
    potential=ordinary_reachable(facade.coordinator.topology,{6000})-ordinary-{6000} if seeds else set()
    require(potential<=CHILDREN,"Airplane ordinary child scope drift")
    report=expand_priority_arrivals(facade,independent,seeds,ordinary_origins,max_attempts=16)
    require(set(report["graph_additional_candidate_floor_ids"])==potential and
            set(report["newly_verified_floor_ids"])<=potential,"Airplane ordinary expansion drift")
    for row in report["attempts"]:
        if row["status"]!="REACHED":continue
        origin=facade.continue_game(row["origin_save"]);end=facade.continue_game(row["destination_save"])
        require(end.player_state==origin.player_state and end.world_flags==origin.world_flags,
                "Airplane ordinary continuation changed paid state")
    return dict(**report,reference_seed=True,native_transport_execution=False,desktop_enabled=False)
