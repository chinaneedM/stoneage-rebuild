"""Provenance checks on independent, already recorded numeric observations."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_material_history as audit


class MaterialHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.h = {h["case"]: h for h in cls.doc["histories"]}
        cls.c = {r["id"]: r for r in cls.doc["comparisons"]}

    def steps(self, case):
        return self.h[case]["steps"]

    def test_all_contacts_and_last_visible_balance(self):
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["summary"], dict(
            histories=60, contacts=95, stops={"return": 90, "_rand": 4, "_NPC_RandItemGet": 1},
            matching_states=dict(adjacent=35, self=25, nonadjacent=2, other_sample=115),
            requests=55, inserted=39, failed_requests=16, removed_input=21, removed_earlier=15,
            reused_slots=19, revisits=5, independent=dict(single=9, credit=6, flag=53, opening=17)))
        count = sum(len(h["initial"][0]) for h in self.h.values())
        last = []
        for h in self.h.values():
            steps = h["steps"]
            visible = [r for r in steps if "post" in r]
            last.extend(visible[-1]["held"])
            for n, row in enumerate(steps):
                self.assertEqual(row["before"], steps[n-1]["post"] if n else h["initial"])
                if n:
                    self.assertEqual(steps[n-1]["stop"], "return")
                for slot, item, source in row.get("removed", []):
                    self.assertLess(source, n)
                    self.assertIn([slot, item], h["initial"][0] if source == -1 else steps[source]["inserted"])
        self.assertEqual((count, len(last), sum(x[-1] == -1 for x in last)), (82, 85, 61))

    def test_positions_and_digests_resolve_in_pinned_sources(self):
        sources = {m.NAME: m.load_report() for m in (audit.split, audit.garuna, audit.credits, audit.unnumbered)}
        sources[audit.flags.NAME] = audit.flags.collect()
        sources[audit.windows.openings.NAME] = audit.windows.openings.collect()
        self.assertEqual(sources.keys(), self.doc["sources"].keys())
        records = [(h["source"], row) for h in self.h.values() for row in h["steps"]]
        records.extend((c["source"], c) for c in self.c.values())
        for name, row in records:
            data = sources[name]
            for k in row["position"]:
                data = data[k]
            if name == audit.windows.openings.NAME:
                self.assertEqual([row["selected"], row["header"]], data[:2])
                self.assertNotIn("post", row)
            else:
                self.assertEqual(audit.digest(data), row["trace"])

    def test_exact_matches_do_not_skip_two_unchanged_steps(self):
        matches = self.doc["matches"]
        self.assertEqual(matches["nonadjacent"], [["initial", 4, "initial", 6], ["later", 0, "later", 2]])
        self.assertEqual(matches["adjacent"], [[k, n, k, n+1] for k, h in self.h.items()
                                               for n in range(len(h["steps"])-1)])
        self.assertEqual(sum(self.steps(k)[i]["stop"] == "_rand" for k, i, _, _ in matches["other_sample"]), 11)
        service = self.steps("initial")[-1]
        self.assertEqual((service["stop"], service["previous_visit"]), ("_NPC_RandItemGet", 3))
        self.assertTrue({"held", "inserted", "selected", "post", "equal_inputs"}.isdisjoint(service))
        self.assertEqual(self.steps("initial")[4]["removed"], [[5, 2487, 2]])
        self.assertEqual(self.steps("later")[2]["removed"], [[5, 2488, 0]])

    def test_same_item_different_flag_and_silent_reassertion(self):
        early, late = (self.c[f"flag:{i}"] for i in (59, 62))
        self.assertEqual((early["script"], early["target"]), (late["script"], late["target"]))
        self.assertEqual(early["before"], [[[5, 2488]], [21], [20], 1, 20])
        self.assertEqual(late["before"], [[[5, 2488]], [21], [20, 22], 1, 20])
        self.assertEqual((early["selected"], early["header"], early["effect"]), ([1, 1], [0, 12, 235], "redirect"))
        self.assertEqual((late["selected"], late["header"], late["effect"]), ([3, 1], None, "reasserted"))
        self.assertEqual(self.steps("later")[0]["equal_inputs"], ["flag:62", "opening:30"])
        self.assertEqual(self.c["flag:56"]["effect"], "reasserted")
        for row in (late, self.c["flag:56"]):
            self.assertEqual(row["before"], row["post"])
            self.assertNotIn("replies", row)

    def test_identical_exchange_row_different_origins_and_inputs(self):
        acquired, supplied = self.steps("via_aux")[1], self.steps("items1-2768")[0]
        self.assertEqual(acquired["before"], supplied["before"])
        self.assertEqual(acquired["trace"], supplied["trace"])
        self.assertEqual(acquired["removed"], [[5, 2768, 0]])
        self.assertEqual(supplied["removed"], [[5, 2768, -1]])
        for number in (39, 40, 42):
            _, swap, final = self.steps(f"from{number}")
            self.assertEqual((swap["before"][0], swap["removed"], swap["held"]), ([], [], [[5, 2769, 1]]))
            self.assertEqual(final["removed"], [[5, 2769, 1]])
        self.assertEqual(self.steps("items1-2769")[0]["held"], [[5, 2769, -1]])

    def test_same_27_result_different_debit_and_no_2533_producer(self):
        one, both = (self.steps(k)[1] for k in ("exchange27", "exchange_both"))
        self.assertEqual(one["held"], both["held"])
        self.assertEqual(one["held"], [[5, 2534, -1], [6, 2535, 1]])
        self.assertEqual((one["removed"], both["removed"]), ([], [[6, 2536, -1]]))
        self.assertEqual([self.h[k]["sentinel"] for k in ("zero27", "request27")], [0, 1])
        for k in ("zero27", "request27"):
            self.assertEqual(self.steps(k)[1]["held"], [[5, 2536, 1]])
        for k in ("finish27", "finish_active"):
            self.assertEqual(self.steps(k)[0]["removed"], [[5, 2533, -1]])
        self.assertEqual(audit.report(item=2533)["summary"]["histories"], 2)
        self.assertEqual(self.c["flag:32"]["stop"], "_rand")
        self.assertEqual(self.c["single:giiru/event/giruev2_2#5"]["equal_inputs"], ["flag:37"])

    def test_route_slot_and_independent_controls(self):
        for a in (23, 24):
            for b, items in ((25, [2499, 2502, 2504]), (26, [2500, 2501, 2503])):
                steps = self.steps(f"{a}-{b}")
                self.assertEqual([r["held"][0] for r in steps], [[5, 2414, 0]] * 5)
                self.assertEqual([r["held"][1] for r in steps[2:]], [[6, i, n] for n, i in enumerate(items, 2)])
                self.assertEqual(steps[-1]["previous_visit"], 2)
                self.assertEqual(steps[-1]["equal_inputs"], [f"{b}.repeat_last", f"{b}.other_last"] if b-a == 2 else [])
                self.assertEqual(self.steps(f"{b}.repeat_last")[0]["held"][1], [6, items[-1], -1])
                self.assertEqual(self.steps(f"{b}.no_2414")[0]["held"], [[5, items[0], 0]])
                self.assertEqual(len(self.steps(f"{b}.full")[0]["held"]), 15)

    def test_independent_inputs_have_no_successor(self):
        for i, script, flag, opening in ((2, "garunaev4", 18, 7), (4, "garunaev1", 6, 9)):
            single = "single:giiru/event/" + script + "#3"
            self.assertEqual(self.c[f"credit:{i}"]["equal_inputs"], [single])
            self.assertEqual(self.c[single]["equal_inputs"], [f"flag:{flag}", f"opening:{opening}"])
            self.assertEqual(self.c[f"flag:{flag}"]["effect"], "reasserted")
            self.assertNotIn("replies", self.c[f"credit:{i}"])
            self.assertNotIn("post", self.c[f"opening:{opening}"])
        for i in range(7, 11):
            self.assertFalse(any(self.c[f"opening:{i}"]["before"] in (r["before"], r.get("post"))
                                 for h in self.h.values() for r in h["steps"]))

    def test_failure_can_remove_material_without_issuing_replacement(self):
        for h in self.h.values():
            if h["fault"]:
                row, = h["steps"]
                self.assertTrue(row["requested"])
                self.assertFalse(row["inserted"])
                self.assertTrue(all(n == -1 for _, _, n in row["held"]))
        for fault in ("factory", "insert"):
            self.assertEqual(self.steps("swap_"+fault)[0]["removed"], [[5, 2767, -1], [6, 2768, -1]])
            self.assertIn(46, self.steps("end_"+fault)[0]["post"][2])
            self.assertEqual(self.steps("end_"+fault)[0]["held"], [])

    def test_corruption_rejected_before_digest(self):
        doc = audit.split.load_report()["observations"]
        start = self.h["via_aux"]["initial"]
        row = doc["via_aux"][0]
        for k, v in (("inserted", [5.0]), ("inserted", [6]), ("cleared", [5]), ("requested", [True]),
                     ("post", [[[5, 2768.0]], [46], [4, 39], 65, 20])):
            with self.subTest(k=k), self.assertRaises(ValueError):
                audit._history(audit.split, "bad", start, [(audit.split.PATHS[12], [], {**row, k: v})])
        for stop in (doc["initial"][-1], doc["low27"][0]):
            contact = audit.split.PATHS[4], [], stop
            with self.assertRaisesRegex(ValueError, "continued after stop"):
                audit._history(audit.split, "bad", stop.get("post", start), [contact, contact])

    def test_item_balance_is_separate_from_the_matching_trials(self):
        sample = audit.report(item=2533)
        self.assertEqual(sample["summary"]["inserted"], 2)  # Two 2527 receipts.
        self.assertEqual(sample["item_balance"], dict(item=2533, initial=2, requested=0, inserted=0, failed=0,
                         removed_input=2, removed_earlier=0, last_visible=0))
        self.assertEqual(audit.report(item=2769)["item_balance"], dict(item=2769, initial=3, requested=9,
                         inserted=7, failed=2, removed_input=2, removed_earlier=3, last_visible=5))
        self.assertEqual(audit.report(item=2479)["item_balance"]["last_visible"], 28)
        only_comparison = audit.report(item=2393)
        self.assertTrue(only_comparison["comparisons"])
        self.assertEqual(only_comparison["histories"], [])
        self.assertEqual(only_comparison["item_balance"]["inserted"], 0)
        self.assertEqual(only_comparison["comparison_item"]["inserted"], 1)
        declared = audit.report(item=2883)
        self.assertEqual(declared["comparison_item"], dict(item=2883, inputs=1, credit_declarations=2,
                                                          requested=0, inserted=0))
        self.assertEqual([r["id"] for r in declared["comparisons"]], ["credit:6", "credit:7", "flag:24"])
        ids = {i for h in self.h.values() for _, i in h["initial"][0]}
        ids.update(i for h in self.h.values() for s in h["steps"] for i in s.get("requested", []))
        balances = [audit.report(item=i)["item_balance"] for i in ids]
        for key, total in (("initial", 82), ("requested", 55), ("inserted", 39), ("failed", 16),
                           ("removed_input", 21), ("removed_earlier", 15), ("last_visible", 85)):
            self.assertEqual(sum(b[key] for b in balances), total)

    def test_filtered_results_and_relabelled_provenance(self):
        sample = audit.report(case="later")
        self.assertEqual(sample["scope_sha256"], self.doc["sha256"])
        self.assertEqual(sample["summary"]["contacts"], 3)
        self.assertEqual(sample["summary"]["matching_states"]["nonadjacent"], 1)
        sample["histories"].clear()
        self.assertEqual(len(audit.report()["histories"]), 60)
        for args in (dict(item=True), dict(item=2769.0), dict(case="absent"), dict(case="later", item=2488)):
            with self.assertRaises(ValueError):
                audit.report(**args)
        histories = deepcopy(self.doc["histories"])
        histories[0]["steps"][1]["removed"][0][2] = -1
        with self.assertRaises(ValueError):
            audit._validate(histories, self.doc["comparisons"], self.doc["matches"])


if __name__ == "__main__":
    unittest.main()
