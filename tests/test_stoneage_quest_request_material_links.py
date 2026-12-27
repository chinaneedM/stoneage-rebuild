"""Material custody is local to a recorded trial, even for identical replies."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_material_links as audit


class MaterialLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.cases = {r["case"]: r for r in cls.doc["samples"]}
        cls.items = {r["item"]: r for r in cls.doc["items"]}
        cls.history = {h["case"]: h for h in audit.history.report()["histories"]}

    def test_scope_keeps_positions_not_just_digests(self):
        self.assertEqual(self.doc["summary"], dict(samples=49, contacts=72, distinct_traces=65,
                         adjacent=23, revisits=4, comparisons=26, openings=[7, 8, 9, 10, 38, 39, 40],
                         removed=30, inserted=29, requested=45, failures=16, stops={"return": 70, "_rand": 2}))
        self.assertEqual(len(self.cases), 49)
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["samples"]))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_physical_instances_conserve_every_material(self):
        for item, r in self.items.items():
            self.assertEqual(r["initial"] + r["inserted"], r["removed_total"] + r["retained"])
            self.assertEqual(r["requested"], r["inserted"] + r["failed"])
            balance = audit.history.report(item=item)["item_balance"]
            for field in ("initial", "inserted", "removed_input", "removed_earlier", "requested", "failed"):
                self.assertEqual(r[field], balance[field], (field, item))
            self.assertEqual(r["retained"], balance["last_visible"])

    def test_no_successor_after_stop_or_between_independent_cases(self):
        for row in self.cases.values():
            steps = row["contacts"]
            self.assertIsNone(steps[-1]["next_step"])
            for i, s in enumerate(steps[:-1]):
                self.assertEqual((s["step"], s["next_step"], s["stop"]), (i, i+1, "return"))
                self.assertEqual(s["post"], steps[i+1]["before"])
            if row["fault"]:
                self.assertEqual(len(steps), 1)
                self.assertEqual(steps[0]["inserted"], [])
        for n in ("25", "26"):
            s, = self.cases[n+".no_prior"]["contacts"]
            self.assertEqual(s["stop"], "_rand")
            self.assertIsNone(s["section"])

    def test_four_routes_keep_first_item_and_replace_the_second_slot_twice(self):
        for a in (23, 24):
            for b, ids in ((25, [2499, 2502, 2504]), (26, [2500, 2501, 2503])):
                r = self.cases[f"{a}-{b}"]
                steps = r["contacts"]
                self.assertEqual(len(steps), 5)
                self.assertTrue(all(s["post"][0][0] == [5, 2414] for s in steps))
                self.assertEqual(steps[1]["removed"], [])
                self.assertEqual(steps[1]["phase"], 3 if a == 23 else 2)
                self.assertEqual(steps[3]["writes"], [["take", -1]])
                self.assertEqual(steps[3]["post"][1:3], [[b], [a]])
                self.assertEqual(steps[4]["previous_visit"], 2)
                self.assertEqual(steps[4]["opening"]["differences"], ["slots", "end", "level"])
                self.assertEqual(steps[1]["opening"]["differences"], ["level"])
                self.assertEqual([(v["slot"], v["item"], v["origin"], v["removed_at"], v["replaced_by"])
                                  for v in r["instances"]],
                                 [(5, 2414, 0, None, None), (6, ids[0], 2, 3, ids[1]),
                                  (6, ids[1], 3, 4, ids[2]), (6, ids[2], 4, None, None)])
        item = self.items[2414]
        self.assertEqual([item[k] for k in ("initial", "inserted", "removed_total", "retained")], [24, 4, 0, 28])

    def test_full_bag_abandonment_and_failure_differ_on_the_same_selection(self):
        for n, material in ((25, 2499), (26, 2500)):
            full, abandon, factory, insert = [self.cases[f"{n}.{tag}"]["contacts"][0]
                                             for tag in ("full", "abandon", "0_factory", "0_insert")]
            for s in (full, abandon, factory, insert):
                self.assertEqual(s["selected"], [8, 1 if n == 25 else 2])
                self.assertEqual(s["grant_terms"], [[material, 1]])
            self.assertEqual(full["before"], full["post"])
            self.assertEqual(abandon["writes"], [["clear", n], ["field17", 19]])
            self.assertEqual([s["requested"] for s in (full, abandon, factory, insert)],
                             [[], [], [material], [material]])
            self.assertEqual(self.items[material]["selected_without_request"], 2)
            self.assertEqual(self.cases[f"{n}.no_2414"]["contacts"][0]["inserted"], [[5, material]])

    def test_four_final_reward_failures_consume_preloads_and_write_end(self):
        for n, item in ((25, 2502), (26, 2501)):
            for fault in ("factory", "insert"):
                s, = self.cases[f"{n}.2_{fault}"]["contacts"]
                self.assertEqual(s["removed"], [[6, item, -1]])
                self.assertEqual(s["inserted"], [])
                self.assertEqual(s["post"][0], [[5, 2414]])
                self.assertIn(n, s["post"][2])

    def test_one_trace_hides_three_different_debit_histories(self):
        steps = [self.cases[k]["contacts"][-1] for k in ("items1-2767", "items1-2768", "via_aux")]
        self.assertEqual(len({s["trace"] for s in steps}), 1)
        self.assertEqual([s["removed"] for s in steps], [[[5, 2767, -1]], [[5, 2768, -1]], [[5, 2768, 0]]])
        for s in steps:
            self.assertEqual(s["post"], self.cases["from39"]["contacts"][2]["before"])
            self.assertIsNone(s["next_step"])
            self.assertEqual(s["opening"]["index"], 40)

    def test_both_terms_declared_does_not_prove_both_were_removed(self):
        for item, total in ((2767, 4), (2768, 5)):
            self.assertEqual(self.items[item]["contacts_declaring_debit"], 9)
            self.assertEqual(self.items[item]["removed_total"], total)
        self.assertEqual(self.items[2767]["inserted"], 0)
        self.assertEqual(self.items[2768]["inserted"], 1)
        both, = self.cases["items2-2767"]["contacts"]
        self.assertEqual(both["removed"], [[5, 2767, -1], [6, 2768, -1]])
        self.assertEqual(both["opening"]["index"], 39)
        for n in (39, 40, 42):
            ask, exchange, end = self.cases[f"from{n}"]["contacts"]
            self.assertEqual(ask["post"][1:3], [[46], [4, n]])
            self.assertEqual(exchange["debit_terms"], [[2767, None], [2768, None]])
            self.assertEqual(exchange["removed"], [])
            self.assertEqual(exchange["inserted"], [[5, 2769]])
            self.assertEqual(end["removed"], [[5, 2769, 1]])
            self.assertEqual(end["inserted"], [[5, 2770]])
            self.assertEqual(end["post"][4], 21)

    def test_failed_exchange_cannot_borrow_the_empty_bag_or_final_reward(self):
        for fault in ("factory", "insert"):
            swap, = self.cases["swap_"+fault]["contacts"]
            end, = self.cases["end_"+fault]["contacts"]
            self.assertEqual(swap["post"], self.cases["from39"]["contacts"][1]["before"])
            self.assertEqual(end["post"], [[], [], [4, 39, 46], 65, 21])
            self.assertEqual(end["removed"], [[5, 2769, -1]])
            self.assertFalse(end["inserted"])
        self.assertEqual(self.items[2770]["failed"], 2)

    def test_comparisons_do_not_promote_opening_status(self):
        expected = {7: 4, 8: 2, 9: 4, 10: 2, 38: 5, 39: 3, 40: 6}
        refs = [s["opening"] for r in self.cases.values() for s in r["contacts"] if "opening" in s]
        self.assertEqual(Counter(r["index"] for r in refs), expected)
        prior = audit.history.windows.report()
        self.assertEqual(prior["summary"]["outcomes"]["opening_only"], 72)
        for i, count in expected.items():
            self.assertEqual(prior["entries"][i]["witnesses"], [])
            self.assertEqual(audit.report(opening=i)["summary"]["samples"], count)

    def test_same_digest_does_not_authorize_a_foreign_position_or_origin(self):
        prior = self.history["via_aux"]["steps"][1]
        other = self.history["items1-2768"]
        with self.assertRaises(ValueError):
            audit._owned(other, prior, 0)
        with self.assertRaises(ValueError):
            audit._transfer({5: dict(slot=5, item=2768, origin=-1)}, [], prior, None)
        with self.assertRaises(ValueError):
            audit._transfer({5: dict(slot=5, item=2768, origin=False)}, [], prior, None)
        with self.assertRaises(ValueError):
            audit._transfer({5: dict(slot=5, item=2767, origin=0)}, [], prior, None)

    def test_undocumented_phase_or_lost_insertion_does_not_pass(self):
        s = self.history["from39"]["steps"][1]
        row = audit._position(audit.history.split.load_report(), s)
        for changes in ([], [[True, [["create"], ["insert"]]]], [[2, [["insert"], ["create"]]]]):
            with self.assertRaises(ValueError):
                audit._operations(s, dict(row, changes=changes), None)
        with self.assertRaises(ValueError):
            audit._transfer({}, [], dict(s, inserted=[]), None)

    def test_comparison_rejects_same_hash_with_foreign_input(self):
        opening = audit.variants.report(index=40)["entries"][0]
        contact = self.cases["via_aux"]["contacts"][1]
        c, = [x for x in opening["positions"] if x["position"] == contact["position"]]
        altered = deepcopy(c)
        altered["before"][0] = [[5, 2767]]
        with self.assertRaises(ValueError):
            audit._match(opening, altered, contact)

    def test_item_union_and_detached_results(self):
        combined = audit.report(items=[2414, 2499, 2500, 2501, 2502, 2414])
        self.assertEqual(len(combined["items"]), 5)
        self.assertEqual(combined["summary"]["samples"], 30)
        self.assertEqual(combined["summary"]["contacts"], 46)
        self.assertEqual(len({r["case"] for r in combined["samples"]}), 30)
        self.assertEqual(combined["sha256"], audit.digest(combined["samples"]))
        self.assertEqual(combined["scope_sha256"], self.doc["sha256"])
        only = audit.report(case="via_aux")
        only["samples"][0]["instances"].clear()
        self.assertEqual(audit.report(case="via_aux")["samples"][0], self.cases["via_aux"])
        for args in (dict(items=[]), dict(items=[True]), dict(items=[2767.0]), dict(opening=8.0),
                     dict(case="missing"), dict(opening=41), dict(case="via_aux", items=[2768])):
            with self.assertRaises(ValueError):
                audit.report(**args)


if __name__ == "__main__":
    unittest.main()
