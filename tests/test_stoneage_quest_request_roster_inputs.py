from copy import deepcopy
import unittest

from tools import stoneage_quest_request_roster_inputs as audit


class RosterInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = audit.report()

    def setUp(self):
        self.data = deepcopy(self.ref)
        self.rows = self.data["entries"]
        self.cases = {(r["number"], r["carried"]["position"][-1]): r
                      for r in self.rows if "carried" in r}

    def reject_rehashed(self):
        self.data.pop("sha256")
        self.data["sha256"] = audit.digest(self.data)
        with self.assertRaises(ValueError):
            audit.verify(self.data)

    def test_union_and_original_boundaries(self):
        summary = self.data["summary"]
        self.assertEqual(summary["inputs_by_number"], {"15": 7, "16": 7, "35": 7})
        self.assertEqual(summary["coverage"], dict(shared=4, decline_only=2, carried_only=15))
        self.assertEqual((summary["independent_declines"], summary["carried_stops"],
                          summary["ordered_inputs"], len(self.rows)), (6, 19, 21, 21))
        self.assertEqual(summary["team_check_scope"], dict(decision_groups=12, other_decision_groups=9,
                         matched_controls=19, other_controls=94, switch_controls=90))
        self.assertEqual((summary["verified_transfers"], summary["service_returns"]), (0, 0))
        self.assertFalse(any(self.data["limits"].values()))
        self.assertEqual(len({audit.serialize([r["script"], r["ordinal"], r["group"], r["section"],
                                               r["before"], r["roster"]]) for r in self.rows}), 21)
        self.assertFalse(any("post" in r or "index" in r for r in self.rows))
        self.assertEqual(self.data["sha256"], audit.digest({k: v for k, v in self.data.items() if k != "sha256"}))
        self.assertEqual(audit.verify(self.data), self.ref)

    def test_ordered_intersection_and_baselines(self):
        self.assertEqual({case: r["decline"]["position"][-1] for case, r in self.cases.items()
                          if "decline" in r}, {(15, "order_0"): "above", (16, "order_0"): "above",
                                               (35, "order_0"): "both", (35, "order_1"): "reverse"})
        self.assertEqual({case: r["decision"]["position"] for case, r in self.cases.items()
                          if "decision" in r}, {(15, "order_0"): ["trials", 52],
                                               (16, "order_0"): ["trials", 53],
                                               (35, "order_0"): ["trials", 60]})
        for (n, tag), row in self.cases.items():
            check = row["carried"]["final_control"]
            first = self.cases[n, "order_0"]
            self.assertEqual(check["initial_roster"], first["roster"])
            self.assertEqual(check["decision_position"], first["decision"]["position"])
            self.assertEqual(check["position"][1], {15: 3, 16: 4, 35: 9}[n])
            self.assertEqual(check["same_initial_roster"], tag == "order_0")
            self.assertEqual(row["carried"]["stop"], audit.checks.TRANSFER)
        self.assertEqual(self.data["summary"]["different_initial_rosters"], 16)

    def test_fifth_names_do_not_match_the_ordered_input(self):
        only = {r["number"]: r for r in self.rows if r["coverage"] == "decline_only"}
        self.assertEqual(set(only), {15, 16})
        for n in only:
            earlier, carried = only[n], self.cases[n, "fifth"]
            self.assertEqual(earlier["decline"]["position"][-1], "fifth")
            self.assertNotIn("decline", carried)
            self.assertEqual(earlier["before"], carried["before"])
            self.assertEqual(earlier["roster"][-1], carried["roster"][-1])
            self.assertNotEqual(earlier["roster"][:4], carried["roster"][:4])
        self.cases[15, "fifth"]["decline"] = only[15]["decline"]
        self.reject_rehashed()

    def test_duplicate_trace_in_a_different_experiment(self):
        controls = {k: r["carried"]["final_control"] for k, r in self.cases.items()}
        matches = {k: c["switch_scan_matches"] for k, c in controls.items() if c["switch_scan_matches"]}
        self.assertEqual(matches, {(n, tag): [["observations", i, 2] for i in (12, 22, 32)]
                                   for n in (15, 35) for tag in ("order_0", "duplicate")})
        self.assertEqual(len({v["trace"] for v in controls.values()}), 11)
        self.assertEqual(len({controls[k]["trace"] for k in matches}), 1)
        controls[15, "order_0"]["position"] = matches[15, "order_0"][0]
        self.reject_rehashed()

    def test_sibling_group_is_excluded_even_with_active_35(self):
        excluded = self.data["excluded_regional"]
        self.assertEqual([e["selected"] for e in excluded], [[2, 1], [2, 1]])
        self.assertEqual({tuple(e["position"]) for e in excluded},
                         {("observations", "offers35", "223", t) for t in ("both", "reverse")})
        self.cases[35, "order_1"]["decline"]["position"] = excluded[1]["position"]
        self.reject_rehashed()

    def test_cannot_collapse_reversed_members(self):
        pair = self.cases[35, "order_1"]
        self.assertEqual(pair["roster"][::-1], self.cases[35, "order_0"]["roster"])
        pair["roster"].reverse()
        self.reject_rehashed()

    def test_missing_supplied_item_is_not_the_same_actor(self):
        self.cases[35, "both"]["before"][0].clear()
        self.reject_rehashed()

    def test_strict_selection_type(self):
        self.cases[16, "order_0"]["group"] = True
        self.reject_rehashed()

    def test_cannot_substitute_the_carried_team_for_a_control(self):
        row = self.cases[16, "fifth"]
        row["carried"]["final_control"].update(initial_roster=row["roster"], same_initial_roster=True)
        self.reject_rehashed()

    def test_no_transfer_or_successor_from_a_guard(self):
        self.cases[15, "order_0"]["carried"]["post"] = []
        self.data["limits"]["team_transfer"] = True
        self.reject_rehashed()
        self.assertEqual(audit.report(), self.ref)
