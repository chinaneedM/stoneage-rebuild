from copy import deepcopy
import unittest

from tools import stoneage_quest_request_transfer as transfer


class TransferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = [transfer._expected(transfer.Check("main", transfer.PATHS[i], s), True)
                    for i, s in zip(transfer.ORDER, transfer.STATES[:-1], strict=True)]
        cls.controls = {c.tag: transfer._expected(c) for c in transfer.checks()}
        cls.data = transfer._package(cls.main, cls.controls, transfer._expected_side())

    def test_source_owner_positions_and_intermediate_accept(self):
        scope = transfer.source_scope()
        self.assertEqual((len(scope["owners"]), len(scope["conditions"])), (10, 16))
        self.assertEqual(scope["owners"][:3], [
            [1, 0, 20401, 14, 10, 100252, 4],
            [2, 2, 20406, 36, 34, 100250, 6],
            [3, 1, 20404, 44, 13, 100252, 0],
        ])
        accepts = {r[0]: r for r in scope["conditions"] if r[2:4] == ["ACCEPT", 7]}
        self.assertEqual(set(accepts), {2, 3})
        self.assertEqual(accepts[2][-1], [7])
        self.assertEqual(accepts[3][-1], [])
        self.assertEqual(accepts[3][-2]["GetItem"], [2424])
        self.assertIn(["ITEM", "!=", 2424, None, None], accepts[3][4][0])
        self.assertEqual(self.main[1]["post"], [[[5, 2414], [6, 2425], [7, 2424]], [7], [], 1, 20])
        self.assertEqual(self.main[2]["post"], [[[5, 2414]], [], [7], 1, 20])
        self.assertEqual(self.main[-1]["post"], [[[5, 2414], [6, 1206]], [], [7, 8], 1, 20])

    def test_public_reconstruction_matches_independent_observation(self):
        self.assertEqual(transfer.digest(self.data), "8cbf96536a437f2e18f515237519c3c3179456f4d72648b9480cb2ee8e74bb9d")
        self.assertEqual(transfer.verify_private(self.data), dict(
            steps=5, declines=5, controls=63, faults=8, inventory_drift=14,
            failed_grant_but_finished=2, stop_offers=9, message_openings=7,
            message_take_calls=3, message_followups=1))

    def test_lost_pass_and_repeated_items(self):
        for i in range(5):
            self.assertEqual(self.controls[f"{i}-no-pass"]["stop"], "_rand")
            self.assertFalse(self.controls[f"{i}-pass-lost-1"]["changes"])
        self.assertEqual(self.controls["double-both"]["cleared"], [6, 8, 7, 9])
        self.assertEqual(self.controls["double-both"]["post"][0], [[5, 2414]])
        self.assertEqual(self.controls["0-already"]["post"][0], [[5, 2414], [6, 2425], [7, 2425]])
        self.assertFalse(self.controls["repeat-middle"]["requested"])
        self.assertFalse(self.controls["middle-full"]["requested"])
        self.assertEqual(self.controls["middle-abandon"]["post"], [[[5, 2414], [7, 2424]], [], [], 1, 19])

    def test_failed_final_reward_still_finishes_on_the_carrier(self):
        for fault in ("factory", "insert"):
            for i in (0, 1, 3):
                self.assertFalse(self.controls[f"{i}-{fault}"]["inserted"])
                self.assertEqual(self.controls[f"{i}-{fault}"]["post"][2], [7] if i == 3 else [])
            row = self.controls[f"4-{fault}"]
            self.assertEqual((row["cleared"], row["requested"], row["inserted"]), ([6], [1206], []))
            self.assertEqual(row["post"], [[[5, 2414]], [], [7, 8], 1, 20])

    def test_numbered_message_alone_can_set_now_without_issuing_an_item(self):
        for i in range(4, 10):
            self.assertFalse(self.controls[f"neighbor-{i}"]["changes"])
        side = self.data["numbered_message"]
        first = side["openings"][0]
        self.assertEqual(first[3], [["take", 7]])
        self.assertEqual(first[4], [[[5, 2414]], [7], [], 1, 20])
        self.assertTrue(all(not row[3] for row in side["openings"][3:]))
        self.assertEqual(side["follow"]["post"], [[[5, 2414]], [], [], 1, 19])

    def test_misreported_completion_and_promotion_are_rejected(self):
        bad = deepcopy(self.data)
        bad["main"][1]["post"][2] = [7]
        with self.assertRaisesRegex(ValueError, "transfer observation"):
            transfer.verify_private(bad)
        bad = deepcopy(self.data)
        bad["limits"]["native_route"] = True
        with self.assertRaisesRegex(ValueError, "transfer observation"):
            transfer.verify_private(bad)


if __name__ == "__main__":
    unittest.main()
