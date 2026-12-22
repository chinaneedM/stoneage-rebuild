"""Bounded local SavePoint registration; no native bitmask or teleport."""
from collections import Counter
from dataclasses import replace
import re
from hashlib import sha256
from pathlib import Path
from tools.stoneage_savepoint_elder_model import signed_shift_is_portable
from tools.stoneage_singleplayer_domain import MapPosition,InventorySlot,InventoryItem,PlayerState
from tools.stoneage_singleplayer_persistence import encode_persistent_state,decode_persistent_state
from tools.stoneage_preserved_item_shop_r44 import EXPECTED,parse_items
from tools.stoneage_item05_shop_stock import parse_table
from tools.stoneage_character_npc_purchase_runtime import item_view

IDS="record_point_ids"
LAST="last_record_point"

def parse_config(raw):
    if b"NOITEM" in raw:return None,"noitem_held"
    found={}
    for line in raw.splitlines():
        if line.lstrip().startswith(b"#"):continue
        key,sep,value=line.partition(b":")
        if sep and key.strip() in (b"ID",b"Born",b"GetItem"):
            key=key.strip()
            if key in found:return None,"duplicate_field"
            found[key]=value.strip()
    if not re.fullmatch(rb"[0-9]{1,3}",found.get(b"ID",b"")):return None,"id_held"
    elder=int(found[b"ID"])
    if not 4<=elder<=30 or not signed_shift_is_portable(elder):return None,"signed_bit_boundary_held"
    born=found.get(b"Born",b"")
    if not re.fullmatch(rb"[0-9]+,[0-9]+,[0-9]+",born):return None,"coordinate_held"
    target=tuple(map(int,born.split(b",")))
    expr=found.get(b"GetItem")
    if expr is None:return None,"missing_getitem_held"
    if len(expr)>127:return None,"truncated_getitem_held"
    if not re.fullmatch(rb"[0-9]+\*[1-9][0-9]*(?:&[0-9]+\*[1-9][0-9]*)*(?:,[0-9]+\*[1-9][0-9]*(?:&[0-9]+\*[1-9][0-9]*)*)*",expr):
        return None,"noncanonical_getitem_held"
    options=[]
    for alternative in expr.split(b","):
        terms=tuple(tuple(map(int,x.split(b"*"))) for x in alternative.split(b"&"))
        if len({i for i,n in terms})!=len(terms) or sum(n for i,n in terms)>15 or any(i<=0 for i,n in terms):
            return None,"ambiguous_getitem_held"
        options.append(terms)
    return dict(elder=elder,target=target,options=tuple(options)),"source_config"

def bind_recordpoints(services,topology,itemset,shops):
    raw=Path(itemset).read_bytes()
    if (len(raw),sha256(raw).hexdigest())!=EXPECTED["data/itemset.txt"]:raise ValueError("record point item table identity")
    table=parse_table(raw);full,_=parse_items(raw)
    ids=Counter(r["record_config"]["elder"] for r in services.values() if r.get("record_config") is not None)
    obtainable={i for s in shops.values() for i in s["ordinary_offers"]}
    result=Counter();qualified=0;shop_obtainable=0
    for row in services.values():
        if row["role"]!="SavePoint":continue
        cfg=row.get("record_config");reason=row["record_disposition"];views={};options=[]
        if cfg is not None:
            target=MapPosition(*cfg["target"])
            if ids[cfg["elder"]]!=1:reason="duplicate_elder_held"
            elif target.floor_id!=row["floor"] or not topology.is_valid_position(target):reason="coordinate_held"
            else:
                for option in cfg["options"]:
                    local={}
                    for i,n in option:
                        if i not in table or i not in full or table[i]["marked"]:break
                        v=item_view(table[i],full[i])
                        if v is None:break
                        local[i]=v
                    else:options.append(option);views.update(local)
                if not options:reason="no_qualified_item_identity"
                else:
                    reason="qualified";qualified+=1
                    shop_obtainable+=any(all(i in obtainable for i,n in opt) for opt in options)
        row.update(record_disposition=reason,record_items=views,record_options=tuple(options))
        result[reason]+=1
    if sum(result.values())!=21:raise ValueError("record point live scope")
    return dict(dispositions=dict(result),qualified=qualified,shop_obtainable=shop_obtainable)

def _state(session):
    state=session.player_state
    if state.character is None:return None
    f=state.character.fields
    if f.get("dead",False):return None
    if IDS not in f and LAST not in f:return [],None
    ids=f.get(IDS);last=f.get(LAST)
    if not isinstance(ids,list) or any(type(x) is not int or not 4<=x<=30 for x in ids) or ids!=sorted(set(ids)):return None
    if not isinstance(last,list) or len(last)!=4 or any(type(x) is not int for x in last) or last[0] not in ids or min(last[1:])<0:return None
    return ids,last

def record_quote(session,row):
    cfg=row.get("record_config")
    if session.world_profile!="recovered25" or row.get("record_disposition")!="qualified" or cfg is None:return "unqualified",()
    saved=_state(session)
    if saved is None:return "unknown_state",()
    ids,_=saved;state=session.player_state
    if any(not isinstance(s,InventorySlot) or not isinstance(item,InventoryItem) or s!=item.slot or not 0<=s.value<15
           for s,item in state.inventory.items()):return "unknown_inventory",()
    if cfg["elder"] in ids:return "revisit",()
    for option in row["record_options"]:
        selected=[]
        for i,n in option:
            eligible=sorted(slot.value for slot,item in state.inventory.items()
                            if item.template_id.value==i and dict(item.view)==row["record_items"][i])
            if len(eligible)<n:break
            selected.extend(eligible[:n])
        else:return "available",tuple(selected)
    return "requirements_missing",()

def register(session,row,*,confirmed,expected_slots):
    reason,slots=record_quote(session,row)
    if reason not in ("available","revisit"):return session,reason
    if not confirmed:return session,"cancelled"
    if expected_slots!=slots:return session,"quote_changed"
    cfg=row["record_config"];ids,last=_state(session)
    updated_ids=sorted(set(ids)|{cfg["elder"]});updated_last=[cfg["elder"],*cfg["target"]]
    if reason=="revisit" and last==updated_last:return session,"already_registered"
    copy=decode_persistent_state(encode_persistent_state(session.player_state))
    for slot in slots:del copy.inventory[InventorySlot(slot)]
    copy.character=PlayerState({**copy.character.fields,IDS:updated_ids,LAST:updated_last})
    return replace(session,player_state=copy),"registered" if reason=="available" else "revisited"
