from copy import deepcopy
import unittest

from tools import stoneage_quest_request_first_alternatives as audit


class FirstAlternatives(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = audit.report()
        cls.expected = audit._expected(audit._scope(None)[0])

    def test_full_positive_denominator(self):
        self.assertEqual([self.data[k] for k in ("positive_numbers", "positive_sections", "scripts")], [52, 58, 49])
        self.assertEqual(self.data["selected_without_field30"], [3, 4, 6, 17, 35, 44, 63])
        self.assertEqual(self.data["conditional_number"], 2)
        self.assertEqual(self.data["floors"], {"4": 10204, "6": 20401, "17": 20801, "21": 2000, "22": 1000})
        self.assertFalse(any(self.data["limits"].values()))

    def test_field_sweep_is_separate(self):
        rows = self.data["field30"]
        self.assertEqual((len(rows), self.data["field30_hits"]), (32, 24))
        self.assertEqual(sum(r[3] is not None for r in rows[:2]), 0)
        self.assertEqual([r[2] for r in rows[-2:]], [[2, 1], [2, 1]])
        self.assertTrue(all(r[-1] is True for r in rows))

    def test_confirmations_keep_reward_in_original_slot(self):
        confirms = self.data["confirmations"]
        for key, row in confirms.items():
            slots = [[5, 2427]] + ([[6, 2505]] if key == "17" else [])
            self.assertEqual(row["post"], [slots, [int(key)], [1], 1, 20])
            self.assertEqual(row["replies"], [4, 1])
            self.assertTrue(row["decline"])

    def test_branch_or_actor_substitution(self):
        for i in (0, 1):
            for j in range(3):
                batches = [deepcopy(self.expected), deepcopy(self.expected)]
                if j == 2:
                    batches[i][j]["17"]["post"][0].pop(0)
                else:
                    batches[i][j].pop()
                with self.subTest(i=i, j=j), self.assertRaises(ValueError):
                    audit._check(self.expected, batches)


if __name__ == "__main__":
    unittest.main()
