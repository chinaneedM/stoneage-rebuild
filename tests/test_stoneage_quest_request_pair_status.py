import json
import unittest

from tools import stoneage_quest_request_pair_status as status


class PairStatus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = status.report()

    def setUp(self):
        self.data = json.loads(status._sources())

    def rejects(self):
        with self.assertRaises(ValueError):
            status._join(self.data)

    def test_each_pair_once_and_no_service_returns(self):
        out = self.report
        self.assertEqual(out["denominator"], 28)
        self.assertEqual(out["classes"], {
            "same_sequence": [1, 3, 5, 8, 9, 18, 19, 23, 24, 25, 26, 32, 33, 34, 41, 42],
            "materials_preloaded": [13, 39, 40, 65],
            "service_stops": [15, 16, 35, 44, 45, 63, 64],
            "flag_conflict": [38]})
        self.assertEqual(out["stopped_inputs"], {
            "_NPC_EventDelPet": 19, "_NPC_EventAddPet": 4, "_NPC_EventWarpNpc": 1})
        self.assertFalse(any(out["limits"].values()))
        original = json.loads(status.pairs._reference())["pairs"]
        self.assertEqual([{k: r[k] for k in original[0]} for r in out["entries"]],
                         sorted(original, key=lambda r: r["number"]))
        self.assertEqual(len({r["number"] for r in out["entries"]}), 28)

    def test_supplied_inputs_cannot_be_promoted(self):
        group = self.data["recovery"]
        group["witnesses"]["13"] = group["supplied"]["profiles"].pop("13")
        self.rejects()

    def test_materials_are_not_obtained_in_the_trace(self):
        self.data["recovery"]["supplied"]["materials_earned"] = True
        self.rejects()

    def test_equal_team_results_have_distinct_owners(self):
        cases = {(r["number"], r["case"]): r for r in self.data["teams"]}
        a, b = cases[15, "order_0"], cases[35, "order_0"]
        self.assertEqual(a["trace_sha256"], b["trace_sha256"])
        a["section"] = b["section"]
        self.rejects()

    def test_team_input_cannot_be_counted_twice(self):
        self.data["teams"][1] = self.data["teams"][0]
        self.rejects()

    def test_reject_substituted_initial_team_even_when_the_same_member_matches(self):
        owners = {r["number"]: r for r in self.data["held"]}
        for n in (15, 16, 35):
            rows = [r for r in self.data["teams"] if r["number"] == n]
            target = next(r for r in rows if r["case"] == "fifth")
            target["initial"] = status.teams.CASES[n][3]
            with self.subTest(number=n), self.assertRaisesRegex(ValueError, "carried roster or actor"):
                status._team_trials(owners[n], rows)

    def test_preserving_active_35_does_not_authorize_a_missing_material(self):
        owner, = (r for r in self.data["held"] if r["number"] == 35)
        rows = [r for r in self.data["teams"] if r["number"] == 35]
        rows[0]["before"][0] = []
        with self.assertRaisesRegex(ValueError, "carried roster or actor"):
            status._team_trials(owner, rows)

    def test_no_merging_the_two_bag_sizes(self):
        del self.data["services"]["44-14"]
        self.rejects()

    def test_activity_cannot_skip_the_conflict(self):
        row, = (r for r in self.data["held"] if r["number"] == 38)
        row["rejected"][1] = [38]
        self.rejects()

    def test_operations_before_warp_do_not_establish_a_result(self):
        edge = self.data["services"]["45"]["boundary"]
        self.assertEqual(edge["calls"][-1], ["finish", 45])
        edge["post"] = edge["before"]
        self.rejects()

    def test_changed_intermediate_selection_is_rejected(self):
        self.data["services"]["63"]["boundary"]["selected"][2][1] = True
        self.rejects()
