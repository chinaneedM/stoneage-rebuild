"""Ordinary single item resale of exact locally acquired template references.

Use the same original table for the item and the receiving shop's independent
whitelist and sell rate. No special-price, unknown original item instance,
stack, equipment, bank, or native callback execution.
"""
from dataclasses import replace
import re
from tools.stoneage_character_npc_purchase_runtime import ALLOWED
from tools.stoneage_preserved_item_shop_r44 import arg_fields,inventory_tokens
from tools.stoneage_item_shop_model import ShopItem,sell_whitelisted,sell_unit_price,simulate_sale
from tools.stoneage_map_world_shop import CARRIED_SLOTS,wallet_cap
from tools.stoneage_singleplayer_domain import InventorySlot,InventoryItem,PlayerState
from tools.stoneage_singleplayer_persistence import encode_persistent_state,decode_persistent_state

TYPES={k:i for i,k in enumerate(("FIST","AXE","CLUB","SPEAR","BOW","SHIELD","HELM","ARMOUR",
         "BRACELET","ANCLET","NECKLACE","RING","BELT","EARRING","NOSERING","AMULET",
         "OTHER","BOOMERANG","BOUNDTHROW","BREAKTHROW"))}
GROUPS={"ACCESSORY","OFFENCE","DEFENCE"}

def qualify_sale(raw):
    if any(marker in raw for marker in (b"LIMITSHOP",b"EVENT",b"EXPRESS")):
        return None,"control_marker"
    try:fields=arg_fields(raw)
    except (ValueError,UnicodeError):return None,"unknown_argument_grammar"
    if set(fields)-ALLOWED:return None,"unknown_or_special_fields"
    if not fields.get("sell_msg"):return None,"no_explicit_sell_route"
    # In normal shops sell_msg and ordinary menu are independent of the
    # sellonly_msg string; the special control branches above stay held.
    if fields.get("special_item"):return None,"special_sale_held"
    rate=fields.get("sell_rate")
    if rate is None or not re.fullmatch(rb"[0-9]{1,2}(?:\.[0-9]{1,4})?",rate):
        return None,"unqualified_rate"
    rate=float(rate)
    if not 0<rate<=1:return None,"unqualified_rate"
    try:
        raw_types=fields.get("limititemtype",b"").decode("ascii","strict")
        types=tuple(x.strip() for x in raw_types.split(",")) if raw_types else ()
        if any(x not in TYPES and x not in GROUPS for x in types):
            return None,"unknown_sale_type"
        numbers=fields.get("limititemno",b"")
        specs=tuple(tuple(x) for x in inventory_tokens(numbers)) if numbers else ()
    except (ValueError,UnicodeError):
        return None,"unknown_sale_whitelist"
    if not types and not specs:return None,"empty_sale_whitelist"
    return (rate,types,specs),"ordinary"

def sale_candidates(config,catalogue):
    if config is None:return {}
    rate,types,specs=config
    out={}
    for i,offer in catalogue.items():
        item=ShopItem(i,offer.item_view["raw_type"],offer.base_cost)
        if not sell_whitelisted(item,limit_item_types=types,exact_type_labels=TYPES,limit_item_ids=specs):
            continue
        price=sell_unit_price(offer.base_cost,normal_sell_rate=rate)
        if 1<=price<=100000000:out[i]=(offer,price)
    return out

def sale_quote(session,row,slot_index):
    if session.world_profile!="recovered25" or type(slot_index) is not int or not 0<=slot_index<CARRIED_SLOTS:return None
    state=session.player_state
    if state.character is None:return None
    item=state.inventory.get(InventorySlot(slot_index))
    if not isinstance(item,InventoryItem) or item.slot!=InventorySlot(slot_index):return None
    entry=row.get("ordinary_sale_candidates",{}).get(item.template_id.value)
    if entry is None:return None
    offer,price=entry
    if dict(item.view)!=dict(offer.item_view):return None
    return item.template_id.value,offer.item_view["name"],price

def sale_quotes(session,row):
    return [(i,*q) for i in range(CARRIED_SLOTS) if (q:=sale_quote(session,row,i)) is not None]

def sell(session,row,slot_index,*,confirmed,expected_quote):
    current=sale_quote(session,row,slot_index)
    if current is None:return session,"unqualified"
    if not confirmed:return session,"cancelled"
    if current!=expected_quote:return session,"quote_changed"
    state=session.player_state
    gold=state.character.fields.get("gold");cap=wallet_cap(session)
    if type(gold) is not int or gold<0 or cap is None:return session,"unknown_wallet"
    if any(not isinstance(slot,InventorySlot) or not isinstance(item,InventoryItem) or
           slot!=item.slot or not 0<=slot.value<CARRIED_SLOTS for slot,item in state.inventory.items()):
        return session,"unknown_inventory"
    offer,price=row["ordinary_sale_candidates"][current[0]]
    rate,types,specs=row["ordinary_sale_config"]
    item=ShopItem(current[0],offer.item_view["raw_type"],offer.base_cost)
    result=simulate_sale(item=item,sell_quantity=1,current_gold=gold,max_gold=cap,
        whitelisted=sell_whitelisted(item,limit_item_types=types,exact_type_labels=TYPES,limit_item_ids=specs),
        normal_sell_rate=rate)
    if not result["success"]:return session,result["reason"]
    if not result["item_instance_deleted"] or result["proceeds"]!=price:
        raise ValueError("ordinary sale outcome differs from original quote")
    copy=decode_persistent_state(encode_persistent_state(state))
    del copy.inventory[InventorySlot(slot_index)]
    copy.character=PlayerState({**copy.character.fields,"gold":result["gold_after"]})
    return replace(session,player_state=copy),"sold"
