"""Bounded solo dojo admission reference from two exact original source pairs.
Modern atomic debit is not certification of native window or battle behavior.
"""
from dataclasses import dataclass,replace
from hashlib import sha256
from types import MappingProxyType
from tools.stoneage_map_world_chatroom_approach import source_binding,require
from tools.stoneage_transport_usage_probe import iter_blocks
from tools.stoneage_singleplayer_domain import MapPosition,PlayerState
from tools.stoneage_singleplayer_persistence import encode_persistent_state,decode_persistent_state

PINS=(
    (1020,1021,"genout/wpm_1020_18_12","3dcfe2a47b183b1a57187864950fff5580ed214607bc737fe957315782f37dc2",
     "genout/shop_m.create","d540e9a1354a0f82839cd30ab315a6dee4a3b0299744a0f63ae5ee461c5b587b",15),
    (3020,3021,"genout/wpm_3020_18_12","6c3cdc67f222468779653941458aea7e78ecf4de8fcc08b50ce97cb1cc384413",
     "genout/shop_m2.create","ef0447f668939f9257f62467d1a6194d34955e22ab7e334aa232865127905651",22),
)

def source_fields(raw,target):
    fields={}
    for line in raw.splitlines():
        if not line.strip():continue
        k,sep,v=line.partition(b":")
        require(sep and k not in fields,"dojo field shape")
        fields[k]=v
    require(set(fields)=={b"WARP",b"FREE",b"MONEY",b"FreeMsg",b"PayMsg",b"PartyMsg",b"MoneyMsg"},
            "dojo exact fields drift")
    require(fields[b"WARP"]==f"{target},400,130".encode() and fields[b"FREE"]==b"" and
            fields[b"MONEY"]==b"LV*5","dojo fee source drift")
    require(fields[b"PayMsg"].count(b"%4d")==fields[b"PayMsg"].count(b"%8d")==1 and
            fields[b"PayMsg"].count(b"%")==2,"dojo message format drift")
    return fields

@dataclass(frozen=True)
class DojoPaidReference:
    qualified:tuple

    @classmethod
    def from_original(cls,npc_dir):
        for s,t,script,digest,create,create_hash,ordinal in PINS:
            p=npc_dir/create
            require(sha256(p.read_bytes()).hexdigest()==create_hash,"dojo CREATE SHA")
            b=source_binding(npc_dir,list(iter_blocks(p)),ordinal,s,(18,12),script,digest,"npcgen_warpman")
            require(b["direction"]==6,"dojo facing drift")
            source_fields((npc_dir/script).read_bytes(),t)
        return cls(tuple(p[0] for p in PINS))

    def dispatch(self,facade,session,source,*,facing,confirmed):
        facade.read_viewport(session,radius=1)
        pin=next((p for p in PINS if p[0]==source),None)
        if pin is None or source not in self.qualified or session.world_profile!="recovered25":
            return session,"UNQUALIFIED_SOURCE",0
        if session.player_position not in (MapPosition(source,17,12),MapPosition(source,16,12)) or facing!=(1,0):
            return session,"POSITION_OR_FACING_REQUIRED",0
        if confirmed is not True:return session,"CONFIRMATION_REQUIRED",0
        character=session.player_state.character
        if character is None:return session,"NO_CHARACTER",0
        level=character.fields.get("level");gold=character.fields.get("gold")
        if type(level) is not int or level<1 or type(gold) is not int or gold<0:
            return session,"UNKNOWN_LEVEL_OR_GOLD",0
        fee=5*level
        if gold<fee:return session,"INSUFFICIENT_STONE",0
        # The local runtime is single-player only. No party or arena battle simulated.
        state=decode_persistent_state(encode_persistent_state(session.player_state))
        fields=dict(state.character.fields);fields["gold"]=gold-fee
        state.character=PlayerState(MappingProxyType(fields))
        candidate=replace(session,player_state=state,player_position=MapPosition(pin[1],400,130))
        facade.read_viewport(candidate,radius=1)
        return candidate,"REFERENCE_COMPLETE",fee


def verify_dojo_paid_routes(facade,independent,starts,npc_dir):
    from tools.stoneage_map_world_priority_ingress_walk import planned_walk,replay_save
    a=DojoPaidReference.from_original(npc_dir);b=DojoPaidReference.from_original(npc_dir)
    rows=[]
    for s,t,*_ in PINS:
        row=dict(source=s,target=t,status="NO_VERIFIED_SOURCE",attempts=[])
        rows.append(row)
        keys=sorted((k for k,p in starts.items() if p.floor_id==s),key=lambda k:(max(abs(starts[k].x-18),abs(starts[k].y-12)),k))
        for key in keys:
            for distance in (1,2):
                start=facade.continue_game(key)
                require(start.player_position==starts[key] and independent.continue_game(key)==start,"dojo seed drift")
                got,commands,expanded,status,_=planned_walk(facade,start,rect=(18-distance,12,18-distance,12))
                row["attempts"].append(dict(origin=key,distance=distance,commands=len(commands),expanded=expanded,status=status))
                if got is None:continue
                approach=f"dojo-paid-{s}-approach"
                replay_save(facade,independent,key,commands,got,approach)
                require(got.player_state==start.player_state and got.world_flags==start.world_flags,"dojo approach mutation")
                require(a.dispatch(facade,got,s,facing=(1,0),confirmed=False)==(got,"CONFIRMATION_REQUIRED",0),
                        "dojo unconfirmed debit")
                result,reason,fee=a.dispatch(facade,got,s,facing=(1,0),confirmed=True)
                other=b.dispatch(independent,independent.continue_game(approach),s,facing=(1,0),confirmed=True)
                require((result,reason,fee)==other,"dojo independent command drift")
                if reason!="REFERENCE_COMPLETE":
                    row["status"]=reason
                    break
                expected=decode_persistent_state(encode_persistent_state(got.player_state))
                fields=dict(expected.character.fields);fields["gold"]-=fee
                expected.character=PlayerState(MappingProxyType(fields))
                require(result.player_state==expected and result.world_flags==got.world_flags
                        and result.player_position==MapPosition(t,400,130),"dojo debit or target drift")
                require(facade.read_viewport(result,radius=1)==independent.read_viewport(other[0],radius=1),"dojo payload drift")
                slot=f"dojo-paid-{s}-{t}"
                facade.save_game(slot,result)
                require(independent.continue_game(slot)==result,"dojo save reopen drift")
                row.update(status="REACHED_REFERENCE",fee=fee,arrival=[t,400,130],arrival_save=slot,
                           independent_replay=True,independent_disk_reopen=True,payload_verified=True,
                           only_gold_changed=True)
                break
            if row["status"]!="NO_VERIFIED_SOURCE":break
        if row["status"]=="NO_VERIFIED_SOURCE" and row["attempts"]:row["status"]="APPROACH_NOT_REACHED"
    return dict(schema="stoneage.map-world.dojo-paid-reference.r1",rows=rows,
                new_reference_arrival_floor_ids=sorted(r["target"] for r in rows if r["status"]=="REACHED_REFERENCE"),
                native_execution=False,desktop_enabled=False,battle_executed=False)
