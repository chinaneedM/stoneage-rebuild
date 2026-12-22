"""Version-explicit local pet boarding transaction model (not a live NPC).

Keep the original configuration literal and the descendant fee formula
distinct. A caller must explicitly select a policy and capacity; the model
has no default and no claim of a native mixed25 deployment. Persist complete
canonical pet snapshots through the existing local save codec. A later
source-bound controller may use this model only after its own acceptance.
"""
from dataclasses import dataclass,replace
from tools.stoneage_singleplayer_domain import PetActor,PetSlot,PlayerState,PersistentPlayerState
from tools.stoneage_singleplayer_persistence import encode_persistent_state,decode_persistent_state

FIELD="npc_pet_boarding_r1"
CONFIG_LITERAL="original_config_literal_reference"
DESCENDANT="descendant_level_fee_reference"

@dataclass(frozen=True)
class BoardingPolicy:
    fee_source:str
    capacity:int
    def __post_init__(self):
        if self.fee_source not in (CONFIG_LITERAL,DESCENDANT):
            raise ValueError("explicit boarding fee source required")
        if type(self.capacity) is not int or self.capacity not in (10,15):
            raise ValueError("explicit descendant capacity alternative required")

def fee(config,level,policy):
    if not isinstance(policy,BoardingPolicy) or config.get("pool_flag") is not True:
        return None
    if policy.fee_source==CONFIG_LITERAL:
        amount=config.get("pool_cost_literal")
        return amount if type(amount) is int and amount in (200,2000) else None
    if type(level) is int and 1<=level<=255:return 50+4*level
    return None

def _pack(pet):
    if not isinstance(pet,PetActor) or pet.runtime_object_id is not None:
        raise ValueError("only detached owned pets may be boarded")
    p=replace(pet,slot=PetSlot(0))
    return encode_persistent_state(PersistentPlayerState(pets={p.slot:p}))

def _unpack(raw):
    if not isinstance(raw,str):raise ValueError("boarding snapshot must be text")
    state=decode_persistent_state(raw)
    if (state.character is not None or state.inventory or state.equipment or state.dead_pet_count
        or state.default_pet_slot is not None or set(state.pets)!={PetSlot(0)}):
        raise ValueError("boarding snapshot must contain exactly one detached pet")
    pet=state.pets[PetSlot(0)]
    if _pack(pet)!=raw:raise ValueError("noncanonical boarding snapshot")
    return pet

def _source_ok(pet,row):
    # The future controller must populate this from checked original tables.
    src=row.get("pet_boarding_sources",{}).get(pet.variant_id.value)
    return src is not None and tuple(src)==(pet.template_id.value,
                  pet.state.get("graphic_id"),pet.state.get("max_skill_slots"))

def _vault(session,policy):
    if not isinstance(policy,BoardingPolicy) or session.world_profile!="recovered25":
        raise ValueError("unsupported boarding policy/profile")
    state=session.player_state
    if state.character is None:raise ValueError("no character")
    f=state.character.fields
    if type(f.get("battle_mode")) is not int or f["battle_mode"]!=0 or f.get("dead",False):
        raise ValueError("unsupported battle/death state")
    ride=f.get("ride_pet_slot")
    if type(ride) is not int or not -1<=ride<5:
        raise ValueError("unknown ride state")
    if any(not isinstance(k,PetSlot) or not isinstance(p,PetActor) or k!=p.slot
           for k,p in state.pets.items()):
        raise ValueError("malformed carried roster")
    if state.default_pet_slot is not None and state.default_pet_slot not in state.pets:
        raise ValueError("invalid default pet")
    if FIELD not in f:return []
    v=f[FIELD]
    if not isinstance(v,dict) or set(v)!={"fee_source","capacity","pets"}:
        raise ValueError("invalid boarding vault")
    if v["fee_source"]!=policy.fee_source or type(v["capacity"]) is not int or v["capacity"]!=policy.capacity:
        raise ValueError("boarding policy mismatch")
    if not isinstance(v["pets"],list) or len(v["pets"])>policy.capacity:
        raise ValueError("boarding capacity exceeded")
    for raw in v["pets"]:_unpack(raw)
    return list(v["pets"])

def _copy(session,policy,rows,gold):
    state=decode_persistent_state(encode_persistent_state(session.player_state))
    fields=dict(state.character.fields)
    fields["gold"]=gold
    # Empty vault leaves the ordinary pre-boarding save shape unchanged.
    if rows:fields[FIELD]=dict(fee_source=policy.fee_source,capacity=policy.capacity,pets=rows)
    else:fields.pop(FIELD,None)
    state.character=PlayerState(fields)
    return state

def deposit_quote(session,row,slot,*,policy):
    config=row.get("petshop_config") or {}
    if row.get("role")!="PetShop" or config.get("pool_flag") is not True:
        return "unqualified",None
    try:rows=_vault(session,policy)
    except (TypeError,ValueError):return "unknown_state",None
    if type(slot) is not int or not 0<=slot<5:return "unqualified",None
    state=session.player_state;f=state.character.fields
    p=state.pets.get(PetSlot(slot))
    if p is None:return "no_pet",None
    if (p.runtime_object_id is not None or f["ride_pet_slot"]==slot or
        p.state.get("family_guardian") is not False or p.state.get("dead",False)):
        return "protected_pet",None
    if type(p.state.get("hp")) is not int or p.state["hp"]<=0 or not _source_ok(p,row):
        return "unknown_pet",None
    if len(rows)>=policy.capacity:return "pool_full",None
    charge=fee(config,f.get("level"),policy)
    gold=f.get("gold")
    if charge is None or type(gold) is not int or gold<0:return "unknown_fee_or_wallet",None
    if gold<charge:return "not_enough_gold",charge
    return "available",charge

def deposit(session,row,slot,*,policy,confirmed,expected_fee):
    reason,charge=deposit_quote(session,row,slot,policy=policy)
    if reason!="available":return session,reason
    if confirmed is not True:return session,"cancelled"
    if type(expected_fee) is not int or expected_fee!=charge:return session,"quote_changed"
    rows=_vault(session,policy);key=PetSlot(slot)
    rows.append(_pack(session.player_state.pets[key]))
    state=_copy(session,policy,rows,session.player_state.character.fields["gold"]-charge)
    del state.pets[key]
    if state.default_pet_slot==key:state.default_pet_slot=None
    return replace(session,player_state=state),"boarded"

def retrieval_quote(session,row,index,*,policy):
    if row.get("role")!="PetShop" or (row.get("petshop_config") or {}).get("pool_flag") is not True:
        return "unqualified",None
    try:rows=_vault(session,policy)
    except (TypeError,ValueError):return "unknown_state",None
    if type(index) is not int or not 0<=index<len(rows):return "no_boarded_pet",None
    pet=_unpack(rows[index])
    if pet.state.get("family_guardian") is not False or not _source_ok(pet,row):
        return "unknown_pet",None
    target=next((i for i in range(5) if PetSlot(i) not in session.player_state.pets),None)
    if target is None:return "carried_full",None
    gold=session.player_state.character.fields.get("gold")
    if type(gold) is not int or gold<0:return "unknown_wallet",None
    return "available",target

def retrieve(session,row,index,*,policy,confirmed,expected_slot):
    reason,target=retrieval_quote(session,row,index,policy=policy)
    if reason!="available":return session,reason
    if confirmed is not True:return session,"cancelled"
    if type(expected_slot) is not int or expected_slot!=target:return session,"quote_changed"
    rows=_vault(session,policy);pet=_unpack(rows.pop(index))
    state=_copy(session,policy,rows,session.player_state.character.fields["gold"])
    slot=PetSlot(target)
    state.pets[slot]=replace(pet,slot=slot)
    return replace(session,player_state=state),"retrieved"


def policy_options(session,row):
    """Explicit alternatives, or the already persisted nonempty vault policy."""
    if not row.get("pet_boarding_sources") or not (row.get("petshop_config") or {}).get("pool_flag"):
        return ()
    state=session.player_state
    if state.character is None:return ()
    f=state.character.fields
    if FIELD in f:
        try:
            raw=f[FIELD];p=BoardingPolicy(raw["fee_source"],raw["capacity"])
            if not _vault(session,p):return ()
            return (p,)
        except (TypeError,ValueError,KeyError):return ()
    return tuple(BoardingPolicy(source,capacity) for source in (CONFIG_LITERAL,DESCENDANT) for capacity in (10,15)
                 if fee(row["petshop_config"],f.get("level"),BoardingPolicy(source,capacity)) is not None)

def boarding_choices(session,row,policy):
    """Return operation, slot/index, amount/target, label; no mutation."""
    try:rows=_vault(session,policy)
    except (TypeError,ValueError):return ()
    out=[]
    for i in range(5):
        reason,amount=deposit_quote(session,row,i,policy=policy)
        if reason=="available":
            out.append(("deposit",i,amount,f"寄存随身宠物第 {i+1} 格，{amount} 石币"))
    for i,raw in enumerate(rows):
        reason,target=retrieval_quote(session,row,i,policy=policy)
        if reason=="available":
            pet=_unpack(raw)
            out.append(("retrieve",i,target,f"领回寄存第 {i+1} 只（模板 #{pet.template_id.value}）至随身第 {target+1} 格，免费"))
    return tuple(out)
