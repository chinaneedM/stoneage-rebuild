import unittest
from copy import deepcopy

from tools import stoneage_quest_request_material_origins as origins


class MaterialOrigins(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = origins.report()
        cls.blocks = origins.frozen_catalogue()["source_event_blocks"]
        cls.stock = origins._load(origins.collection.stock.REPORT.name, origins.collection.STOCK)
        cls.npc = origins.read(origins.collection.NPC)
        cls.grants = origins._catalogue(cls.blocks)[1]

    def test_scope_tracks_the_preloaded_ids_and_excludes_issued_items(self):
        result = self.out
        self.assertEqual((result["events"], result["items"], result["grant_sites"]), (7, 16, 14))
        self.assertEqual(result["no_numeric_grant"], [2428, 2429, 2430, 2760, 2761, 2762, 2763])
        self.assertEqual(result["unresolved"], [["quiz/equiz_03", 0, "GetRandItem"]])
        self.assertFalse(any(result["limits"].values()))
        items = [m for row in result["entries"] for m in row["materials"]]
        self.assertEqual(len({m["item"] for m in items}), 16)
        self.assertEqual(sum(len(m["declared_grants"]) for m in items), 14)
        for m in items:
            self.assertNotIn(m["item"], [2431, 2699, 2764, 2479])
            self.assertEqual(len(m["definition"]), 64)
            self.assertEqual(m["listed"], 18556 <= m["item"] <= 18559)

    def test_numeric_grant_cannot_substitute_a_delivery_operand(self):
        blocks = self.blocks.copy()
        i = next(i for i, b in enumerate(blocks) if b["event_number"] == 13 and b["raw_type"] == "ACCEPT")
        blocks[i] = deepcopy(blocks[i])
        blocks[i]["item_numeric_refs"]["GetItem"] = [2428]
        with self.assertRaises(ValueError):
            origins._catalogue(blocks)
        blocks[i] = deepcopy(self.blocks[i])
        blocks[i]["item_numeric_refs"]["DelItem"].pop()
        with self.assertRaises(ValueError):
            origins._catalogue(blocks)

    def test_literal_stock_has_one_template_and_one_bound_creation(self):
        stock = self.out["stock"]
        self.assertEqual(stock["literal_positions"], [[29, 18556], [30, 18557], [31, 18558], [32, 18559]])
        self.assertEqual((stock["lists"], stock["occurrences"]), (224, 2385))
        self.assertEqual((stock["floor"], stock["center"]), (2000, [65, 67]))
        self.assertEqual(stock["create"], ["my/shop/shopall.create", 2])

    def test_same_ids_in_a_range_do_not_count_as_literal_operands(self):
        stock = deepcopy(self.stock)
        tokens = stock["ordered_argument_tokens"][origins.SHOP]["tokens"]
        tokens[28:32] = [[18556, 18559]]
        with self.assertRaises(ValueError):
            origins._shop(stock, self.npc)

    def test_unbound_or_ambiguous_placement_is_refused(self):
        stock = deepcopy(self.stock)
        entries = stock["creations"]
        link, = [r for r in entries if r["argument_path"] == origins.SHOP]
        link["source_floorid_raw"] = 1999
        with self.assertRaises(ValueError):
            origins._shop(stock, self.npc)
        link["source_floorid_raw"] = 2000
        entries[next(i for i, r in enumerate(entries) if r is not link)] = link
        with self.assertRaises(ValueError):
            origins._shop(stock, self.npc)

    def test_unrelated_roster_offer_does_not_grant_2607(self):
        windows = self.out["offers"]
        self.assertEqual([r["ordinal"] for r in windows], [2, 6])
        self.assertEqual([r["input"][1:3] for r in windows], [[[35], []], [[], [35]]])
        entries = origins._load(origins.offers.NAME, origins.offers.BLOB)["entries"]
        row = next(r for r in entries if r["script"] == origins.REGION and r["ordinal"] == 2)
        row["roster"] = [[221, 0, 25], [222, 0, 25]]
        with self.assertRaises(ValueError):
            origins._offers(self.grants, entries)

    def test_reversed_slot_order_and_fresh_second_control(self):
        rows = self.out["warp_prefixes"]
        self.assertEqual([r["same_slot_prefix"] for r in rows], [False, True, False, True])
        self.assertEqual(rows[0]["input"][0], [[5, 2699]])
        self.assertEqual(rows[0]["supplied_slots"], [[5, 2698], [6, 2699]])
        self.assertEqual(rows[3]["input"][0], [[5, 18551]])
        self.assertTrue(all("post" not in r and r["stop"] == "_NPC_EventWarpNpc" for r in rows))

    def test_identical_slots_do_not_justify_a_return(self):
        source = origins.supplied.sink
        obs = deepcopy(source.load_report()["observations"])
        row = self.out["warp_prefixes"][1]
        edge = obs["boundary"]
        edge["post"] = origins._post(source.STATES[2])
        with self.assertRaises(ValueError):
            origins._warp(self.grants, 2706, source.PATHS[1], 1, row["input"], edge, row["supplied_slots"])
