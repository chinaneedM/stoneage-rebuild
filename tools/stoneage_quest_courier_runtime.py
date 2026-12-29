"""Opt-in modern atomic courier reference, using source-bound conditions.

Never execute the original callback. Modern accept/completed flags, one
settlement per script/stage, explicit confirmation and gold-cap refusal are
protective local policies, not assertions about historical behavior.
AddExps stays a visible source literal; the measured original dispatcher did
not query it. No new inventory or pet acquisition, combat, or teleport.
"""
from collections.abc import Mapping
from dataclasses import dataclass,replace
from functools import cache
from hashlib import sha256
from types import MappingProxyType
from tools.stoneage_quest_courier_reference import eligible,contract
from tools.stoneage_local_runtime_core import encode_local_runtime_session
from tools.stoneage_singleplayer_domain import InventorySlot,InventoryItem,ItemTemplateId,PetSlot,PetActor,PlayerState
from tools.stoneage_singleplayer_persistence import encode_persistent_state,decode_persistent_state

# Source A row digests and image numbers from ITEM01 index 02. The private
# grant binder supplies the actual names and views. Stage 5 only has the
# unit row references from COURIER-LATER-ACQUISITION-CI-20261225, no issuer.
PARCEL_ROWS=MappingProxyType({
    2622: ("50d70cb29365a12b748ea0857132d21d934877d7e380ee6ac8293d3db2055b2c",22322),
    2623: ("621f942d165625ad37825a7147acd6a74e4a3ba062c0ebf0a16fa3671ee8967e",24131),
    2624: ("d1e19b129db07deeff192600d5d9a6a187823fda3d70546bef1f9d43b423aaa8",24182),
    2625: ("df067ce2e0905b4a4c5cad2db00ea444a4424f7ee21ba22b825575ebca98a87c",24123),
})
LATER_ITEM_ROWS=MappingProxyType({
    4212: "8716efcd363c0e690a2cb52dbea51dd4a60528d2dc87ba8a83224ebdba769e94",
    4224: "5fcb927b35767ba944adf4134130ce047358c58cfea874b02cfef3b8e6d47775",
    12874: "cf20293661d54f02240d8695211bfef32b4ca6cfeeb104894ca5d97475f121d3",
    12879: "458ee6eae7b3d813659d206203e86aaeacd61683a0f0df864e9995621587786f",
})

@cache
def _issuers():
    # Independently retain the four source placements. The mutable live pack
    # must not be able to authorize a different issuer by changing both keys.
    from tools.stoneage_quest_courier_grant import source_contract
    return source_contract()[0]

def _unit_item(pack,stage,item,held):
    """Only a complete single-unit reference can authorize deleting a slot."""
    if (not isinstance(held.template_id,ItemTemplateId) or type(held.template_id.value) is not int
            or held.template_id.value!=item or not isinstance(held.view,Mapping)):
        return False
    view=held.view
    if stage==5:
        return item in LATER_ITEM_ROWS and view=={"source_row_sha256":LATER_ITEM_ROWS[item]}
    return stage==4 and parcel_view_matches(pack,item,view)


def parcel_view_matches(pack,item,view):
    """Check source descriptors without constructing an inventory item."""
    grants=getattr(pack,"quest_grants",None)
    if item not in PARCEL_ROWS or not isinstance(grants,Mapping) or not isinstance(view,Mapping):
        return False
    matches=[(key,row) for key,row in grants.items() if isinstance(row,Mapping) and row.get("item")==item]
    if len(matches)!=1:
        return False
    key,issuer=matches[0]
    source=_issuers().get(key)
    if source is None or any(type(issuer.get(k)) is not type(v) or issuer[k]!=v for k,v in source.items()):
        return False
    expected=issuer.get("item_view")
    digest,image=PARCEL_ROWS[item]
    name=view.get("name")
    if not isinstance(expected,Mapping) or type(name) is not str or not name.strip():
        return False
    # Equality alone would also accept True for 1 or 0.0 for 0.
    unit=dict(name=name,image_alias=image,raw_type=16,raw_level=0,
              source_row_sha256=digest,courier_reference_only=True)
    return all(v==unit and all(type(v[k]) is type(x) for k,x in unit.items()) for v in (view,expected))

@dataclass(frozen=True)
class CourierQuote:
    key:tuple
    stage:int
    flag:str
    revision:str
    status:str
    required_item:int|None
    required_pet:int|None
    carried_slot:int|None
    pet_slot:int|None
    gold:int
    source_exp:int

def bind_runtime(pack,index_path):
    ready,held=contract(index_path)
    if getattr(pack,"live_gate",None) is None or getattr(pack,"quest_references",None)!=ready:
        raise ValueError("quest runtime requires exact live-bound courier reference")
    # Retain a separate verified copy for read-only views. A live pack and its
    # mutable references never become their own source of truth.
    pack._courier_binding=(id(pack),pack.live_gate,ready)
    pack.quest_runtime_enabled=True
    return len(ready)

def revision(session):
    # Runtime bindings participate in live confirmations only. The canonical
    # save codec deliberately omits them and must keep doing so on disk.
    digest=sha256(encode_local_runtime_session(session).encode("utf-8"))
    for slot,pet in sorted(session.player_state.pets.items()):
        if pet.runtime_object_id is not None:
            digest.update(f"\0{slot.value}:{pet.runtime_object_id.value}".encode("ascii"))
    return digest.hexdigest()

def clone_transaction_state(player):
    """Isolate nested save data while retaining each live pet binding."""
    state=decode_persistent_state(encode_persistent_state(player))
    for slot,pet in player.pets.items():
        if pet.runtime_object_id is not None:
            state.pets[slot]=replace(state.pets[slot],runtime_object_id=pet.runtime_object_id)
    return state

def _flag(row,stage):
    # Unique per source script/stage, not per overlapping NPC appearance.
    return "quest:courier:r1:"+row["script_sha256"]+":"+str(stage)

def delivery_progress(row,stage,world_flags):
    """Read one existing recipient flag pair for both sides of a delivery."""
    flag=_flag(row,stage)
    accepted=flag+":accepted" in world_flags
    if flag+":completed" in world_flags:
        return flag,"completed" if accepted else "invalid_flags"
    return flag,"accepted" if accepted else "available"

COURIER_WALLET_CAP = 1_000_000


def actor_issue(session):
    """Short label and explanation for a withheld recipient interaction."""
    from tools.stoneage_quest_in_progress import restriction
    conflict=restriction(session)
    if conflict:
        return "先交信物",conflict
    character=session.player_state.character
    if character is None:
        return "角色异常","角色资料不完整，暂时无法办理委托。"
    fields=character.fields
    level,trans=fields.get("level"),fields.get("transmigrations")
    wallet=fields.get("gold")
    if type(level) is not int or type(trans) is not int:
        return "角色异常","无法核实等级或转生记录，暂时无法办理委托。"
    if not 1<=level<=29 or trans!=0:
        return ("已转生" if trans>0 else "等级不符"),"新人委托仅向 1–29 级且未转生的角色开放。"
    if fields.get("dead",False) or fields.get("battle_mode",0)!=0:
        return "暂时无法办理","请在角色存活且已脱离战斗后再办理委托。"
    if type(wallet) is not int or wallet<0:
        return "石币异常","无法核实石币余额，暂时无法办理委托。"
    if wallet>COURIER_WALLET_CAP:
        return "石币超限","石币余额已超过当前委托上限，暂时无法接取或交付。物品和石币均已保留。"
    return None


def actor_refusal(session):
    """Explain a withheld recipient quote without exposing the account balance."""
    issue=actor_issue(session)
    return issue[1] if issue else None


def valid_slots(p):
    if any(not isinstance(k,InventorySlot) or not isinstance(v,InventoryItem) or v.slot!=k
           or not 0<=k.value<15 or not isinstance(v.template_id,ItemTemplateId)
           or type(v.template_id.value) is not int for k,v in p.inventory.items()):return False
    if any(not isinstance(k,PetSlot) or not isinstance(v,PetActor) or v.slot!=k or not 0<=k.value<5 for k,v in p.pets.items()):return False
    return p.default_pet_slot is None or p.default_pet_slot in p.pets


@dataclass(frozen=True)
class DeliveryRequirement:
    item:int|None
    pet:int|None
    carried_slot:int|None
    pet_slot:int|None
    invalid_item:bool

    def condition(self,wallet,reward):
        if self.invalid_item:return "invalid_item"
        if self.carried_slot is None and self.pet_slot is None:return "missing_requirement"
        if wallet+reward>COURIER_WALLET_CAP:return "wallet_cap"
        return "ready"


def inspect_requirement(pack,p,stage):
    """Read inventory and pets only. No visibility, position or authority."""
    n=stage["talkevent"];item=stage.get("source_required_ITEM")
    pet=None if item is not None else int(stage["source_required_PET_literal"].split("-")[1])
    carried=None
    invalid_item=False
    if item is not None:
        for slot,held in sorted(p.inventory.items()):
            if held.template_id.value!=item:continue
            if _unit_item(pack,n,item,held):carried=slot.value
            else:invalid_item=True
            break  # Never skip a suspect first match to debit another slot.
    # Explicit modern mapping to original enemybase.TEMPNO. Native field53
    # comparison is proved, but complete original factory mapping remains open.
    # The original condition stops at the first matching number, then
    # checks its level. A later level-one match cannot rescue an earlier one.
    pet_slot=None
    if pet is not None:
        for slot,actor in sorted(p.pets.items()):
            if actor.template_id.value!=pet:continue
            if type(actor.state.get("level")) is int and actor.state["level"]==1 and actor.runtime_object_id is None:
                pet_slot=slot.value
            break
    return DeliveryRequirement(item,pet,carried,pet_slot,invalid_item)


def quote(pack,key,session,visible):
    if not getattr(pack,"quest_runtime_enabled",False) or session.world_profile!="recovered25":return None
    row=eligible(pack,key,session.player_position,visible)
    if row is None:return None
    p=session.player_state
    if actor_refusal(session) is not None or not valid_slots(p):return None
    level=p.character.fields["level"]
    wallet=p.character.fields["gold"]
    stage=next((v for v in row["stages"] if v["source_level_literal_range"][0]<=level<=v["source_level_literal_range"][1]),None)
    if stage is None:return None
    n=stage["talkevent"]
    need=inspect_requirement(pack,p,stage)
    gold=stage["AddGold_literal"];exp=stage["AddExps_literal"]
    flag,status=delivery_progress(row,n,session.world_flags)
    if status=="accepted":
        status=need.condition(wallet,gold)
    return CourierQuote(tuple(key),n,flag,revision(session),status,need.item,need.pet,need.carried_slot,need.pet_slot,gold,exp)

def accept(pack,key,session,visible,*,confirmed,expected):
    current=quote(pack,key,session,visible)
    if not confirmed:return session,"cancelled"
    if current is None or current!=expected:return session,"stale_or_unavailable"
    if current.status!="available":return session,current.status
    return replace(session,world_flags=session.world_flags|{current.flag+":accepted"}),"accepted"

def submit(pack,key,session,visible,*,confirmed,expected):
    current=quote(pack,key,session,visible)
    if not confirmed:return session,"cancelled"
    if current is None or current!=expected:return session,"stale_or_unavailable"
    if current.status!="ready":return session,current.status
    # Clone, validate and stage every mutation before publishing a new session.
    state=clone_transaction_state(session.player_state)
    if current.required_item is not None:
        k=InventorySlot(current.carried_slot)
        if not _unit_item(pack,current.stage,current.required_item,state.inventory[k]):return session,"stale_item"
        del state.inventory[k]
    # Source has no DelPet instruction: do not consume the matching pet.
    old=state.character.fields
    state.character=PlayerState({**old,"gold":old["gold"]+current.gold})
    encode_persistent_state(state)
    updated=replace(session,player_state=state,world_flags=session.world_flags|{current.flag+":completed"})
    encode_local_runtime_session(updated)
    return updated,"completed"

def describe(q):
    need=("物品 ID "+str(q.required_item) if q.required_item is not None else "按栏位找到的第一只 ID "+str(q.required_pet)+" 宠物须为1级且未绑定（不消耗）")
    state={"available":"可接取","missing_requirement":"缺少所需物品或宠物","ready":"可交付",
           "invalid_item":"首个同编号物品无法核对为单件，已保留原物品，暂停交付",
           "completed":"已完成","wallet_cap":"石币将超过上限","invalid_flags":"任务标记异常"}[q.status]
    return f"任务阶段 {q.stage} · {state}\n条件：{need}\n结算：{q.gold} 石币\n原脚本经验 {q.source_exp}（本载体分派器未查询该指令，暂不发放）\n单机适配：每脚本阶段一次，接取及完成状态写入本地存档。"
