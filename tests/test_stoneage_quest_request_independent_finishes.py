"""Compare returns by archived address and physical slot history."""
from copy import deepcopy
from functools import cache
import unittest

from tools import stoneage_quest_request_independent_finishes as audit


class IndependentFinishes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["finish_position"]: r for r in cls.doc["entries"]}
        cls.ends = audit.finish.report()["entries"]
        cls.inventory = audit.items.report()["entries"]
        cls.intervals = {r["finish_position"]: r for r in audit.issues.report()["entries"]}

    def test_scope_and_unpaired_alternate(self):
        self.assertEqual(self.doc["summary"], dict(
            positions=9, openings=8, comparisons=8, unpaired=1, same_input=3, same_trace=1,
            same_post=3, same_address=0, clear_inactive=3, initial=32, removed=6,
            retained=25, other=1, requested=8, inserted=5))
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(list(self.rows), [10, 31, 39, 45, 51, 52, 53, 57, 58])
        self.assertEqual({*self.rows, *self.intervals}, {i for i, r in enumerate(self.ends) if r["end_added"]})
        self.assertFalse(self.rows.keys() & self.intervals.keys())
        only = self.rows[51]
        self.assertEqual((only["opening"], only["number"], only["evidence"]["basis"]), (42, 4, "chain_start"))
        self.assertEqual((only["initial"], only["post"]), ([[], [], [], 30, 20], [[], [], [4], 30, 20]))
        self.assertIsNone(only["comparison"])
        with self.assertRaises(ValueError):
            audit._compare(self.ends[51], {}, self.ends[50], self.intervals[50])

    def test_same_slots_different_origins_and_untouched_item(self):
        expected = {10: (12, ["end"], [2423]), 31: (32, ["now", "end"], [18551, 18552]),
                    39: (40, ["now"], [2603]), 45: (48, ["end"], [2426]), 53: (135, [], [2706])}
        for pos, (peer, diff, items) in expected.items():
            row = self.rows[pos]
            other = row["comparison"]
            self.assertEqual((other["finish_position"], other["differences"]), (peer, diff))
            self.assertEqual([s["item"] for s in row["delivery_removed"]], items)
            self.assertTrue(all(s["origin"] == "initial" and s["step"] is None for s in row["delivery_removed"]))
            source = "initial" if pos in (31, 53) else "issue"
            self.assertEqual(other["origins"]["delivery_removed"], [source] * len(items))
        transfer = self.rows[45]
        self.assertEqual(transfer["delivery_other"], [dict(slot=5, item=2414, step=None, origin="initial")])
        self.assertEqual(transfer["post"][0], [[5, 2414], [6, 1206]])
        self.assertEqual(transfer["comparison"]["origins"]["delivery_other"], ["initial"])

    def test_equal_returns_or_traces_do_not_join_histories(self):
        same = self.rows[53]["comparison"]
        self.assertTrue(same["same_input"] and same["same_post"] and same["same_trace"])
        self.assertNotEqual(same["source"], self.rows[53]["source"])
        self.assertFalse(same["same_address"])
        for i in (39, 52):
            row = self.rows[i]
            peer = row["comparison"]
            self.assertTrue(row["clear_inactive"] and peer["same_post"] and peer["same_changes"])
            self.assertFalse(peer["same_input"] or peer["same_trace"])
            self.assertEqual(peer["differences"], ["now"])
        self.assertEqual([s["item"] for s in self.rows[52]["delivery_retained"]], [2417] * 15)
        self.assertEqual(self.rows[52]["comparison"]["origins"]["delivery_retained"], ["intermediate"] * 15)

    def test_matching_station_actor_with_two_distinct_failures(self):
        for pos, fault in ((57, "factory"), (58, "insert")):
            row = self.rows[pos]
            peer = row["comparison"]
            self.assertEqual((row["evidence"]["control"], peer["finish_position"]), (fault, 55))
            self.assertTrue(peer["same_input"])
            self.assertFalse(peer["same_post"] or peer["same_trace"])
            self.assertEqual(peer["same_changes"], fault == "insert")
            self.assertEqual((row["requested"], row["added"], row["end_added"]), ([2517], [], [28]))
            self.assertEqual(peer["origins"]["delivery_retained"], ["intermediate"] * 5)
        self.assertEqual(self.rows[57]["post"], self.rows[58]["post"])
        self.assertNotEqual(self.rows[57]["trace"], self.rows[58]["trace"])

    def test_reject_borrowed_input_changed_address_or_residual_material(self):
        load = cache(audit._load)
        case, = [v for v in audit._inputs(load) if v[1][-1] == "1-missing-now"]
        ref = self.ends[39]
        for patch in (dict(before=self.ends[40]["before"]), dict(position=self.ends[40]["position"]),
                      dict(trace=self.ends[40]["trace"]), dict(opening_witness=1), dict(field30=0)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                audit._initial(dict(ref, **patch), case, load)
        wrong = deepcopy(self.inventory[52])
        wrong["debit"]["terms"][0][1] = 14
        with self.assertRaises(ValueError):
            audit._slots(self.ends[52], wrong)
        with self.assertRaises(ValueError):
            audit._slots(self.ends[53], self.inventory[135])

    def test_reject_changed_interval_history(self):
        ref = self.ends[45]
        slots = audit._slots(ref, self.inventory[45])
        for case in ("origin", "slot", "predecessor", "address"):
            peer = deepcopy(self.intervals[48])
            if case == "origin":
                peer["delivery_removed"][0].update(step=None, origin="initial")
            elif case == "slot":
                peer["delivery_other"][0]["slot"] = 6
            elif case == "predecessor":
                peer["steps"][peer["start"]]["added"].clear()
            else:
                peer["steps"][-1]["position"] = ref["position"]
            with self.subTest(case=case), self.assertRaises(ValueError):
                audit._compare(ref, slots, self.ends[48], peer)
