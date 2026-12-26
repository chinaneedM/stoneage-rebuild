from copy import deepcopy
import unittest

from tools import stoneage_quest_request_debit_comparison as audit


class DebitComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = audit.report()
        cls.routes = audit.split.load_report()["observations"]
        cls.table = audit.operands.by_section()
        cls.boundary = audit.carried._load(audit.carried.NAME, audit.carried.BLOB)["trials"]["64"]["boundary"]

    def test_eleven_observations_include_the_conflict_but_do_not_store_it(self):
        rows = self.out["requests"]
        self.assertEqual(len(rows), 11)
        self.assertEqual(sum(r["number"] == -1 for r in rows), 7)
        self.assertEqual([r["number"] for r in rows if r["overlap"]], [38])
        self.assertEqual(sum(r["form"] == "explicit" for r in rows), 5)
        for r in rows:
            self.assertEqual(r["cleared"], [] if r["form"] == "explicit" else [5])
        self.assertFalse(any(self.out["limits"].values()))

    def test_keep_occupied_positions_when_the_new_item_reuses_a_slot(self):
        rows = [r for r in self.out["requests"] if r["number"] == -1 and r["cleared"]]
        self.assertEqual([r["before_slots"] for r in rows], [[[5, 2500]], [[5, 2499]]])
        self.assertEqual([r["after_slots"] for r in rows], [[[5, 2501]], [[5, 2502]]])

    def test_mixed_line_and_missing_service_result_are_not_equivalent(self):
        a, b = self.out["mixed"]
        self.assertEqual((a["number"], a["cleared_with_both"]), (27, [6]))
        self.assertEqual(a["cleared_with_first_only"], [])
        self.assertEqual(b["number"], 64)
        self.assertFalse(b["debit_observed"])
        with self.assertRaises(ValueError):
            audit._mixed(self.table, self.routes, dict(self.boundary, post=self.boundary["before"]))
        docs = audit.carried._load(audit.carried.NAME, audit.carried.BLOB)
        for tag in ("63", "44-0", "44-14"):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                audit._mixed(self.table, self.routes, docs["trials"][tag]["boundary"])
        routes = deepcopy(self.routes)
        routes["exchange_both"][1]["cleared"] = [5]
        with self.assertRaises(ValueError):
            audit._mixed(self.table, routes, self.boundary)

    def test_opening_only_and_timed_observations(self):
        opens = self.out["message_openings"]
        self.assertEqual((opens["sections"], opens["trials"]), (57, 95))
        self.assertIn(["primary", "omitted", "skipped", 48], opens["outcomes"])
        self.assertIn(["primary", "omitted", "removed", 3], opens["outcomes"])
        self.assertEqual(self.out["timed"], dict(sections=9, returned_credits=27, input_slots_cleared=0))

    def test_missing_awards_and_different_inputs_remain_separate(self):
        cases = self.out["selected_cases"]
        self.assertEqual((cases["event4_quantity"], cases["event28_retained"]), (15, 5))
        self.assertEqual(cases["event53_inserted_histogram"], {"0": 6, "1": 5, "2": 4, "3": 23})
        self.assertEqual(cases["event53_by_input"], {"fixed": [2, 3, 2, 17], "drift": [2, 0, 0, 6],
                                                    "injected": [2, 2, 2, 0]})
        self.assertEqual(cases["event46_controls"]["items2-2767"], [5, 6])
        routes = deepcopy(self.routes)
        routes["from39"][1]["cleared"] = [5]
        with self.assertRaises(ValueError):
            audit._exceptions(self.table, routes)

    def test_interchanged_actor_material_is_rejected(self):
        routes = deepcopy(self.routes)
        routes["initial"][0]["post"][0][0][1] = 2487
        with self.assertRaises(ValueError):
            audit._requests(self.table, routes)

    def test_timed_openings_are_bound_to_the_prior_gap(self):
        row = self.out["accepts"]
        self.assertEqual((row["sections"], row["baseline_openings"], row["later_timed"]), (374, 362, 9))
        self.assertEqual(row["opening_evidence"], 371)
        self.assertEqual(len(row["unresolved_openings"]), 3)
