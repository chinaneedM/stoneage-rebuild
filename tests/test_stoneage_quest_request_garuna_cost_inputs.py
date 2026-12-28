"""Check condition ownership, price writes and independent cost trial addresses."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_garuna_cost_inputs as audit


class GarunaCostInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.sites = {r["site"]: r for r in cls.doc["sites"]}
        cls.cost = audit.cost.load_report()
        cls.q11 = audit._report("11")
        cls.refs = {audit.conditions.anon._key(r): r for r in audit.conditions.request_index()["requests"]}
        cls.blocks = {(r["script_path"], r["script_block_ordinal"]): r
                      for r in audit.frozen_catalogue()["source_event_blocks"]}

    def test_scope_and_physical_trials(self):
        self.assertEqual(self.doc["summary"], dict(
            trials=40, sites=4, traces=36, roles=dict(REQUEST=34, MESSAGE=4, unselected=2),
            request_groups={"1": 17, "2": 17}, compared_singles=4, same_joint_selection=17,
            same_joint_input=0, with_read=30, with_write=22, charged_without_insertion=8,
            outcomes=dict(inserted=14, factory=4, insert=4, no_write=18), added_to_existing=2, zero_pairs=4))
        self.assertEqual(self.doc["sha256"], "c63c6069959c0d39edb104590cb3785cf4ba6c7abe8300f2155badf1b105331f")
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertEqual(self.doc["sites_sha256"], audit.digest(self.doc["sites"]))
        self.assertFalse(any(self.doc["limits"].values()))
        for i, r in enumerate(self.rows):
            self.assertEqual((r["index"], r["input_position"]), (i, ["inputs", i]))
            self.assertEqual(r["position"], ["observation", "trials", i])
            self.assertEqual(r["trace"], audit.digest(self.cost["observation"]["trials"][i]))
            self.assertEqual(r["differences"], ["slots", "end", "level"])

    def test_joint_and_single_scans_are_distinct(self):
        self.assertEqual([r["joint"]["index"] for r in self.doc["sites"]], [64, 97, 105, 110])
        self.assertEqual([s["index"] for r in self.doc["sites"] for s in r["singles"]],
                         [58, 61, 91, 94, 101, 103, 106, 108])
        self.assertEqual(Counter(r["single_index"] for r in self.rows), {58: 8, 94: 8, 103: 9, 106: 9, None: 6})
        for site in self.sites.values():
            joint = site["joint"]
            a, b = site["singles"]
            self.assertEqual(joint["trace"], a["trace"])
            self.assertNotEqual(joint["before"], a["before"])
            self.assertNotIn("receipt", joint)
            self.assertEqual([s["receipt"]["wallet_recorded"] for s in (a, b)], [False, False])
            self.assertIsNone(site["quantity"])
            self.assertNotEqual(site["q11_block"], site["section"])

    def test_held_and_unselected_controls(self):
        for i, selected in ((7, [1, 1]), (17, [1, 2]), (8, [5, 1]), (18, [5, 1])):
            r = self.rows[i]
            self.assertEqual((r["role"], r["selected"], r["header"]), ("MESSAGE", selected, [0, 4, 231]))
            self.assertNotEqual(r["section"], r["target_section"])
            self.assertIsNone(r["single_index"])
        for i, item in ((27, 2504), (37, 2503)):
            r = self.rows[i]
            self.assertEqual((r["case"], r["role"], r["charged_amount"]), ("held", "REQUEST", 3000))
            self.assertEqual((r["count_before"], r["count_after"], r["added"]), (1, 2, [[8, item]]))
        for i in (28, 38):
            r = self.rows[i]
            self.assertEqual((r["selected"], r["stop"], r["header"]), ([-1, -1], "_rand", None))
            self.assertIsNone(r["section"])
            self.assertIsNone(r["phase"])

    def test_missing_write_zero_write_and_failed_insertion(self):
        for i in (0, 10, 20, 30):
            short, exact, extra, factory, insert, full = self.rows[i+1:i+7]
            self.assertTrue(short["reads9"])
            self.assertEqual(full["reads9"], [])
            for r in (short, full):
                self.assertEqual(r["writes"], [])
                self.assertIsNone(r["charged_amount"])
                self.assertEqual(r["gold_before"], r["gold_after"])
            self.assertEqual(extra["writes"], [1])
            for r in (exact, factory, insert):
                self.assertEqual(r["writes"], [0])
                self.assertEqual(r["charged_amount"], r["price"])
                self.assertEqual(r["requested"], [r["item"]])
            self.assertEqual([bool(r["added"]) for r in (exact, factory, insert)], [True, False, False])
            self.assertEqual([r["outcome"] for r in (factory, insert)], ["factory", "insert"])

    def test_zero_labels_compare_only_the_observed_outputs(self):
        for i in (9, 19, 29, 39):
            zero, exact = self.rows[i], self.rows[i-7]
            self.assertEqual((zero["case"], exact["case"]), ("zero", "exact"))
            self.assertGreater(zero["gold_before"], 0)
            self.assertEqual(zero["same_output_as"], exact["index"])
            self.assertEqual(zero["trace"], exact["trace"])
            self.assertNotEqual(zero["position"], exact["position"])

    def test_wrong_q11_and_input_addresses(self):
        for key in ("literal", "block", "quantity"):
            q11 = deepcopy(self.q11)
            e = q11["source_event_scripts"][1]["events"][0]
            if key == "literal":
                e["other_numeric_controls"][0]["value"] = 3000
            elif key == "block":
                e["block_sha256"] = self.sites[5]["q11_block"]
            else:
                e["commands"][0]["operands"][0]["explicit_quantity"] = 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit._declarations(q11, self.cost, self.refs)
        bad = deepcopy(self.cost)
        bad["inputs"][2], bad["inputs"][9] = bad["inputs"][9], bad["inputs"][2]
        with self.assertRaises(ValueError):
            audit._join(self.sites, bad, self.q11, self.blocks)

    def test_wrong_selected_group_and_spurious_charge(self):
        for i, key, value in ((12, "selected", [[0, 1], None, [0, 1], None]), (2, "prices", [3000]),
                              (2, "writes", [False]), (1, "gold", 0), (27, "inserted", [7]),
                              (18, "selected", [[5, 2], None]), (28, "stop", "return")):
            bad = deepcopy(self.cost)
            bad["observation"]["trials"][i][key] = value
            with self.subTest(index=i, field=key), self.assertRaises(ValueError):
                audit._join(self.sites, bad, self.q11, self.blocks)

    def test_unrecorded_single_wallet_cannot_be_filled_from_a_trial(self):
        doc = audit.conditions.load_report()
        groups = audit.conditions._resolve(list(self.refs.values()), doc["supplements"])
        bad = deepcopy(doc)
        bad["second_unnumbered"][self.sites[5]["key"]]["writes"] = [0]
        with self.assertRaises(ValueError):
            audit._openings(deepcopy(self.sites), groups, bad, audit.conditions.anon.load_report())
