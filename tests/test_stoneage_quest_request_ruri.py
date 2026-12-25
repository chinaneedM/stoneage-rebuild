from copy import deepcopy
import unittest

from tools import stoneage_quest_request_fullbag_lab as fullbag
from tools import stoneage_quest_request_ruri as ruri


class RuriTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ruri.load_report()
        cls.obs = cls.data["observations"]
        cls.rows = cls.obs["controls"]

    def test_sites_are_references_not_walks(self):
        self.assertEqual([s[:5] for s in self.data["sources"]["sections"]],
                         [[2, 1, 3413, 16, 18], [3, 1, 200, 158, 1005], [1, 0, 21015, 10, 8]])
        self.assertTrue(all(s[5] != s[6] for s in self.data["sources"]["sections"]))
        self.assertFalse(any(self.data["limits"].values()))
        self.assertEqual((self.data["balance"], len(self.rows)), (99, 24))

    def test_active_four_and_kept_full_bag_are_not_completion(self):
        start = fullbag._windows()[-1].leg.before
        self.assertEqual(start, ruri.Start((2417,) * 15, (4,)))
        self.assertEqual(self.rows["retained_4"]["post"], ruri._post(start))
        for tag in ("without_4", "active_4", "retained_4"):
            row = self.rows[tag]
            self.assertEqual(row["selected"], [[3, 1], None])
            self.assertFalse(row["changes"] or row["inserted"] or row["requested"])

    def test_independent_end4_lower_boundary_capacity_and_refill(self):
        self.assertEqual(self.data["start"]["end"], [4])
        accepted, = self.obs["route"]
        self.assertEqual(accepted["replies"], [4, 32, 32, 32, 1])
        self.assertEqual(accepted["post"], [[[5, 2699]], [39], [4], 1, 20])
        self.assertEqual(self.rows["level_0"]["selected"], [[-1, -1]])
        self.assertEqual(self.rows["level_2"]["post"][3], 2)
        self.assertEqual(self.rows["occupied_14"]["inserted"], [19])
        self.assertEqual(self.rows["occupied_15"]["post"][1], [])
        for key in ("refill", "repeat_2"):
            self.assertEqual(self.rows[key]["post"], accepted["post"])

    def test_never_publish_or_invent_a_service_return(self):
        controls = self.obs["service_controls"]
        self.assertEqual(set(controls), {"factory", "insert", "last", "full"})
        for row, slots in ((self.obs["boundary"], [6]), (controls["last"], [19]),
                           (controls["factory"], []), (controls["insert"], [])):
            self.assertEqual(row["stop"], "_NPC_EventWarpNpc")
            self.assertEqual((row["requested"], row["inserted"]), ([2698], slots))
            self.assertNotIn("post", row)
        self.assertEqual(controls["full"]["next_header"], [0, 1, 231])
        self.assertEqual(controls["full"]["calls"], [])

    def test_separate_final_requires_both_items_and_active_marker(self):
        self.assertEqual(self.data["independent_input"]["ids"], [2699, 2698])
        row = self.obs["independent"]
        self.assertEqual((row["cleared"], row["inserted"]), ([6, 5], [5]))
        self.assertEqual(row["post"], [[[5, 2701]], [], [4, 39], 1, 21])
        self.assertEqual(self.rows["full_final"]["inserted"], [18])
        for key in ("missing_2698", "missing_2699", "without_39", "low_final",
                    "completed_1", "completed_2", "completed_3"):
            self.assertFalse(self.rows[key]["changes"])

    def test_reward_failure_preserves_the_observed_incomplete_outcome(self):
        for fault in ("factory", "insert"):
            self.assertEqual(self.rows["2_" + fault]["post"], [[], [], [4], 1, 20])
            final = self.rows["1_" + fault]
            self.assertEqual((final["cleared"], final["requested"], final["inserted"]), ([6, 5], [2701], []))
            self.assertEqual(final["post"], [[], [], [4, 39], 1, 21])

    def test_rejects_automatic_handoff_success_or_travel(self):
        for change in ("join", "return", "state", "travel"):
            altered = deepcopy(self.data)
            obs = altered["observations"]
            if change == "join":
                obs["route"].append(obs["independent"])
            elif change == "return":
                obs["boundary"]["stop"] = "return"
            elif change == "state":
                obs["boundary"]["post"] = ruri._post(ruri.STATES[2])
            else:
                altered["limits"]["reached_21015"] = True
            with self.assertRaises(ValueError):
                ruri.verify(altered)


if __name__ == "__main__":
    unittest.main()
