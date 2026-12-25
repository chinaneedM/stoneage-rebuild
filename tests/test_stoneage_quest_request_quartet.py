from copy import deepcopy
import unittest

from tools import stoneage_quest_request_quartet as quartet


class QuartetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = quartet.load_report()
        cls.obs = cls.data["observations"]
        cls.controls = cls.obs["controls"]

    def test_four_references_and_supplied_entry(self):
        self.assertEqual([s[:4] for s in self.data["sources"]["sites"]], [
            [9, 1200, 97, 75], [10, 1300, 65, 65], [11, 1400, 71, 76], [12, 11107, 24, 6],
        ])
        self.assertEqual((self.data["start"]["end"], self.data["start"]["level"]), ([4], 30))
        self.assertFalse(any(self.data["limits"].values()))
        for bad in (9, 11.0, 12, True):
            with self.assertRaises(ValueError):
                quartet.sequence(bad)

    def test_issuing_both_items_does_not_finish_event_12(self):
        for a in (10, 11):
            rows = self.obs["routes"][str(a)]
            self.assertEqual([r["selected"][0][0] for r in rows], [1, 3, 2, 0, 1, 0, 0])
            self.assertEqual(rows[1]["post"][1], [9, a])
            self.assertEqual(rows[3]["post"], [[[5, 2419], [6, 2420]], [9, 10, 11], [4], 30, 20])
            self.assertTrue(all(r["decline"] for r in rows))

    def test_11_then_10_carries_physical_slots_and_two_flags(self):
        for rows in self.obs["routes"].values():
            left, right, finish = rows[-3:]
            self.assertEqual((left["cleared"], left["inserted"]), ([6], [6]))
            self.assertEqual(left["post"], [[[5, 2419], [6, 1052]], [9, 10], [4, 11], 30, 21])
            self.assertEqual((right["cleared"], right["inserted"]), ([5], [5]))
            self.assertEqual(right["changes"][0][1][-2:], [["finish", 10], ["finish", 12]])
            self.assertEqual(finish["post"], [[[5, 2421], [6, 1052], [7, 1357]], [], [4, 9, 10, 11, 12], 30, 21])

    def test_early_10_is_cancellation_not_delivery(self):
        for key in ("10", "11"):
            straight = self.obs["routes"][key]
            declined, cancelled = self.obs["declined_10"][key], self.obs["cancelled_10"][key]
            self.assertEqual((len(straight), len(declined), len(cancelled)), (7, 8, 5))
            self.assertEqual(declined[:4] + declined[5:], straight)
            self.assertEqual((declined[4]["headers"][0], declined[4]["replies"][0]), ([12, 232], 8))
            self.assertEqual(declined[4]["post"], straight[3]["post"])
            self.assertEqual(cancelled[4]["replies"][0], 4)
            self.assertEqual(cancelled[4]["post"], [[[5, 2419], [6, 2420]], [9, 11], [4], 30, 19])

    def test_last_three_slots_and_both_capacity_stops(self):
        loaded = self.obs["loaded"]
        self.assertEqual(loaded["12"][-1]["post"][0][-3:], [[17, 2421], [18, 1052], [19, 1357]])
        for key, count in (("13", 7), ("14", 4), ("15", 4)):
            rows = loaded[key]
            self.assertEqual(len(rows), count)
            self.assertEqual(rows[-1]["post"], rows[-2]["post"])
            self.assertEqual(rows[-1]["headers"][-1], [1, 231])
            self.assertFalse(rows[-1]["changes"] or rows[-1]["requested"])
        self.assertEqual(loaded["13"][-1]["post"][1:3], [[9], [4, 10, 11, 12]])

    def test_failed_grants_and_stranded_half_pair(self):
        for fault in ("factory", "insert"):
            self.assertEqual(self.controls[f"12_{fault}_1"]["post"][0], [])
            self.assertEqual(self.controls[f"12_{fault}_2"]["post"][0], [[5, 2419]])
            for n in (11, 10, 9):
                row = self.controls[f"{n}_{fault}_1"]
                self.assertFalse(row["inserted"])
                self.assertIn(n, row["post"][2])
            self.assertEqual(self.controls[f"10_{fault}_1"]["post"][0], [[6, 1052]])
        for key in ("missing_2419", "missing_2420"):
            self.assertEqual(self.controls[key]["stop"], "_rand")
            self.assertFalse(self.controls[key]["requested"])

    def test_prerequisites_and_completed_reopens(self):
        self.assertEqual(len(self.controls), 24)
        for name in ("low", "without_4", "retained_4", "before_9_10", "before_9_11", "only_10", "only_11"):
            self.assertEqual(self.controls[name]["selected"], [[-1, -1]])
        self.assertEqual(self.controls["high"]["post"][1], [9])
        for n in range(9, 13):
            row = self.controls[f"repeat_{n}"]
            self.assertFalse(row["changes"])
            self.assertEqual(row["post"], self.obs["routes"]["10"][-1]["post"])

    def test_fabricated_reversal_or_recovery_rejected(self):
        for key in ("routes", "cancelled_10", "declined_10", "loaded", "controls"):
            report = deepcopy(self.data)
            affected = report["observations"][key]
            if key == "controls":
                affected["9_factory_1"]["inserted"] = [7]
            elif key == "loaded":
                affected["14"][-1]["requested"] = [2419]
            else:
                affected["10"][4]["replies"][0] = 32
            with self.assertRaises(ValueError):
                quartet.verify(report)


if __name__ == "__main__":
    unittest.main()
