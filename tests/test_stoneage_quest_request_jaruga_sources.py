import json
import unittest
from tools import stoneage_quest_request_jaruga_sources as s


class JarugaSources(unittest.TestCase):
    def test_coverage_with_unlinked_inventory_and_unresolved_grant(self):
        doc = s.report()
        self.assertEqual(doc, json.loads(json.dumps(doc)))
        self.assertEqual(doc["inventory"], dict(files=224, linked=184, unlinked=40, hits=0,
                         explicit_tokens=1588, range_tokens=136, expanded_occurrences=2385))
        self.assertEqual(doc["scripts"]["operations"], {"GetItem":420, "GetRandItem":50})
        self.assertEqual(doc["scripts"]["unresolved"], [["quiz/equiz_03", 0, "GetRandItem"]])
        self.assertFalse(any(doc["limits"].values()))

    def test_reject_material_even_within_a_range(self):
        for token in (2468, [2467,2469], [2468,2468]):
            data = s._load(s.stock.REPORT.name, s.STOCK)
            row = next(iter(data["ordered_argument_tokens"].values()))
            row["tokens"].insert(0, token)
            with self.assertRaisesRegex(ValueError, "possible shop source"):
                s._inventory(data)

    def test_incomplete_table_and_invalid_intervals(self):
        for tok in (True, [2,1], [1,False]):
            data = s._load(s.stock.REPORT.name, s.STOCK)
            row = next(iter(data["ordered_argument_tokens"].values()))
            row["tokens"].insert(0, tok)
            with self.assertRaisesRegex(ValueError, "invalid interval"):
                s._inventory(data)

    def test_token_boundary_not_an_amount_or_item_direction(self):
        self.assertEqual(len(s.TOKENS.findall(b"12468 24680 I2468,2468")), 2)
        self.assertEqual([r[0] for r in s.HITS], [2,14,26])
        self.assertEqual(sum(r[-1] for r in s.HITS), 6)
        with self.assertRaises(ValueError):
            s._trailer(b"2468,2468")

    def test_ambiguous_or_new_grant_invalidates_scope(self):
        cat = s.frozen_catalogue()
        first = dict(cat["source_event_blocks"][0], item_numeric_refs={"GetItem":[2468]})
        with self.assertRaisesRegex(ValueError, "new material reference"):
            s._grants(dict(cat, source_event_blocks=[first, *cat["source_event_blocks"][1:]]))
