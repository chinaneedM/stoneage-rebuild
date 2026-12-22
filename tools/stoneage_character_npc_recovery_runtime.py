"""First bounded actual NPC service: standalone player MP restoration.

Use the existing convergent healer model and original verified inline
WindowHealer parameters. No invented HP, pet recovery, quest or battle.
"""
from dataclasses import replace
from types import MappingProxyType
import re
from tools.stoneage_healer_recovery_model import (
    window_healer_level_is_free,mp_cost,window_healer_apply,WINDOW_MODE_MP,
)

def parse_window_config(payload):
    # Original source has four complete decimal tokens separated by pipes.
    if not isinstance(payload,bytes) or not re.fullmatch(rb"[0-9]{1,3}\|[0-9]{1,3}(?:\.[0-9]{1,3})?\|[0-9]{1,3}(?:\.[0-9]{1,3})?\|[0-9]{1,2}",payload):
        return None
    level,hp,mp,distance=payload.decode("ascii").split("|")
    # Same ordinary C atof -> * RATE -> int conversion used by descendants.
    result=(int(level),int(float(hp)*1000),int(float(mp)*1000),int(distance))
    if not (1<=result[0]<=255 and 1<=result[1]<=100000 and 1<=result[2]<=100000 and result[3] in (1,2)):
        return None
    return result

def quote_mp(session,row):
    """Return a reason and quote, without modifying any state."""
    cfg=row.get("mp_recovery_config")
    if row.get("role")!="WindowHealer" or cfg is None or session.world_profile!="recovered25":
        return "unqualified",None
    state=session.player_state
    # Original paid MP service also heals carried pets; do not silently
    # omit that side effect if pets are present.
    if state.character is None or state.pets or state.dead_pet_count or state.default_pet_slot is not None:
        return "unsupported_roster",None
    f=state.character.fields
    level,mp,maximum,gold=(f.get(k) for k in ("level","mp","max_mp","gold"))
    if any(type(v) is not int for v in (level,mp,maximum,gold)) or not (1<=level<=255 and 0<=mp<=maximum and maximum>0 and gold>=0):
        return "unknown_state",None
    if f.get("dead",False) or f.get("party_mode",0)!=0:
        return "unsupported_state",None
    if mp==maximum:return "already_full",0
    charge=0 if window_healer_level_is_free(level,cfg[0]) else mp_cost(level,cfg[2])
    if gold<charge:return "not_enough_gold",charge
    return "available",charge

def recover_mp(session,row,*,confirmed,expected_charge):
    reason,charge=quote_mp(session,row)
    if reason!="available":return session,reason
    if not confirmed:return session,"cancelled"
    if type(expected_charge) is not int or expected_charge!=charge:return session,"quote_changed"
    state=session.player_state;f=dict(state.character.fields)
    healed=window_healer_apply(f,(),WINDOW_MODE_MP)
    updated=dict(healed["player"]);updated["gold"]=f["gold"]-charge
    if any(updated[k]!=v for k,v in f.items() if k not in ("mp","gold")) or set(updated)!=set(f):
        raise ValueError("unexpected player field change")
    character=replace(state.character,fields=MappingProxyType(updated))
    return replace(session,player_state=replace(state,character=character)),"healed"
