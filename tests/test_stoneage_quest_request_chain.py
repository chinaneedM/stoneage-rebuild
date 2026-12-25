"""Check the pinned windows without a PC installation or any private data."""
import unittest
from copy import deepcopy

from tools import stoneage_quest_request_chain as chain
from tools import stoneage_quest_request_probe as probe


class ChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = chain.load_report()
        cls.steps = chain.verify(cls.data)
        cls.main = cls.data["observation"]["main"]
        cls.controls = cls.data["observation"]["controls"]

    def test_order_and_receipt_are_not_interchangeable(self):
        self.assertEqual([s["event"] for s in self.steps], [3, 3, 5, 5])
        self.assertEqual([s["path"] for s in self.steps], list(probe.ORDER))
        self.assertEqual([s["after"] for s in self.steps], [(2416,), (), (2423,), (2448,)])
        self.assertEqual([s["post_now"] for s in self.steps], [(3,), (), (5,), ()])
        self.assertEqual([s["post_end"] for s in self.steps], [(), (3,), (3,), (3, 5)])
        for i, row in enumerate(self.main[:4]):
            self.assertTrue(row["decline"])
            self.assertEqual(row["replies"], [4, 1])
            self.assertEqual(row["headers"], [[12, 235], [1, 430]] if i % 2 else [[12, 234], [1, 231]])
            self.assertEqual([c[0] for c in row["changes"]], [2 if i % 2 else 1])
        self.assertFalse(any(self.data["limits"].values()))
        self.assertEqual(self.data["summary"]["controls"], 39)
        self.assertEqual(self.data["create_summary"]["blocks"], 39)
        for row in self.main[4:]:
            self.assertEqual(row["post"], self.main[3]["post"])
            self.assertEqual(row["changes"], [])

    def test_grant_failure_while_delivering_is_not_a_success(self):
        for fault in ("factory", "insert"):
            for n in (0, 2):
                failed = self.controls[f"{n}-{fault}"]
                self.assertEqual(failed["inserted"], [])
                self.assertEqual(failed["post"][1], [])
            delivery = self.controls["3-" + fault]
            self.assertEqual(delivery["post"][:3], [[], [], [3, 5]])
            self.assertEqual(delivery["requested"], [2448])
            self.assertEqual(delivery["inserted"], [])
            self.assertEqual(delivery["cleared"], [5])
        self.assertEqual(self.data["summary"]["failed_grant_but_finished"], 2)

    def test_drift_and_held_items(self):
        for n in (0, 2):
            self.assertEqual(self.controls[f"{n}-last"]["inserted"], [19])
            self.assertEqual(self.controls[f"{n}-full"]["changes"], [])
            self.assertEqual(self.controls[f"{n}-fills"]["changes"], [])
            self.assertEqual(self.controls[f"{n}-held"]["inserted"], [6])
        for n in (1, 3):
            for phase in (1, 2):
                self.assertEqual(self.controls[f"{n}-removed-{phase}"]["changes"], [])
                self.assertEqual(self.controls[f"{n}-double-{phase}"]["cleared"], [5, 6])

    def test_active_offer_and_unproved_transitions_stay_out(self):
        for n in (1, 3):
            for mode in ("active", "missing"):
                accepted = self.controls[f"{n}-{mode}-4"]
                declined = self.controls[f"{n}-{mode}-8"]
                self.assertEqual(accepted["headers"][0], [12, 232])
                self.assertEqual(accepted["post"][-1], 19)
                self.assertEqual(declined["changes"], [])
        self.assertEqual(self.controls["early-5"]["post"][2], [5])
        self.assertNotIn((5,), [s["post_end"] for s in self.steps])
        self.assertEqual(self.controls["zero"]["stop"], "_rand")

    def test_tail_changes_and_counterfeit_totals_fail(self):
        for key in ("post", "event", "variant", "private", "trace", "summary", "limit"):
            data = deepcopy(self.data)
            obs = data["observation"]
            if key == "post":
                obs["main"][2]["post"][1] = []
            elif key == "event":
                obs["main"][0]["changes"][0][0] = True
            elif key == "variant":
                del obs["controls"]["1-active-4"]
            elif key == "private":
                data["create_observations"]["rows"].pop()
            elif key == "trace":
                obs["trace_sha256"] = "0" * 64
            elif key == "summary":
                data["summary"]["controls"] += 1
            else:
                data["limits"]["production_write"] = True
            with self.subTest(key=key), self.assertRaises(ValueError):
                chain.verify(data)


if __name__ == "__main__":
    unittest.main()
