"""Public receipts and synthetic shop bindings only. No owner tree or save."""
import unittest

from tools import stoneage_quest_exchange_supply_check as supply
from tools.stoneage_character_npc_purchase_runtime import qualify_buy


def offer(n):
    return supply.BoundedOrdinaryShopOffer(
        "recovered25", "LATER_RECOVERED", "synthetic", n, n, {}, 1, 1.0, 15)


class SupplyCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, ids = supply._inputs()
        rows, cls.extra = supply._manifest(*supply._inventory(ids))
        cls.shops = {}
        eligible = []
        for key, (floor, listed, slots) in rows.items():
            items = [dict(item_id=n, status=status) for n, status in slots]
            cls.shops[key] = dict(key=key, role="ItemShop", floor=floor, items=items,
                                  has_list=listed, ordinary_offers={}, generation_readonly=key in cls.extra)
            candidates = sorted({n for n, status in slots if n and status == "DEFINED" and n not in ids})
            if key not in cls.extra and len(candidates) == len(slots) and 1 <= len(slots) <= 32:
                eligible.append((len(candidates), key, candidates))
        # Reproduce the aggregate offer counts for shape and rejection tests.
        # This fixture makes no assertions about eligibility of individual shops.
        remaining = 1836
        for i, (_, key, candidates) in enumerate(sorted(eligible, reverse=True)[:148]):
            chosen = candidates[:remaining-(147-i)]
            cls.shops[key]["ordinary_offers"] = {n: offer(n) for n in chosen}
            remaining -= len(chosen)
        if remaining:
            raise AssertionError("synthetic coverage")
        target = cls.shops[supply.SHOP]
        target.update(x=10, y=11)
        pin = supply.exchange.item_sources()[2708]
        target["items"][0]["source"] = dict(sha256=pin["sha256"], line=pin["line"], alias=pin["imagenumber"])
        cls.base = {k: v for k, v in cls.shops.items() if k not in cls.extra}

    def test_public_source_intersection(self):
        result = supply.audit()
        self.assertEqual((result["cases"], len(result["input_ids"]), result["matching_cases"]), (55, 16, 6))
        self.assertEqual((result["stock_lists"], result["expanded_occurrences"],
                          result["distinct_stock_ids"]), (224, 2385, 1210))
        self.assertEqual(result["listed_inputs"], [2708])
        self.assertEqual(result["source_site"], [30504, 10, 11])
        self.assertEqual(result["missing_numeric_grant_ids"], [2446, 2469, 2470])
        self.assertEqual(result["unresolved_grant_sections"], 1)
        self.assertFalse(result["offers_checked"] or result["all_acquisition_channels_checked"])

    def test_loader_shapes(self):
        legacy = {k: v for k, v in self.shops.items() if k != ("poru/poru01.create", 17)}
        for shops, extras in ((self.base, 0), (legacy, 2), (self.shops, 3)):
            self.assertEqual(supply.verify_shops(shops), dict(
                base_shops=212, additional_readonly=extras, ordinary_shops=148,
                ordinary_offers=1836, matching_offers=0, listed_2708=True, quoted_2708=False))

    def reject(self, key, **changes):
        bad = dict(self.shops)
        bad[key] = dict(bad[key], **changes)
        with self.assertRaises(ValueError):
            supply.verify_shops(bad)

    def test_missing_base_or_partial_additions(self):
        for key in (supply.SHOP, ("poru/poru01.create", 18)):
            bad = dict(self.shops)
            del bad[key]
            with self.assertRaisesRegex(ValueError, "incomplete"):
                supply.verify_shops(bad)
        self.reject(next(iter(self.extra)), generation_readonly=False)

    def test_2708_stock_requires_exact_binding(self):
        slot, = self.shops[supply.SHOP]["items"]
        self.reject(supply.SHOP, x=11)
        self.reject(supply.SHOP, items=[])
        self.reject(supply.SHOP, items=[dict(slot, status="MISSING")])
        self.reject(supply.SHOP, items=[dict(slot, source=dict(slot["source"], sha256="0"*64))])
        self.reject(supply.SHOP, ordinary_offers={2708: offer(2708)})

    def test_other_offers_and_disguised_inputs(self):
        key = next(k for k, row in self.base.items() if row["ordinary_offers"])
        options = self.base[key]["ordinary_offers"]
        n = next(iter(options))
        self.reject(key, ordinary_offers={})
        self.reject(key, ordinary_offers={**options, 2446: offer(2446)})
        self.reject(key, ordinary_offers={**options, n: offer(2446)})

    def test_synthetic_control_marker(self):
        items = self.shops[supply.SHOP]["items"]
        self.assertEqual(qualify_buy(b"EVENT:synthetic\nItemList:2708\n", items), (None, "control_marker"))
