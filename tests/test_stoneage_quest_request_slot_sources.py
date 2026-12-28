"""A contact can observe the same physical item before it is eventually removed."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_slot_sources as audit


class SlotSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]

    def test_population(self):
        self.assertEqual(self.doc["summary"], dict(
            addresses=136, inputs=196, prior_insert_locations=71, final=258, requested=141, inserted=137,
            kinds=dict(endpoint=48, independent_finish=9, intermediate=4, matrix=69, following=3, control=3),
            outcomes=dict(removed=75, retained=92, other=29),
            origins=dict(removed=dict(initial=37, prior_insert=38),
                         retained=dict(initial=26, prior_insert=21, matrix_input=45),
                         other=dict(initial=6, matrix_input=1, prior_insert=22))))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))

    def test_each_id_balances(self):
        ids = {s["item"] for r in self.rows for s in r["slots"]} | {v for r in self.rows for v in r["requested"]}
        self.assertEqual(len(ids), 69)
        totals = {name: 0 for name in ("inputs", "requested", "inserted", "final")}
        for item in ids:
            result = audit._summary(self.rows, item)
            for k in totals:
                totals[k] += result[k]
            self.assertEqual(result["inputs"] + result["inserted"] - result["outcomes"].get("removed", 0),
                             result["final"])
        self.assertEqual(totals, {k: self.doc["summary"][k] for k in totals})

    def test_same_input_slot_can_be_observed_twice(self):
        r = audit.report(item=2425)
        self.assertEqual(r["summary"]["prior_insert_locations"], 1)
        self.assertEqual([v["finish_position"] for v in r["entries"]], [46, 47])
        a, b = [next(s for s in v["slots"] if s["item"] == 2425) for v in r["entries"]]
        self.assertEqual(a["source"], b["source"])
        self.assertEqual((a["outcome"], b["outcome"]), ("other", "removed"))
        self.assertEqual(a["source"]["position"], ["observation", "transfer", "main", 0])

    def test_initial_and_inserted_are_not_the_same_source(self):
        for item, inserted in ((2423, 1), (2603, 3), (2426, 1)):
            result = audit.report(item=item)
            self.assertEqual(result["summary"]["origins"]["removed"], {"initial": 1, "prior_insert": inserted})
        self.assertEqual(audit.report(item=2706)["summary"]["origins"]["removed"], {"initial": 2})
        self.assertEqual(audit.report(item=2417)["summary"]["origins"]["retained"],
                         {"initial": 15, "prior_insert": 15})

    def test_different_divergent_prefixes(self):
        earlier, later = self.rows[18:20]
        self.assertEqual(earlier["position"], ["observations", "initial", 5])
        self.assertEqual(earlier["slots"], [])
        s, = later["slots"]
        self.assertEqual((s["item"], s["outcome"], s["source"]["position"]),
                         (2488, "other", ["observations", "later", 0]))
        self.assertEqual(s["source"]["script"], audit.split.PATHS[6])

    def test_missing_insert_and_unrelated_survivor(self):
        missing = audit.report(item=2418)["summary"]
        self.assertEqual((missing["inputs"], missing["requested"], missing["inserted"], missing["final"]),
                         (0, 2, 0, 0))
        r = audit.report(item=2515)["summary"]
        self.assertEqual((r["addresses"], r["inputs"], r["final"]), (10, 8, 11))
        self.assertEqual(r["origins"]["other"], {"matrix_input": 1})
        for bad in (True, 2418.0, "2418", -1, 0, 999999):
            with self.subTest(item=bad), self.assertRaises(ValueError):
                audit.report(item=bad)

    def test_mutated_history_and_balance_fail(self):
        d = audit.issues.report()
        pair = next(r for r in d["entries"] if r["number"] == 19)
        pair["steps"][2]["added"][0][0] = 5
        with self.assertRaises(ValueError):
            audit._history(d)
        row = deepcopy(self.rows[47])
        row["slots"].pop()
        with self.assertRaises(ValueError):
            audit._summary([row])
        contact = audit.finish.report()["entries"][47]
        record = audit.items.report()["entries"][47]
        wrong = [[r["slot"], r["item"], r["source"]] for r in deepcopy(self.rows[47]["slots"])]
        wrong[1][2]["position"] = contact["position"]
        with self.assertRaises(ValueError):
            audit._row(47, contact, record, "endpoint", wrong)
