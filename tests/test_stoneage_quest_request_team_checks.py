from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_team_checks as team


class TeamChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixed, cls.switches = team._source()
        with patch.object(team, "_source", return_value=(cls.fixed,cls.switches)), \
             patch.object(team, "sources", side_effect=AssertionError("private access")):
            cls.doc, cls.entries = team.collect()
        cls.obs = cls.doc["observations"]

    def test_unique_roster_inputs_and_no_transfers(self):
        self.assertEqual(self.doc["summary"],dict(decision_groups=12,switch_groups=30,ordered_confirmations=113,
            switch_confirmations=90, transfer_stops=191, empty_returns=12,
            inspected_counts={"0":12,"1":112,"2":35,"3":20,"4":12,"5":12},
            positive_checks=191, negative_checks=159, changed_selection=60,
            changed_since_decision=60, endpoint_combinations=173, observed_transfers=0, writable=0))
        self.assertEqual(len({tuple(r[k] for k in (*team.ORIGIN,"case")) for r in self.entries}),203)
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertNotIn(team.TRANSFER,team._Check.native_functions)

    def test_permutations_do_not_change_the_final_group(self):
        ordered = [r for r in self.entries if r["case"].startswith("order_")]
        self.assertEqual(len(ordered),61)
        self.assertEqual(Counter(len(r["initial"]) for r in ordered),{1:7,2:6,4:48})
        for row in ordered:
            self.assertCountEqual(row["initial"],row["final"])
            self.assertEqual(row["selected"],[row["ordinal"],row["group"]])
            self.assertEqual(row["final"][row["inspected"][-1]],row["initial"][0])
            self.assertEqual(row["results"],[0]*(len(row["inspected"])-1)+[1])

    def test_last_slot_and_duplicate(self):
        fifth = [r for r in self.entries if r["case"] == "fifth"]
        duplicate = [r for r in self.entries if r["case"] == "duplicate"]
        self.assertEqual((len(fifth),len(duplicate)),(12,12))
        for row in fifth:
            self.assertEqual(row["inspected"],[0,1,2,3,4])
            self.assertEqual(row["final"][4],row["initial"][0])
        for row in duplicate:
            self.assertEqual(row["inspected"],[0])
            self.assertEqual(row["final"][-1],row["initial"][0])
        self.assertTrue(all(r["stop"] == team.TRANSFER for r in fifth+duplicate))

    def test_reduced_teams_and_empty_returns(self):
        changed = [r for r in self.entries if r["case"].startswith("confirm")]
        self.assertEqual(len(changed),90)
        for row in changed:
            if row["case"] == "confirm_restored":
                self.assertEqual(row["initial"],row["final"])
                self.assertEqual(row["selected"],[row["ordinal"],row["group"]])
            else:
                self.assertEqual(row["initial"][:-1],row["final"])
                self.assertNotEqual(row["selected"],[row["ordinal"],row["group"]])
            if row["final"]:
                self.assertEqual((row["inspected"],row["stop"]),([0],team.TRANSFER))
            else:
                self.assertEqual((row["inspected"],row["selected"][0],row["stop"]),([],9,"return"))

    def test_intermediate_inputs_distinguish_identical_endpoint_pairs(self):
        origins = {tuple(r[k] for k in team.ORIGIN) for r in self.entries if r["case"]=="confirm_early"}
        self.assertEqual(len(origins),30)
        for origin in origins:
            siblings = {r["case"]:r for r in self.entries if tuple(r[k] for k in team.ORIGIN)==origin}
            early, late, restored = (siblings["confirm_"+name] for name in ("early","late","restored"))
            for key in ("initial","final","before","selected"):
                self.assertEqual(early[key],late[key])
            self.assertNotEqual(early["decision"],late["decision"])
            self.assertEqual(early["decision"],restored["decision"])
            self.assertEqual(early["decision_selected"],early["selected"])
            self.assertEqual(late["decision_selected"],restored["selected"])
            self.assertNotEqual(restored["decision_selected"],restored["selected"])

    def test_reject_changed_order_response_and_transfer_claim(self):
        for field,value in ((0,[]),(1,{}),(2,"return"),(3,[]),(4,[1]),(5,[0]),(6,[[0,53]])):
            changed = deepcopy(self.obs)
            changed[0][-3][field] = value
            with self.assertRaises(ValueError):
                team._join(self.fixed,self.switches,changed)

    def test_reject_truncated_extra_or_rearranged_controls(self):
        for changed in (self.obs[:-1],self.obs+self.obs[:1],
                        [self.obs[0][:-1],*self.obs[1:]], [self.obs[0][::-1],*self.obs[1:]]):
            with self.assertRaises(ValueError):
                team._join(self.fixed,self.switches,changed)

    def test_different_code_reads_one_field_before_moving_on(self):
        for ref, group in zip(self.fixed,self.obs[:12],strict=True):
            for (mode,units),trace in zip(team._orders(ref["roster"]),group,strict=True):
                if mode in ("field67","lower","both"):
                    continue
                missed = len(trace[4])-1
                self.assertEqual(trace[6],[[j,53] for j in range(missed)]+
                                 [[missed,53],[missed,67],[missed,8]])
                self.assertEqual(trace[5],list(range(missed+1)))

    def test_equal_code_checks_opaque_field_before_level(self):
        expected = {"field67": [[0,53],[0,67]],
                    "lower": [[0,53],[0,67],[0,8]],
                    "both": [[0,53],[0,67],[1,53],[1,67],[1,8]]}
        counts = Counter()
        for ref, group in zip(self.fixed,self.obs[:12],strict=True):
            for (mode,units),trace in zip(team._orders(ref["roster"]),group,strict=True):
                if mode not in expected:
                    continue
                counts[mode] += 1
                matched = 2 if mode == "both" else 1
                self.assertEqual(units[matched:],ref["roster"])
                self.assertEqual(trace[4],[0]*matched+[1])
                self.assertEqual(trace[5],{"field67":[0,2],"lower":[0,3],"both":[0,2,5]}[mode])
                self.assertEqual(trace[6],expected[mode]+[[matched,k] for k in (53,67,8)])
        self.assertEqual(counts,{"field67":12,"lower":8,"both":8})


if __name__ == "__main__":
    unittest.main()
