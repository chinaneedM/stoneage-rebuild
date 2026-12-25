from copy import deepcopy
import unittest

from tools import stoneage_quest_request_collection_sources as s


class CollectionSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = s.source_scope()

    def test_issued_missing_and_rewards(self):
        a, b = self.doc["roles"]
        self.assertEqual((a["issued"], a["missing"], a["reward_reference"]),
                         (2431, [2428, 2429, 2430], 2450))
        self.assertEqual((b["issued"], b["missing"], b["reward_reference"]),
                         (2764, [2760, 2761, 2762, 2763], 2765))
        self.assertIs(a["supplied_reward_post"], True)
        self.assertIs(b["supplied_reward_post"], False)
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual([n for n, _ in self.doc["definitions"]], list(s.FOCUS))
        self.assertEqual(self.doc["catalogue"]["missing_grants"], 0)
        self.assertEqual(self.doc["catalogue"]["unresolved"], [["quiz/equiz_03", 0, "GetRandItem"]])
        self.assertEqual(self.doc["stock"], dict(lists=224, linked=184, occurrences=2385, hits=0))

    def test_cannot_promote_missing_item_or_stopped_service(self):
        data = deepcopy(s.events.load_report())
        data["observations"]["13"]["request"]["requested"] = [2428]
        with self.assertRaises(ValueError):
            s._roles(data)
        data["observations"]["13"]["request"]["requested"] = [2431]
        data["observations"]["45"]["matrix"]["31"]["post"] = []
        with self.assertRaises(ValueError):
            s._roles(data)

    def test_new_explicit_grant_or_random_candidate(self):
        cat = s.frozen_catalogue()
        rows = cat["source_event_blocks"]
        for op, value in (("GetItem", 2429), ("GetRandItem", 2762), ("GetItem", 2430.0)):
            first = deepcopy(rows[0])
            first["item_numeric_refs"][op] = [value]
            with self.assertRaises(ValueError):
                s._scripts(dict(cat, source_event_blocks=[first, *rows[1:]]))

    def test_numeric_boundaries_and_columns(self):
        data = b"12428,24280,2428\n0,2760,2430\n"
        self.assertEqual(s._cells(data, 3), [(1, 3, 2428), (2, 2, 2760), (2, 3, 2430)])
        for invalid in (b"2428,1", b"item:2428,1,2", b"2760.0,1,2"):
            with self.assertRaises(ValueError):
                s._cells(invalid, 3)
        self.assertEqual(s._cells(b"2428,2428,2428", 3), [(1, 1, 2428), (1, 2, 2428), (1, 3, 2428)])

    def test_configured_and_alternate_table_roles(self):
        scope = self.doc["private_scope"]
        self.assertEqual(scope["configured"], ["enemy.txt", "group1.txt"])
        self.assertEqual(scope["alternate"], ["enemy2.txt", "group.txt"])
        self.assertEqual(scope["item_columns_one_based"], [15, 14])
        self.assertEqual([row[-1] for row in scope["variants"]], [2428, 2429, 2430, 2760, 2761, 2763, 2762])
        self.assertEqual(scope["unlinked_variants"], [513, 514, 515])
        self.assertEqual([row[2:4] for row in scope["groups"]],
                         [[2764, n] for n in (2760, 2761, 2763, 2762)])
        self.assertEqual((scope["excluded_variant_ids"], scope["excluded_group_enemy_refs_per_table"],
                          scope["excluded_costs_per_table"]), (5, 6, 3))
        self.assertEqual([x[2] for x in self.doc["npc_enemy_item_fields"]], [2431] * 3)

    def test_group_id_is_not_a_variant_link(self):
        lines = [b"0,513,514,515,0"] * 591
        for i, *_, key in s.GROUPS:
            lines[i-1] = f"0,0,0,0,{key}".encode()
        s._group_links(lines)
        for line in (b"0,0,0,0,513", b"0,0,0,0,0,514", b"0,0,0,0,1305"):
            lines[0] = line
            with self.assertRaises(ValueError):
                s._group_links(lines)

    def test_alternate_definition_or_stock_interval(self):
        shard = deepcopy(s._load(s.index.SHARD, s.index.PINS[s.index.SHARD]))
        next(r for r in shard["rows"] if r[0] == 2760)[2] = "0"*64
        with self.assertRaises(ValueError):
            s._definitions(shard)
        doc = deepcopy(s._load(s.stock.REPORT.name, s.STOCK))
        row = next(iter(doc["ordered_argument_tokens"].values()))
        row["tokens"].append([2427, 2430])
        with self.assertRaisesRegex(ValueError, "possible stock source"):
            s._inventory(doc)

    def test_wrong_indirect_owner(self):
        npc = s.read(s.NPC)
        rows = list(npc["template_rows"])
        at = next(i for i, r in enumerate(rows) if r[:2] == ["100/sb_nusu.template", 0])
        rows[at] = list(rows[at])
        rows[at][4] = "WarpMan"
        with self.assertRaises(ValueError):
            s._owners(dict(npc, template_rows=rows))


if __name__ == "__main__":
    unittest.main()
