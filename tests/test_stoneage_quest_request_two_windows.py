from copy import deepcopy
import unittest

from tools import stoneage_quest_request_two_windows as windows


class TwoWindows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = windows.report()
        cls.rows = cls.data["cases"]
        cls.routes = [r for r in cls.rows if "delivery" in r]

    def test_openings_are_independent_inputs(self):
        self.assertEqual([(r["origin"], r["field30"]) for r in self.rows],
                         [(s, value) for s in (21, 22) for value in range(16)])
        self.assertEqual(len(self.routes), 24)
        self.assertEqual(self.data["summary"]["dual_values"], [3, 5, 7, 10, 11, 12, 13, 14, 15])
        self.assertEqual(self.data["summary"]["dual_deliveries"], 18)
        self.assertFalse(any(self.data["limits"].values()))
        for row in self.rows:
            bits = (2, 4) if row["origin"] == 21 else (1, 8)
            match = next((i for i, bit in enumerate(bits, 1) if bit & row["field30"]), None)
            if match is None:
                self.assertNotIn("delivery", row)
                self.assertEqual(row["request"]["stop"], "_rand")
                self.assertEqual(row["request"]["post"], self.data["initial"])
            else:
                self.assertEqual(row["request"]["selected"][0], [2, match])

    def test_same_station_and_cross_delivery_have_different_effects(self):
        self.assertEqual(self.data["summary"]["declines"], 48)
        for row in self.routes:
            own, other = (2414, 2415) if row["origin"] == 21 else (2415, 2414)
            ask, keep, cancel, done = [row[k] for k in ("request", "keep", "cancel", "delivery")]
            self.assertTrue(ask["decline"] and done["decline"])
            self.assertEqual(ask["post"], [[[5, 2427], [6, own]], [2], [1], 1, 20])
            self.assertEqual((ask["inserted"], ask["changes"][0][0]), ([6], 1))
            self.assertEqual(keep["headers"], [[12, 232], [1, 231]])
            self.assertEqual((keep["replies"], keep["post"], keep["changes"]), ([8, 1], ask["post"], []))
            self.assertEqual((cancel["replies"], cancel["cleared"]), ([4, 1], [6]))
            self.assertEqual(cancel["post"], [[[5, 2427]], [], [1], 1, 19])
            self.assertEqual(done["selected"], [[1, 1]] * 3)
            self.assertEqual(done["fields"], [[], [], []])
            self.assertEqual((done["headers"], done["changes"][0][0]), ([[12, 235], [1, 430]], 2))
            self.assertEqual(done["cleared"], [6])
            self.assertEqual(done["post"], [[[5, 2427], [6, other]], [], [1, 2], 1, 20])

    def test_missing_return_item_can_still_end_the_task(self):
        for row in self.routes:
            dual = row["field30"] in self.data["summary"]["dual_values"]
            origin, receiver = row["revisit"]
            self.assertEqual(origin[2], [0, 12, 237] if dual else None)
            self.assertEqual(receiver[1:], [[-1, -1], None, "_rand", []])
            for fault in ("factory", "insert"):
                failed = row["faults"][fault]
                self.assertEqual(failed["request"]["post"], self.data["initial"])
                self.assertEqual(failed["delivery"]["post"], [[[5, 2427]], [], [1, 2], 1, 20])
                self.assertEqual(failed["delivery"]["inserted"], [])
                self.assertEqual(failed["revisit"][0], origin)
                self.assertEqual(failed["revisit"][1][1:3],
                                 [[0, row["request"]["selected"][0][1]], [0, 12, 237]])
        self.assertEqual(self.data["summary"]["ended_without_return_item"], 48)
        self.assertEqual(self.data["summary"]["failure_clean_offers"], 84)

    def test_reject_altered_receipts_in_either_work_mode(self):
        for mode in (0, 1):
            for key in ("reward", "group", "read", "failed", "missing"):
                batches = [self.rows, self.rows]
                altered = batches[mode] = deepcopy(self.rows)
                row = altered[3]
                if key == "reward":
                    row["delivery"]["post"][0].pop(0)
                elif key == "group":
                    row["request"]["selected"][0][1] = True
                elif key == "read":
                    row["delivery"]["fields"][0].append(30)
                elif key == "failed":
                    row["faults"]["insert"]["delivery"]["post"][2].pop()
                else:
                    altered.pop()
                with self.subTest(mode=mode, key=key), self.assertRaises(ValueError):
                    windows._check(self.rows, batches)


if __name__ == "__main__":
    unittest.main()
