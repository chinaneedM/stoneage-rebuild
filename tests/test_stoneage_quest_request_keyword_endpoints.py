from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_keyword_endpoints as ep


class KeywordEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = ep.report()
        cls.catalogue = ep.frozen_catalogue()
        cls.blocks = {(b["script_path"], b["script_block_ordinal"]): b
                      for b in cls.catalogue["source_event_blocks"]}

    def test_each_start_is_an_empty_bag_independent_observation(self):
        initial = self.doc["starts"]
        self.assertEqual([(r["ordinal"], r["credit_id"], r["before"][2]) for r in initial],
                         [(5, 2552, [2]), (6, 2552, []), (5, 2575, [17]), (6, 2575, [])])
        for row in initial:
            self.assertEqual(row["before"][:2], [[], []])
            self.assertEqual(row["post"], [[[5, row["credit_id"]]], *row["before"][1:]])
            self.assertEqual(row["site"][1], 0)
            self.assertEqual(row["site"], self.doc["sites"][row["script"]])

    def test_four_stops_never_become_completed_debits(self):
        self.assertEqual([(r["debit_id"], r["before"][2]) for r in self.doc["ends"]],
                         [(2564, []), (2564, [2]), (2587, [17]), (2587, [])])
        for row in self.doc["ends"]:
            self.assertEqual((row["status"], row["stop"]), ("service_stop", "_NPC_EventAddPet"))
            self.assertNotIn("post", row)
            self.assertIn(row["site"][1], (25, 26))
        self.assertEqual(self.doc["with17_redirect"], ["sainasu/event/oev_edd", 1, 0, 1])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_both_create_tables_bind_distinct_entities(self):
        sites = self.doc["sites"]
        self.assertEqual(Counter(v[0] for v in sites.values()),
                         {"jaruga/event/oev.create": 27, "sainasu/event/oev2.create": 27})
        self.assertEqual(len({tuple(s[2:5]) for s in sites.values()}), 54)
        self.assertEqual(Counter(s[1] for s in sites.values()), {i: 2 for i in range(27)})
        self.assertEqual(self.doc["summary"]["middle"], 48)

    def test_equal_items_do_not_allow_station_substitution(self):
        rows = ep.keywords.report()["entries"]
        first, second = [r for r in rows if r["debit_id"] == 2552]
        first["section"] = second["section"]
        with self.assertRaises(ValueError):
            ep._sites(self.catalogue, ep.read(ep.NPC), rows)

    def test_prior_grant_cannot_gain_an_unobserved_flag(self):
        raw = deepcopy(ep.starts.load_report())
        raw["observations"]["sainasu/event/oev_0cd#6"]["post"][2].append(17)
        with self.assertRaises(ValueError):
            ep._starts(raw, self.blocks, self.doc["sites"])

    def test_reject_invented_service_poststate(self):
        raw = deepcopy(ep.messages.load_report())
        stopped = next(r for r in raw["openings"] if r["stop"] == ep.messages.STOP)
        stopped["post"] = [[], [], [], 1, 20]
        with self.assertRaises(ValueError):
            ep._ends(raw, self.blocks, self.doc["sites"])

    def test_competing_accepts_and_foreign_item_reference(self):
        self.assertEqual(self.doc["summary"]["accept_sections"], 18)
        self.assertEqual(self.doc["summary"]["accept_groups"], 72)
        blocks = self.blocks.copy()
        blocks["foreign", 0] = dict(item_numeric_refs={"GetItem": [2575]})
        with self.assertRaises(ValueError):
            ep._competing(blocks, self.doc["sites"], ep.offers.report()["entries"])


if __name__ == "__main__":
    unittest.main()
