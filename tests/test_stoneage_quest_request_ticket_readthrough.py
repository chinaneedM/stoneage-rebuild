import unittest
from collections import Counter
from unittest.mock import patch

from tools import stoneage_quest_request_ticket_readthrough as lab


class TicketReadthroughTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = lab.report()
        cls.rows = cls.report["rows"]

    def test_only_1100_has_orders_and_no_live_outcome(self):
        self.assertEqual(self.report["floor"], 1100)
        self.assertFalse(any(self.report["limits"].values()))
        self.assertEqual(len(self.report["orders"]), 8)
        self.assertTrue(all((r["floor"], r["field9_reads"], r["case"][1]) == (1100, 0, 0)
                            for r in self.report["orders"]))
        self.assertEqual(Counter(v["status"] for v in self.rows), {
            "single_control": 4, "partial_unpaid": 2, "incomplete_bag": 6, "missing_origin": 2,
            "no_order": 2, "unmeasured_quantity": 2})

    def test_drafts_are_not_the_zero_work_control(self):
        self.assertEqual(self.report["pending_floor"], 4000)
        self.assertEqual(self.report["signed_draft_work80"], -1)
        reads = [[1, 9], [2, 9], [3, 9], [4, 9], [4, 5], [4, 6], [4, 8]]
        self.assertEqual(self.report["pending"], [[i, n, -1, [80*n], reads, 1000000, 7, None]
                                                 for i in (3, 4) for n in (1, 2)])
        for key, value in ((2, 0), (5, 999800), (6, 8), (7, 0)):
            wrong = lab._stops()
            wrong[0][key] = value
            with patch.object(lab, "_measure", return_value=(lab._expected(), wrong)), self.assertRaises(ValueError):
                lab.report("unused", "unused")

    def test_reopened_draft_feeds_two_separate_stands(self):
        self.assertEqual(self.report["first_item_change"], [59, 1, 0])
        self.assertEqual(self.report["second_item_changes"], [])
        for row in self.rows:
            birth, _, qty, size = row["case"]
            if qty != 1 or size != 24 or row["mode"] not in ("original", "reverse_keys"):
                self.assertEqual(row["gates"], [])
                continue
            self.assertEqual((row["gold"], row["field30"], row["ids"]),
                             (999800, 1 << (birth-1), list(lab.inv.IDS)))
            self.assertEqual(len(row["gates"]), 2)
            for k, (moved, saved) in enumerate(row["gates"]):
                target = [10202, 21, (33, 27)[k]]
                self.assertEqual((moved["birth"], moved["gate"], moved["moved"]), (birth, k, 1))
                self.assertEqual([moved["actor"], moved["obj"], moved["target"]], [target]*3)
                self.assertEqual((moved["source_chain"], moved["target_chain"]), ([], [1]))
                self.assertEqual(saved, [target, 1, 8])

    def test_ticket_count_alone_conflates_three_balances(self):
        for i in (3, 4):
            self.assertEqual({(r["gold"], r["status"]) for r in self.rows
                              if r["case"][0] == i and r["ids"] == list(lab.inv.IDS)}, {
                (1000000, "partial_unpaid"), (999600, "incomplete_bag"),
                (999800, "single_control"), (999800, "missing_origin")})
            missing, = [r for r in self.rows if r["case"] == [i, 0, 1, 24] and r["mode"] == "no_last_item"]
            self.assertEqual((missing["gold"], missing["ids"]), (999800, list(lab.prefix)))

    def test_registration_attempts_do_not_prove_item_presence(self):
        truncated = [v for v in self.rows if v["mode"] == "short_array"]
        self.assertEqual([(v["registration_calls"], len(v["ids"])) for v in truncated], [(8, 5)]*2)
        self.assertTrue(all(not v["gates"] and v["gold"] == 999800 for v in truncated))

    def test_amount_and_slot_order_must_match(self):
        order = lab._orders()[0]
        self.assertEqual(lab._projection(order, 999799, 4, lab.inv.IDS), "balance_mismatch")
        self.assertEqual(lab._projection(order, 999800, 4, lab.inv.IDS[::-1]), "incomplete_bag")
        self.assertEqual(lab._projection(order, 999800, 8, lab.inv.IDS), "missing_origin")
        self.assertEqual(lab._projection(dict(order, debit=[]), 999800, 4, lab.inv.IDS),
                         "balance_mismatch")

    def test_cannot_substitute_other_counter_or_unmatched_order(self):
        origin = lab._orders()[0]
        for change in (dict(floor=4000), dict(field9_reads=4), dict(case=[3, 1, 1, 24]),
                       dict(case=[3, 0, 1, 9]), dict(result=True), dict(inserted=[13]),
                       dict(added=[[12, 9, 2423]]), dict(tax_input=160)):
            with self.subTest(change=change):
                self.assertNotEqual(lab._projection(dict(origin, **change), 999800, 4, lab.inv.IDS),
                                    "single_control")

    def test_refuse_one_root_or_altered_gate(self):
        for args in ((None, "unused"), ("unused", None)):
            with self.assertRaises(ValueError):
                lab.report(*args)
        wrong = lab._expected()
        wrong[0]["gates"][0][0]["target_chain"] = []
        with patch.object(lab, "_measure", return_value=(wrong, lab._stops())), self.assertRaises(ValueError):
            lab.report("unused", "unused")
