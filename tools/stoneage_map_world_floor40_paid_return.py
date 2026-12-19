"""Source-qualified solo paid floor40 return reference.

Use only actual normal ingress sessions. Confirmation, fixed debit and
position change form a modern local reference transaction, not native WarpMan
execution or a desktop dialogue implementation. No quest flags or free warp.
"""
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
from types import MappingProxyType
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_1067_warpman_census import verify_return_fee, RETURN_TARGETS
from tools.stoneage_map_world_chatroom_approach import source_binding
from tools.stoneage_map_world_regional_access import approach
from tools.stoneage_transport_usage_probe import iter_blocks
from tools.stoneage_singleplayer_domain import MapPosition, PlayerState
from tools.stoneage_singleplayer_persistence import encode_persistent_state, decode_persistent_state

ROOT=Path(__file__).resolve().parents[1]
RECEIPT="research/recovered/STONEAGE-MAP-WORLD-FLOOR40-INGRESS-WARPMAN-CI-20261220.json"
FEE=300
RETURN_SITES=((1,8),(13,1),(12,18))
DESTINATIONS=((31401,92,27),(31301,10,104),(31501,32,2))
KEYS=frozenset(("FREE","FreeMsg","MONEY","MoneyMsg","PartyMsg","PayMsg","WARP"))


@dataclass(frozen=True)
class PaidReturnReference:
    qualified: tuple

    @classmethod
    def from_original(cls,npc):
        q=json.loads((ROOT/RECEIPT).read_bytes())
        require(q["warpman"]["job_id"]==155860084321 and q["ingress"]["job_id"]==155858872300
                and q["ingress"]["result"]["actual_arrival_count"]==2,
                "return receipt identity")
        rows=[r for r in q["warpman"]["result"]["rows"] if r.get("fixed_fee_source")]
        require(len(rows)==3,"return source scope")
        p=npc/"genout/40npc.create"
        require(sha256(p.read_bytes()).hexdigest()=="a06d646ff271c3486f2846f0dfdec4c5e86efd797f28ab67d08a627c3938d190",
                "original floor40 CREATE identity")
        blocks=list(iter_blocks(p))
        for i,(xy,target) in enumerate(zip(RETURN_SITES,DESTINATIONS)):
            row,= (r for r in rows if r["create_ordinal"]==i)
            require(row["source_rect"]==[*xy,*xy] and tuple(row["target"])==target
                    and row["source_money"]==FEE and row["bounds_verified"]
                    and not row["ordinary_warp_overlaps"] and row["target_event_low"]==0,
                    "paid return evidence")
            script=row["script"]
            require(RETURN_TARGETS[script]==target,"original route target")
            source_binding(npc,blocks,i,40,xy,script,row["script_sha256"],"npcgen_warpman")
            checked=verify_return_fee((npc/script).read_bytes(),target)
            require(set(checked["source_keys"])==KEYS,"unsupported source actions")
        return cls(RETURN_SITES)

    def dispatch(self,facade,session,source,*,facing,confirmed):
        if source not in self.qualified or source not in RETURN_SITES or session.world_profile!="recovered25":
            return session,"UNQUALIFIED_SOURCE",0
        p=session.player_position
        dx,dy=source[0]-p.x,source[1]-p.y
        if p.floor_id!=40 or abs(dx)+abs(dy)!=1 or facing!=(dx,dy):
            return session,"POSITION_OR_FACING_REQUIRED",0
        facade.read_viewport(session,radius=1)
        if confirmed is not True:
            return session,"CONFIRMATION_REQUIRED",0
        character=session.player_state.character
        gold=character.fields.get("gold") if character is not None else None
        if type(gold) is not int or gold<0:
            return session,"UNKNOWN_STONE",0
        if gold<FEE:
            return session,"INSUFFICIENT_STONE",0
        target=MapPosition(*DESTINATIONS[RETURN_SITES.index(source)])
        # Qualify the real destination before returning any changed state.
        facade.read_viewport(replace(session,player_position=target),radius=1)
        state=decode_persistent_state(encode_persistent_state(session.player_state))
        fields=dict(state.character.fields);fields["gold"]=gold-FEE
        state.character=PlayerState(MappingProxyType(fields))
        candidate=replace(session,player_state=state,player_position=target)
        return candidate,"REFERENCE_COMPLETE",FEE


def verify_returns(facade,independent,npc,arrival_keys):
    ref=PaidReturnReference.from_original(npc)
    other=PaidReturnReference.from_original(npc)
    forbidden={MapPosition(40,*xy) for xy in (*RETURN_SITES,(10,9),(6,3))}
    rows=[]
    for i,(xy,target) in enumerate(zip(RETURN_SITES,DESTINATIONS)):
        row=dict(source=[40,*xy],target=list(target),status="NO_VERIFIED_APPROACH",attempts=[])
        rows.append(row)
        # Each test forks from a genuine ingress save, not a prior paid result.
        for key in sorted(arrival_keys,key=lambda k:(max(abs(facade.continue_game(k).player_position.x-xy[0]),
                                                            abs(facade.continue_game(k).player_position.y-xy[1])),k)):
            start=facade.continue_game(key)
            require(start.player_position.floor_id==40 and independent.continue_game(key)==start,
                    "actual ingress seed identity")
            report=approach(facade,independent,{key:start.player_position},start,MapPosition(40,*xy),
                            forbidden,f"floor40-paid-approach-{i}-{key}",search_limit=4096)
            row["attempts"].append(report)
            if report["status"] not in ("ADJACENT_REACHED","ALREADY_ADJACENT"):
                continue
            slot=report.get("approach_save",key)
            got=facade.continue_game(slot)
            p=got.player_position;facing=(xy[0]-p.x,xy[1]-p.y)
            require(ref.dispatch(facade,got,xy,facing=facing,confirmed=False)==(got,"CONFIRMATION_REQUIRED",0),
                    "unconfirmed return changed state")
            require(ref.dispatch(facade,got,xy,facing=(-facing[0],-facing[1]),confirmed=True)==
                    (got,"POSITION_OR_FACING_REQUIRED",0),"wrong-facing return changed state")
            original=encode_persistent_state(got.player_state)
            landed,status,fee=ref.dispatch(facade,got,xy,facing=facing,confirmed=True)
            replay=other.dispatch(independent,independent.continue_game(slot),xy,facing=facing,confirmed=True)
            require(replay==(landed,status,fee) and encode_persistent_state(got.player_state)==original,
                    "independent return or immutable input drift")
            row.update(status=status,confirmation_rejection_verified=True,wrong_facing_rejection_verified=True)
            if status!="REFERENCE_COMPLETE":
                require(landed==got and fee==0,"failed return mutated state")
                continue
            expected=decode_persistent_state(original)
            fields=dict(expected.character.fields);fields["gold"]-=FEE
            expected.character=PlayerState(MappingProxyType(fields))
            require(landed.player_state==expected and landed.player_position==MapPosition(*target)
                    and landed.world_flags==got.world_flags and landed.contract_id==got.contract_id
                    and fee==FEE,"paid return changes unrelated state")
            require(facade.read_viewport(landed,radius=8)==independent.read_viewport(replay[0],radius=8),
                    "return destination payload mismatch")
            save=f"floor40-paid-return-{i}"
            facade.save_game(save,landed)
            require(independent.continue_game(save)==landed,"paid return disk reopen")
            row.update(fee=fee,only_gold_and_position_changed=True,independent_replay_verified=True,
                       independent_disk_reopen_verified=True,original_destination_region_verified=True,
                       source_actual_arrival_save=key)
            break
    completed=[r for r in rows if r["status"]=="REFERENCE_COMPLETE"]
    return dict(schema="stoneage.map-world.floor40-paid-return-reference.r1",rows=rows,
        source_qualified_returns=3,reference_roundtrips=len(completed),
        completed_target_floors=sorted(r["target"][0] for r in completed),
        native_dialogue_verified=False,desktop_dialogue_implemented=False,
        new_free_warps=0,production_topology_changed=False,synthetic_ingress=False)
