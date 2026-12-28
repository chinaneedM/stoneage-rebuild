import unittest
from copy import deepcopy

from tools import stoneage_quest_request_cleanup_delivery_links as audit
from tools import stoneage_quest_request_branching as branch
from tools import stoneage_quest_request_cleanup_revisit as revisit
from tools import stoneage_quest_request_two_windows as windows


class CleanupDeliveryLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()

    def test_declared_writer_scope(self):
        self.assertEqual(self.doc["summary"]["writers"], 6)
        self.assertEqual(self.doc["summary"]["observed_writer_sections"], 5)
        self.assertEqual(self.doc["alternate"]["ordinal"], 3)
        self.assertFalse(self.doc["alternate"]["post_observed"])

    def test_unique_raw_addresses(self):
        rows = self.doc["entries"]
        self.assertEqual(len(rows), len({(r["blob"], tuple(r["position"])) for r in rows}))
        self.assertEqual(len(rows), 38)

    def test_exact_independent_links_only_failures(self):
        hits = [r for r in self.doc["entries"] if any(x["same_input"] for x in r["comparisons"])]
        self.assertEqual(len(hits), 4)
        self.assertTrue(all(r["flag"] == 2 and r["status"] == "short_grant"
                            and r["post"] == [[], [], [2], 1, 20] for r in hits))
        self.assertFalse(self.doc["limits"]["same_input_is_same_trial"])

    def test_normal_delivery_keeps_reward(self):
        rows = [r for r in self.doc["entries"] if r["flag"] == 2 and r["status"] == "complete_grant"]
        self.assertEqual(len(rows), 8)
        for row in rows:
            self.assertTrue(row["inserted"])
            self.assertFalse(any(c["same_input"] for c in row["comparisons"]))

    def test_missing_field_cannot_match(self):
        _, targets = revisit.collect()
        target = next(t for t in targets if t["field30"] is not None and not t["guarded"])
        state = target["outcomes"]["accept"]["before"]
        self.assertEqual(audit._compare(state, None, target), ["field30"])

    def test_flag_write_does_not_require_reward(self):
        hits = [r for r in self.doc["entries"] if r["status"] == "short_grant" and not r["inserted"]]
        self.assertEqual({r["flag"] for r in hits}, {2, 13, 18, 19})
        self.assertTrue(all(r["flag"] in r["post"][2] for r in hits))

    def test_full_bag_18_is_not_finish(self):
        row, = [r for r in self.doc["entries"] if r["status"] == "no_finish"]
        self.assertEqual(row["flag"], 18)
        self.assertEqual(len(row["post"][0]), 15)
        self.assertNotIn(18, row["post"][2])

    def test_revisit_scope(self):
        self.assertEqual(self.doc["summary"]["actual_revisit_positions"], 144)
        self.assertEqual(self.doc["summary"]["actual_revisit_offers"], {"normal": 18, "factory": 42, "insert": 42})
        self.assertTrue(all(not r["prior_confirmation"] for r in self.doc["revisits"]))

    def test_item_and_field_mask(self):
        self.assertEqual(audit._choice(21, 1, [[], [], [2], 1, 20]), 1)
        self.assertEqual(audit._choice(21, 8, [[], [], [2], 1, 20]), 2)
        self.assertEqual(audit._choice(21, 9, [[], [], [2], 1, 20]), 1)
        self.assertIsNone(audit._choice(21, 2, [[], [], [2], 1, 20]))
        self.assertIsNone(audit._choice(21, 1, [[[5, 2414]], [], [2], 1, 20]))
        self.assertIsNone(audit._choice(21, 1, [[], [2], [], 1, 20]))

    def test_shadow_is_not_clean(self):
        self.assertEqual(len(self.doc["shadows"]), 2)
        for row in self.doc["shadows"]:
            self.assertEqual(row["actual"], [3, 1])
            self.assertEqual(row["clean_ordinal"], 7)
            self.assertFalse(row["consecutive"])

    def test_changed_window_rejected(self):
        doc = deepcopy(windows.report())
        row = next(r for r in doc["cases"] if "delivery" in r)
        row["revisit"][0][1] = [99, 1]
        with self.assertRaises(ValueError):
            audit._windows(doc)

    def test_no_native_or_player_mutation(self):
        for name in ("native_actor", "native_services", "player_write", "gameplay", "all_inputs"):
            self.assertFalse(self.doc["limits"][name])
