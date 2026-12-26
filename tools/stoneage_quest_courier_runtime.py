"""Opt-in modern atomic courier reference, using source-bound conditions.

Never execute the original callback. Modern accept/completed flags, one
settlement per script/stage, explicit confirmation and gold-cap refusal are
protective local policies, not assertions about historical behavior.
AddExps stays a visible source literal; the measured original dispatcher did
not query it. No new inventory or pet acquisition, combat, or teleport.
"""
from dataclasses import dataclass,replace
from hashlib import sha256
from tools.stoneage_quest_courier_reference import eligible,contract
from tools.stoneage_local_runtime_core import encode_local_runtime_session
from tools.stoneage_singleplayer_domain import InventorySlot,InventoryItem,PetSlot,PetActor,PlayerState
from tools.stoneage_singleplayer_persistence import encode_persistent_state,decode_persistent_state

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

def quote(pack,key,session,visible):
    if not getattr(pack,"quest_runtime_enabled",False) or session.world_profile!="recovered25":return None
    row=eligible(pack,key,session.player_position,visible)
    if row is None:return None
    p=session.player_state
    if p.character is None:return None
    f=p.character.fields
    level=f.get("level");trans=f.get("transmigrations");wallet=f.get("gold")
    if type(level) is not int or not 1<=level<=29 or type(trans) is not int or trans!=0:return None
    if f.get("dead",False) or f.get("battle_mode",0)!=0:return None
    if type(wallet) is not int or not 0<=wallet<=1000000:return None
    if any(not isinstance(k,InventorySlot) or not isinstance(v,InventoryItem) or v.slot!=k or not 0<=k.value<15 for k,v in p.inventory.items()):return None
    if any(not isinstance(k,PetSlot) or not isinstance(v,PetActor) or v.slot!=k or not 0<=k.value<5 for k,v in p.pets.items()):return None
    if p.default_pet_slot is not None and p.default_pet_slot not in p.pets:return None
    stage=next((v for v in row["stages"] if v["source_level_literal_range"][0]<=level<=v["source_level_literal_range"][1]),None)
    if stage is None:return None
    n=stage["talkevent"];item=stage.get("source_required_ITEM")
    pet=None if item is not None else int(stage["source_required_PET_literal"].split("-")[1])
    carried=next((k.value for k,v in sorted(p.inventory.items()) if v.template_id.value==item),None) if item is not None else None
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
    gold=stage["AddGold_literal"];exp=stage["AddExps_literal"]
    flag,status=delivery_progress(row,n,session.world_flags)
    if status=="accepted":
        if (item is not None and carried is None) or (pet is not None and pet_slot is None):status="missing_requirement"
        elif wallet+gold>1000000:status="wallet_cap"
        else:status="ready"
    return CourierQuote(tuple(key),n,flag,revision(session),status,item,pet,carried,pet_slot,gold,exp)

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
        if state.inventory[k].template_id.value!=current.required_item:return session,"stale_item"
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
           "completed":"已完成","wallet_cap":"石币将超过上限","invalid_flags":"任务标记异常"}[q.status]
    return f"任务阶段 {q.stage} · {state}\n条件：{need}\n结算：{q.gold} 石币\n原脚本经验 {q.source_exp}（本载体分派器未查询该指令，暂不发放）\n单机适配：每脚本阶段一次，接取及完成状态写入本地存档。"
