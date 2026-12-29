"""Cross-check the exact exchange inputs against public stock and loaded offers.

The item lists are source references. Only verify_shops inspects the offers
already bound in memory. Neither check opens private files or buys an item.
"""
from collections import Counter
from hashlib import sha256
import json

from tools import stoneage_item05_shop_stock as stock
from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_character_npc_purchase_runtime import quote
from tools.stoneage_character_npc_shop_reference import STOCK_SHA
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, frozen_catalogue, indexed, read, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_materials import _closure, _rules
from tools.stoneage_rules01_shop_gate_reference import BoundedOrdinaryShopOffer


ITEM05 = "27f353ce83fe8b8c5f89da633f7456c666d448b4"
ITEM01 = "3bde3b7df43725f28cdac355823667a0ba87e9b1"
OVERLAP = ("STONEAGE-CHARACTER-NPC-RESIDUAL-DIRECTION-CI-20261223.json",
           "8b620364d9113dfcd098aee8bcf285a6d0adf518")
EXTRA = ("STONEAGE-CHARACTER-NPC-GENERATION-REMAINING-SERVICES-CI-20261223.json",
         "ed37b1b1309e0a73802ddc46725fd5d13d913817")
REUSE = ("STONEAGE-CHARACTER-NPC-GENERATION-REUSE-CI-20261223.json",
         "c18392f8b546aafe109137b964a8807af3cfb503")
SHOP = ("genout/shop_m3.create", 39)
ARG = "genout/ss_30504_10_11"


def _digest(rows):
    return sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


def _inputs():
    plans = tuple(exchange.catalogue().values())
    ids = {n for p in plans for n in p.ids}
    require(len(plans) == 55 and len(ids) == 16 and len({p.site.key for p in plans}) == 12,
            "exchange input scope drift")
    return plans, ids


def _inventory(ids):
    doc = _load(stock.REPORT.name, ITEM05)
    prior = _load(stock.STOCK.name, ITEM01)
    args, links = doc["ordered_argument_tokens"], doc["creations"]
    require(doc["source_archive_sha256"] == prior["source_original_mixed25_community_RAR_SHA256"] == CARRIER
            and len(args) == 224 and len(links) == 191, "shop source scope drift")
    stock.validate_projection(args, links, prior)
    listings = [(path, n) for path, row in args.items() for _, n, _ in stock.occurrences(row["tokens"])]
    hits = [(p, n) for p, n in listings if n in ids]
    require(len(listings) == 2385 and len({n for _, n in listings}) == 1210
            and hits == [(ARG, 2708)] and args[ARG]["tokens"] == [2708], "unexpected stock intersection")
    source = indexed(read(NPC)["create_rows"])
    row = source[SHOP]
    link, = [r for r in links if r["argument_path"] == ARG]
    require(link["create_path"] == SHOP[0] and link["source_block_sha256"] == row[4]
            and link["source_floorid_raw"] == row[5] == 30504 and row[7] == [10, 11, 10, 11]
            and row[11] == "npcgen_shop" and link["argument_sha256"] == args[ARG]["source_sha256"]
            and row[15] == [[ARG, "EXACT_SAME_NPC_SUBTREE_PATH", link["argument_sha256"]]],
            "different 2708 stock source")
    return doc, source


def _manifest(doc, source):
    # Rebuild the original 212-key load_shops manifest. The unified loader
    # separately appends two or three read-only references after that check.
    overlaps = {tuple(k) for row in _load(*OVERLAP)["result"]["overlap_cells"] for k in row["source_keys"]}
    extra = {tuple(r["key"]): r for r in _load(*EXTRA)["result"]["rows"] if r["role"] == "ItemShop"}
    missing = {r[2] for r in doc["projection"]["exception_slots"] if r[4] == "only_alternate"}
    base, rows = [], {}
    for key, r in source.items():
        if r[11] not in ("npcgen_shop", "npcgen_limitshop") or key in overlaps:
            continue
        (path, kind, pin), = r[15]
        arg = doc["ordered_argument_tokens"].get(path)
        require(kind == "EXACT_SAME_NPC_SUBTREE_PATH" and (not arg or arg["source_sha256"] == pin),
                "different shop parameter")
        tokens = arg["tokens"] if arg else []
        slots = [[n, "MISSING" if n in missing else "DEFINED"] for _, n, _ in stock.occurrences(tokens)]
        rows[key] = (r[5], arg is not None, slots)
        if key in extra:
            proof = extra[key]
            require(not proof["purchase_enabled"] and proof["argument_sha256"] == pin
                    and proof["source_stock_sha256"] == _digest(slots), "read-only shop drift")
        else:
            intervals = [[v, v] if type(v) is int else v for v in tokens]
            base.append([*key, r[5], path, pin, intervals, slots])
    require(len(base) == 212 and len(extra) == 3 and len(rows) == 215 and _digest(sorted(base)) == STOCK_SHA,
            "different bound shop manifest")
    return rows, set(extra)


def audit():
    plans, ids = _inputs()
    doc, source = _inventory(ids)
    rows, extra = _manifest(doc, source)
    related = [p for p in plans if 2708 in p.ids]
    require(Counter((p.ids, p.keyword) for p in related)
            == Counter(((2708,)*count, word) for count in (1, 2) for word in (1, 2, 3)),
            "different single or double item inputs")
    blocks = frozen_catalogue()["source_event_blocks"]
    grants = Counter(n for b in blocks for op in ("GetItem", "GetRandItem")
                     for n in b["item_numeric_refs"].get(op, ()) if n in ids)
    unknown = sum(bool({"GetItem", "GetRandItem"}.intersection(b["has_noninteger_operation_arguments"]))
                  for b in blocks)
    rules, _ = _rules(blocks)
    require(len(blocks) == 1349 and unknown == 1 and ids - grants.keys() == {2446, 2469, 2470}
            and grants[2708] == 6 and not _closure(rules, []), "different explicit grant scope")
    return dict(schema="stoneage.quest.exchange.supply.r1", cases=len(plans), input_ids=sorted(ids),
                stock_lists=224, expanded_occurrences=2385, distinct_stock_ids=1210,
                listed_inputs=[2708], source_site=[30504, 10, 11], matching_cases=len(related),
                base_shops=len(rows)-len(extra), additional_readonly=len(extra), stock_sha256=STOCK_SHA,
                event_sections=len(blocks), missing_numeric_grant_ids=sorted(ids - grants.keys()),
                unresolved_grant_sections=unknown,
                grant_sections_2708=grants[2708], introduced_from_empty_in_39_sections=False,
                offers_checked=False, all_acquisition_channels_checked=False)


def verify_shops(shops):
    """Check load_shops or either exact load_functions variant (54/117 visuals)."""
    _, ids = _inputs()
    rows, extra = _manifest(*_inventory(ids))
    legacy = {tuple(r["key"]) for r in _load(*REUSE)["result"]["rows"] if r["role"] == "ItemShop"
              and r["status"] in ("REUSED_EXISTING_SEED", "QUALIFIED_TEMPORARY_ADDITION")}
    base = rows.keys() - extra
    require(len(legacy) == 2 and legacy < extra and shops.keys() in (base, base | legacy, rows.keys()),
            "incomplete bound shop set")
    sellers = offers = 0
    for key, shop in shops.items():
        floor, listed, slots = rows[key]
        actual = [[s["item_id"], s["status"]] for s in shop["items"]]
        require(tuple(shop["key"]) == key and shop["role"] == "ItemShop" and shop["floor"] == floor
                and shop["has_list"] is listed and _digest(actual) == _digest(slots), "bound stock drift")
        options = shop["ordinary_offers"]
        require(type(options) is dict and not ids.intersection(options), "exchange material offer found")
        if key in extra:
            require(shop.get("generation_readonly") is True and not options, "read-only shop offer")
        listed_ids = {n for n, status in slots if status == "DEFINED"}
        require(all(type(n) is int and n > 0 and n in listed_ids and type(o) is BoundedOrdinaryShopOffer
                    and n == o.offered_item_id == o.selected_item_id for n, o in options.items()),
                "unbound ordinary offer")
        sellers += bool(options)
        offers += len(options)
    target = shops[SHOP]
    table = target["items"][0]["source"]
    pin = exchange.item_sources()[2708]
    require((target["x"], target["y"]) == (10, 11) and table and table["sha256"] == pin["sha256"]
            and table["line"] == pin["line"] and table["alias"] == pin["imagenumber"]
            and not target["ordinary_offers"] and quote(target, 2708) is None, "different 2708 listing")
    # Accepted unified run 51042447307. Reject an accidentally empty offer map.
    require((sellers, offers) == (148, 1836), "different ordinary purchase coverage")
    return dict(base_shops=212, additional_readonly=len(shops)-212, ordinary_shops=sellers,
                ordinary_offers=offers, matching_offers=0, listed_2708=True, quoted_2708=False)


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
