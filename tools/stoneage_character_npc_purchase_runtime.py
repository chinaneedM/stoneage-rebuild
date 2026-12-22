"""Source-bound ordinary single item acquisition, no item effect execution.

Only unambiguous normal shop parameter shapes and original rows without
initialization callbacks qualify. The original game's complete item
initialization, equipment, use, special price and sale paths remain held.
"""
from collections import Counter
import re
from tools.stoneage_preserved_item_shop_r44 import arg_fields
from tools.stoneage_itemset_schema_probe import INDEX
from tools.stoneage_item_shop_model import buy_unit_price
from tools.stoneage_rules01_shop_gate_reference import BoundedOrdinaryShopOffer
from tools.stoneage_map_world_shop import CARRIED_SLOTS

# Convergent ordinary argument keys. Unknown fields never imply permission.
ALLOWED={"itemlist","buy_rate","sell_rate","limititemno","limititemtype",
         "buy_main","buy_msg","sell_main","sell_msg","main_msg","other_msg",
         "hint_msg","what_msg","level_msg","realy_msg","exrealy_msg",
         "itemfull_msg","stone_msg","special_item","special_rate","sellonly_msg"}

def unknown_argument_keys(raw):
    try:return sorted(set(arg_fields(raw))-ALLOWED)
    except (ValueError,UnicodeError):return []

def qualify_buy(raw,items):
    if any(marker in raw for marker in (b"LIMITSHOP",b"EVENT",b"EXPRESS")):
        return None,"control_marker"
    try:fields=arg_fields(raw)
    except (ValueError,UnicodeError):return None,"unknown_argument_grammar"
    if set(fields)-ALLOWED:return None,"unknown_or_special_fields"
    if not fields.get("buy_msg") or not fields.get("itemlist"):
        return None,"no_explicit_buy_route"
    rate=fields.get("buy_rate")
    if rate is None or not re.fullmatch(rb"[0-9]{1,2}(?:\.[0-9]{1,4})?",rate):
        return None,"unqualified_rate"
    rate=float(rate)
    if not 0<rate<=10:return None,"unqualified_rate"
    # Hold entire ambiguous stock rather than guess displayed index.
    ids=[x["item_id"] for x in items]
    if not 1<=len(ids)<=32 or len(set(ids))!=len(ids) or any(x["status"]!="DEFINED" for x in items):
        return None,"ambiguous_or_overlimit_stock"
    return rate,"ordinary"

def item_view(source,full):
    # Only acquire a stored original template reference. No native item-init
    # callback may be silently dropped, nor can a blank/zero price be assumed.
    fields=full[3]
    if fields[INDEX["initfunc"]].strip():return None
    if not source["name"] or source["marked"]:return None
    for k in ("cost","type","level"):
        if not re.fullmatch(r"[0-9]+",source[k].strip()):return None
    cost=int(source["cost"])
    if not 1<=cost<=100000000:return None
    return dict(name=source["name"],image_alias=source["alias"],source_row_sha256=source["sha256"],
                raw_type=int(source["type"]),raw_level=int(source["level"]),
                ordinary_reference_only=True)

def offers_for(row,raw,full_items,argsha):
    rate,reason=qualify_buy(raw,row["items"])
    if rate is None:return {},reason
    offers={}
    for item in row["items"]:
        i=item["item_id"]
        if i==0 or i not in full_items:continue
        v=item_view(item["source"],full_items[i])
        if v is None:continue
        base=int(item["source"]["cost"])
        price=buy_unit_price(base,rate)
        if not 1<=price<=100000000:continue
        offers[i]=BoundedOrdinaryShopOffer(source_profile="recovered25",evidence_role="LATER_RECOVERED",
            source_receipt="npc-original-ordinary:"+argsha+":"+v["source_row_sha256"],
            offered_item_id=i,selected_item_id=i,item_view=v,base_cost=base,buy_rate=rate,
            usable_slot_count=CARRIED_SLOTS)
    return offers,"ordinary" if offers else "no_qualified_item_init"

def quote(row,item_id):
    offer=row.get("ordinary_offers",{}).get(item_id)
    if offer is None:return None
    return buy_unit_price(offer.base_cost,offer.buy_rate)

def purchase(facade,session,row,item_id,*,confirmed,expected_price):
    offer=row.get("ordinary_offers",{}).get(item_id)
    price=quote(row,item_id)
    if offer is None or type(expected_price) is not int or price!=expected_price or not confirmed:
        return None
    return facade.purchase_reference_offer(session,offer)
