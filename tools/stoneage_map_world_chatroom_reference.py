"""Opt-in, bounded reconstructed chatroom commands.

The original source pins authorize only these four issuer and eight gate records.
Modern atomic inventory mutation and explicit confirmation are design choices;
this is not a native NPC interpreter or a proof of native settlement behavior.
"""
from dataclasses import dataclass, replace
from types import MappingProxyType
from tools.stoneage_map_world_chatroom_approach import PINS, require
from tools.stoneage_map_world_chatroom_native_screen import source_rows
from tools.stoneage_map_world_shop import CARRIED_SLOTS
from tools.stoneage_singleplayer_domain import MapPosition, InventoryItem, InventorySlot, ItemTemplateId
from tools.stoneage_singleplayer_persistence import encode_persistent_state, decode_persistent_state

ALL_TICKETS=frozenset((2521,2522,2523,2524,2597,2598,2599,2600,2601,2602))
PROVENANCE="recovered25:chatroom:source-pinned-reference-r1"


@dataclass(frozen=True)
class ChatroomCommandResult:
    session: object
    allowed: bool
    reason: str
    removed_ids: tuple=()
    granted_id: int|None=None


@dataclass(frozen=True)
class ChatroomReference:
    """Immutable source qualification. No arbitrary target or item ID accepted."""
    qualified_floors: tuple

    @classmethod
    def from_original(cls,npc_dir):
        rows=source_rows(npc_dir)
        require(tuple(r["floor"] for r in rows)==tuple(p[0] for p in PINS),"chatroom qualification scope")
        for row in rows:
            require(set(row["issue_delete_ids"])==ALL_TICKETS-{row["ticket"]}
                    and set(row["outbound"]["delete_ids"])==ALL_TICKETS-{row["ticket"]}
                    and set(row["inbound"]["delete_ids"])==ALL_TICKETS|{2609},
                    "chatroom exact deletion set drift")
        return cls(tuple(r["floor"] for r in rows))

    def execute(self,session,action,floor,*,facing,confirmed):
        def deny(reason):return ChatroomCommandResult(session,False,reason)
        if session.world_profile!="recovered25" or type(floor) is not int or floor not in self.qualified_floors:
            return deny("UNQUALIFIED_PROFILE_OR_SOURCE")
        pin=next((p for p in PINS if p[0]==floor),None)
        if pin is None or action not in ("issue","outbound","inbound"):
            return deny("UNKNOWN_REFERENCE_COMMAND")
        _,ticket,y,issuer_hash,_,_=pin
        start,dxdy,target,delete=(
            (MapPosition(floor,16,16),(1,0),None,ALL_TICKETS-{ticket}) if action=="issue" else
            (MapPosition(floor,14,14),(0,-1),MapPosition(110,37,y),ALL_TICKETS-{ticket}) if action=="outbound" else
            (MapPosition(110,36,y-1),(1,0),MapPosition(floor,13,13),ALL_TICKETS|{2609}))
        if session.player_position!=start or facing!=dxdy:
            return deny("SOURCE_POSITION_OR_FACING_REQUIRED")
        if confirmed is not True:return deny("CONFIRMATION_REQUIRED")
        state=session.player_state
        if state.character is None:return deny("NO_CHARACTER")
        level=state.character.fields.get("level")
        if type(level) is not int or level<1:return deny("LEVEL_REQUIRED")
        # Do not guess stack count, equipped-ticket or old out-of-capacity semantics.
        if any(not isinstance(s,InventorySlot) or not isinstance(i,InventoryItem) or
               s!=i.slot or not 0<=s.value<CARRIED_SLOTS for s,i in state.inventory.items()):
            return deny("UNSUPPORTED_CARRIED_SLOT")
        if any(i.template_id.value in ALL_TICKETS|{2609} for i in state.equipment.values()):
            return deny("UNSUPPORTED_EQUIPPED_TICKET")
        count=sum(i.template_id.value==ticket for i in state.inventory.values())
        if action=="issue" and count:return deny("ALREADY_HAS_TICKET")
        if action!="issue" and count!=1:return deny("ONE_MATCHING_TICKET_REQUIRED")
        # Conservative atomic reference: full bag denied unless a listed deletion frees a slot.
        kept={s:i for s,i in state.inventory.items() if i.template_id.value not in delete}
        free=[i for i in range(CARRIED_SLOTS) if InventorySlot(i) not in kept]
        if action=="issue" and not free:return deny("INVENTORY_FULL")
        removed=tuple(i.template_id.value for s,i in sorted(state.inventory.items()) if s not in kept)
        copy=decode_persistent_state(encode_persistent_state(state))
        for s in tuple(copy.inventory):
            if s not in kept:del copy.inventory[s]
        if action=="issue":
            slot=InventorySlot(free[0])
            copy.inventory[slot]=InventoryItem(slot,ItemTemplateId(ticket),MappingProxyType({
                "reference_kind":"CHATROOM_TICKET_NUMERIC_ONLY","source_script_sha256":issuer_hash,
                "source_receipt":PROVENANCE}))
        result=replace(session,player_state=copy,player_position=target or start)
        return ChatroomCommandResult(result,True,"REFERENCE_COMMAND_COMPLETE",removed,
                                     ticket if action=="issue" else None)


def dispatch_reference(facade,session,reference,action,floor,*,facing,confirmed):
    """Map-stage opt-in adapter over the unchanged public facade.

    Materialize the authoritative source and destination using its existing
    validation path. No change to historical coordinator or facade code.
    """
    require(isinstance(reference,ChatroomReference),"qualified chatroom reference required")
    facade.read_viewport(session,radius=1)
    result=reference.execute(session,action,floor,facing=facing,confirmed=confirmed)
    if result.allowed:
        facade.read_viewport(result.session,radius=1)
    return result


def verify_chatroom_roundtrips(facade,independent,approaches,npc_dir):
    """Start only with the accepted actual approach saves; independent command replay."""
    from tools.stoneage_map_world_priority_ingress_walk import planned_walk,replay_save
    left=ChatroomReference.from_original(npc_dir)
    right=ChatroomReference.from_original(npc_dir)
    rows=[]
    def held(s):return sorted(i.template_id.value for i in s.player_state.inventory.values())
    def command(a,b,action,floor,facing,confirmed=True):
        x=dispatch_reference(facade,a,left,action,floor,facing=facing,confirmed=confirmed)
        y=dispatch_reference(independent,b,right,action,floor,facing=facing,confirmed=confirmed)
        require(x==y,"chatroom independent command drift")
        return x
    def save(key,s):
        require(facade.read_viewport(s,radius=1)==independent.read_viewport(s,radius=1),
                "chatroom reference payload drift")
        facade.save_game(key,s)
        require(independent.continue_game(key)==s,"chatroom reference reopen drift")
    def walk(key,target,next_key):
        s=facade.continue_game(key)
        require(independent.continue_game(key)==s,"chatroom walk seed drift")
        require(s.player_position.floor_id==target.floor_id,"chatroom walk floor drift")
        got,commands,_,status,_=planned_walk(facade,s,rect=(target.x,target.y,target.x,target.y))
        require(got is not None and status=="REACHED_SOURCE_RECT" and got.player_position==target,
                "chatroom reference approach failed")
        replay_save(facade,independent,key,commands,got,next_key)
        return got,len(commands)
    for row in approaches["rows"]:
        floor=row["floor"];ticket=row["ticket"]
        require(row["status"]=="COUNTER_AND_GATE_REACHED","chatroom reference requires actual counter and gate")
        key=next(x["destination_save"] for x in row["counter_attempts"] if x["status"]=="REACHED_SOURCE_RECT")
        start=facade.continue_game(key);other=independent.continue_game(key)
        require(start==other and ticket not in held(start),"chatroom fresh issuer seed drift")
        remote=command(start,other,"outbound",floor,(0,-1))
        require(not remote.allowed and remote.session==start,"chatroom remote gate not refused")
        issue=command(start,other,"issue",floor,(1,0))
        require(issue.allowed and issue.granted_id==ticket and held(issue.session).count(ticket)==1,
                "chatroom reference issue failed")
        require(not command(issue.session,issue.session,"issue",floor,(1,0)).allowed,"duplicate ticket grant")
        issue_key=f"chatroom-reference-{floor}-issued"
        save(issue_key,issue.session)
        gate,steps=walk(issue_key,MapPosition(floor,14,14),f"chatroom-reference-{floor}-gate")
        denied=command(gate,gate,"outbound",floor,(0,-1),False)
        require(not denied.allowed and denied.session==gate,"chatroom unconfirmed gate moved")
        # Use an independently reopened actual no-ticket approach, not a fabricated state.
        empty=facade.continue_game(row["gate_attempt"]["destination_save"])
        empty2=independent.continue_game(row["gate_attempt"]["destination_save"])
        no_ticket=command(empty,empty2,"outbound",floor,(0,-1))
        require(not no_ticket.allowed and no_ticket.session==empty,"chatroom no-ticket gate moved")
        gate=facade.continue_game(f"chatroom-reference-{floor}-gate")
        arrival=command(gate,independent.continue_game(f"chatroom-reference-{floor}-gate"),"outbound",floor,(0,-1))
        require(arrival.allowed and arrival.session.player_position==MapPosition(*row["target"])
                and ticket in held(arrival.session),"chatroom reference outbound failed")
        arr_key=f"chatroom-reference-{floor}-110"
        save(arr_key,arrival.session)
        back_pos=MapPosition(110,36,row["target"][2]-1)
        back,back_steps=walk(arr_key,back_pos,f"chatroom-reference-{floor}-return-gate")
        returned=command(back,independent.continue_game(f"chatroom-reference-{floor}-return-gate"),"inbound",floor,(1,0))
        require(returned.allowed and returned.session.player_position==MapPosition(*row["return_target"])
                and ticket not in held(returned.session),"chatroom reference return failed")
        require(returned.session.player_state==start.player_state and returned.session.world_flags==start.world_flags,
                "chatroom reference roundtrip changed unrelated state")
        save(f"chatroom-reference-{floor}-returned",returned.session)
        rows.append(dict(floor=floor,ticket=ticket,actual_gate_moves=steps,actual_return_moves=back_steps,
                         arrival=row["target"],return_position=row["return_target"],arrival_save=arr_key,
                         independently_replayed=True,independent_disk_reopen=True,
                         remote_and_no_ticket_and_unconfirmed_refused=True,
                         ticket_granted_and_consumed=True,unchanged_gold_and_unrelated_state=True))
    return dict(schema="stoneage.map-world.chatroom-reference-roundtrip.r1",rows=rows,
                reconstructed_reference=True,original_native_execution=False,
                native_settlement_verified=False,desktop_enabled=False,
                new_reference_arrival_floor_ids=[110] if rows else [],
                raw_assets_published=False)


def expand_chatroom_arrivals(facade,independent,roundtrips,ordinary_origins):
    """Only expand from the independently persisted, successful reference arrivals."""
    from tools.stoneage_map_world_priority_ingress_walk import expand_priority_arrivals,ordinary_reachable
    rows=roundtrips["rows"]
    require(len(rows)==4 and {r["floor"] for r in rows}=={p[0] for p in PINS},
            "chatroom roundtrip seed scope")
    require(all(r["independently_replayed"] and r["independent_disk_reopen"] and
                r["ticket_granted_and_consumed"] for r in rows),"unverified chatroom seed")
    seeds={r["arrival_save"]:MapPosition(*r["arrival"]) for r in rows}
    require(len(seeds)==4 and {p.floor_id for p in seeds.values()}=={110},"chatroom seed identity")
    topology=facade.coordinator.topology
    ordinary=ordinary_reachable(topology,ordinary_origins)
    require(ordinary_reachable(topology,{110})-ordinary==set(range(110,117)),
            "chatroom ordinary subgraph drift")
    result=expand_priority_arrivals(facade,independent,seeds,ordinary_origins,max_attempts=24)
    require(result["graph_additional_candidate_floor_ids"]==list(range(111,117)),
            "chatroom child candidate scope drift")
    require(set(result["newly_verified_floor_ids"])<=set(range(111,117)),
            "chatroom unexpected child arrival")
    return dict(**result,reference_seed=True,original_native_execution=False,
                desktop_enabled=False,
                total_reference_arrival_floor_ids=[110,*result["newly_verified_floor_ids"]])
