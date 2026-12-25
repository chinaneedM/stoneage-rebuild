from copy import deepcopy
import unittest

from tools import stoneage_quest_request_first as first


class FirstRequestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = first.load_report()
        cls.obs = cls.report["observations"]
        cls.controls = cls.obs["controls"]

    def test_fixed_references_and_six_page_intermediate_grant(self):
        self.assertEqual([s[:4] for s in self.report["sources"]["sites"]],
                         [[1, 3110, 16, 15], [2, 20105, 16, 20]])
        start, via, finish = self.obs["route"]
        self.assertEqual(start["post"], [[], [1], [], 1, 20])
        self.assertEqual(via["replies"], [32, 4, 32, 32, 32, 1])
        self.assertEqual(via["changes"], [[6, [["create"], ["insert"]]]])
        self.assertEqual(via["post"], [[[5, 2401]], [1], [], 1, 20])
        self.assertEqual(finish["post"], [[[5, 2427]], [], [1], 1, 20])
        self.assertTrue(all(r["decline"] for r in self.obs["route"]))
        self.assertEqual(self.report["balance"], 99)
        self.assertFalse(any(self.report["limits"].values()))

    def test_capacity_and_reuse_of_last_slot(self):
        _, via, finish = self.obs["loaded"]["14"]
        self.assertEqual((via["inserted"], finish["cleared"], finish["inserted"]), ([19], [19], [19]))
        start, blocked = self.obs["loaded"]["15"]
        self.assertEqual(blocked["post"], start["post"])
        self.assertEqual(blocked["post"][1], [1])
        self.assertEqual(blocked["headers"][-1], [1, 231])
        self.assertFalse(blocked["requested"] or blocked["changes"])

    def test_reopens_missing_item_and_cancellation(self):
        self.assertEqual(len(self.controls), 19)
        for name in ("low", "premature", "repeat_second"):
            self.assertEqual(self.controls[name]["stop"], "_rand")
        self.assertEqual(self.controls["repeat_first"]["selected"], [[2, 1]])
        self.assertEqual(self.controls["held"]["selected"][0], [0, 1])
        self.assertEqual(self.controls["earlier_message"]["selected"][0], [1, 1])
        self.assertEqual(self.controls["missing_keep"]["post"], [[], [1], [], 1, 20])
        self.assertEqual(self.controls["missing_cancel"]["post"], [[], [], [], 1, 19])
        self.assertEqual(self.controls["without_flag"]["post"], [[[5, 2401]], [1], [], 1, 20])

    def test_alternative_predicates_cannot_replace_first_route(self):
        for name, group, now, end in (("both_now", 1, [1, 87], []),
                                      ("other_now", 2, [87], []), ("other_end", 3, [], [87])):
            row = self.controls[name]
            self.assertEqual(row["selected"][-1], [3, group])
            self.assertEqual(row["post"], [[[5, 2401]], now, end, 1, 20])
        self.assertEqual(self.obs["route"][1]["selected"][-1], [3, 1])

    def test_rescan_at_the_last_reply_and_duplicate_loss(self):
        for name, section in (("arrives", 0), ("lost", 1)):
            row = self.controls[name]
            self.assertNotEqual(row["selected"][0], row["selected"][-1])
            self.assertEqual(row["selected"][-1], [section, 1])
            self.assertFalse(row["changes"] or row["inserted"] or row["cleared"])
        self.assertEqual(self.controls["double"]["cleared"], [5, 6])
        self.assertEqual(self.controls["double"]["post"], self.obs["route"][-1]["post"])

    def test_intermediate_failure_and_reward_failure_differ(self):
        for fault in ("factory", "insert"):
            via, finish = [self.controls[f"{i}_{fault}"] for i in (1, 2)]
            self.assertFalse(via["inserted"] or finish["inserted"])
            self.assertEqual(via["post"], [[], [1], [], 1, 20])
            self.assertEqual(finish["post"], [[], [], [1], 1, 20])
            self.assertEqual(finish["cleared"], [5])

    def test_incomplete_route_renumbered_branch_or_purported_rollback_rejected(self):
        for index in range(4):
            data = deepcopy(self.report)
            rows = data["observations"]
            if index == 0:
                rows["route"][1]["replies"].pop()
            elif index == 1:
                rows["controls"]["other_now"]["selected"][-1][1] = 1
            elif index == 2:
                rows["controls"]["2_insert"]["post"] = rows["route"][1]["post"]
            else:
                data["limits"]["native_rollback"] = True
            with self.assertRaises(ValueError):
                first.verify(data)


if __name__ == "__main__":
    unittest.main()
