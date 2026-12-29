"""Reuse the combined quest's verified item table at the existing first shop.

Only the isolated combined launcher calls this after both private binders.
No new placements, inventory, equipment, sales, saves or item callbacks.
"""
from dataclasses import astuple, replace
from itertools import chain
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_map_world_shop as counter
from tools import stoneage_quest_courier_journal as journal
from tools import stoneage_quest_courier_reference as courier
from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_character_npc_live_visual import LiveVisualGate
from tools.stoneage_character_npc_visual_layer import NpcVisualPack
from tools.stoneage_map_world_owner_migrate import ordinary
from tools.stoneage_preserved_item_shop_r44 import EXPECTED, INDEX, parse_items
from tools.stoneage_quest_courier_grant import ROOT, require


def _combined(pack):
    """Check the two bound contracts without posing as a nearby player."""
    require(type(pack) is NpcVisualPack and type(pack.live_gate) is LiveVisualGate
            and len(journal._routes(pack)) == 4, "incomplete courier binding")
    recipients, _ = courier.contract(ROOT / courier.INDEX)
    require(journal._same(pack.quest_references, recipients), "different courier sources")
    courier.match_visuals(pack.rows, recipients)
    runtime = getattr(pack, "quest_exchange_transactions", None)
    require(type(runtime) is exchange.Runtime and runtime._pack is pack and runtime._gate is pack.live_gate
            and all(type(index) is MappingProxyType
                    for index in (runtime._sites, runtime._objects, runtime._views, runtime._words)),
            "combined exchange binding required")
    plans = tuple(exchange.catalogue().values())
    sites = {p.site.key: p.site for p in plans}
    require(len(plans) == 55 and len(sites) == 12 and runtime._sites.keys() == sites.keys()
            and runtime._objects.keys() == sites.keys()
            and runtime._views.keys() == exchange.item_sources().keys()
            and runtime._words.keys() == {p.site.key for p in plans if p.keyword},
            "incomplete exchange binding")
    for key, site in sites.items():
        signature = exchange._row_signature(pack.exchanges[key], site)
        expected = exchange._live_object(pack.live_gate, site)
        original, bound = runtime._sites[key]
        require(expected is not None and expected == runtime._objects[key]
                and original == site and journal._same(signature, bound), "exchange site drift")
    for p in plans:
        if p.keyword:
            word = runtime._words[p.site.key].get(p.keyword)
            require(type(word) is str and word, "missing exchange keyword")
    return runtime


def _table(itemset, pack, runtime):
    # An extension may live outside runtime/. Only use the explicit path
    # already supplied to the two quest binders. Never search for a fallback.
    path = Path(itemset).absolute()
    for component in reversed(path.parents):
        ordinary(component)
    ordinary(path)
    pin = EXPECTED["data/itemset.txt"]
    require(pin == counter.MEMBERS[counter.TABLE], "different original item table pins")
    raw = counter._read(path, pin, "combined quest item table")
    rows, count = parse_items(raw)
    require(count == len(rows) == 13252, "different item table extent")
    for n, view in runtime._views.items():
        exchange._view_identity(n, view)
    parcels = ((r["item"], r["item_view"]) for r in pack.quest_grants.values())
    for n, view in chain(runtime._views.items(), parcels):
        name = rows[n][3][INDEX["name"]].decode("cp950", "strict").strip()
        require(name and view["name"] == name, "bound item table mismatch")
    return raw


def attach_counter(shop, pack, itemset):
    """Return the original named shop or a detached, purchase-only reference."""
    require(type(shop) is counter.ShopReference and type(shop.source) is str, "first counter required")
    if shop.source in ("ITEMSET", "SCENE14"):
        return shop
    require(shop.source == "INDEX_ONLY" and type(shop.buy_rate) is float and shop.buy_rate == 1.0
            and shop.image is None and shop.first_weapon_inputs == (), "different first counter")
    try:
        runtime = _combined(pack)
        stock = counter._numeric_rows()
        require(type(shop.stock) is tuple and len(shop.stock) == len(stock) == 17
                and all(type(r) is counter.SourceStockRow and journal._same(astuple(r), astuple(want))
                        for r, want in zip(shop.stock, stock)), "different first counter rows")
        named = counter._with_names(stock, _table(itemset, pack, runtime))
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError):
        # Keep private filenames, names, keywords and source bytes out of UI errors.
        raise ValueError("组合任务的首店来源未通过校验。") from None
    return replace(shop, source="ITEMSET", stock=named, normal_sell_rate=None, sell_type=None)
