from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_courier_effects as effects


class CourierEffectsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = effects.report()
        cls.calls = {(v, n, label): attempts for v, n, label, attempts in cls.doc["rows"]}

    def test_original_sources_and_distinct_numeric_drafts(self):
        profiles = self.doc["profiles"]
        self.assertEqual([(r["village"], *r["section_4_5_items"], r["section_6_field53"]) for r in profiles],
                         [(1, 2623, 12879, 13), (2, 2622, 4224, 13),
                          (3, 2625, 4212, 292), (4, 2624, 12874, 292)])
        self.assertEqual(len({r["script_sha256"] for r in profiles}), 4)
        self.assertEqual([self.doc[k] for k in ("cases", "calls", "same_record_retries", "gold_writes",
                                               "delete_calls", "slots_cleared")], [140, 168, 28, 168, 120, 80])
        self.assertEqual(len(self.calls), len(self.doc["fixtures"]))
        for v, n, case, _, _, initial, _, _, count in self.doc["fixtures"]:
            attempts = self.calls[v, n, case]
            self.assertEqual((len(attempts), attempts[0][1]), (count, initial))
            self.assertEqual([r[3] for r in attempts[:-1]], [r[1] for r in attempts[1:]])

    def test_cap_is_already_applied_to_the_write_and_items_still_clear(self):
        self.assertEqual((self.doc["unchanged_wallet"], self.doc["full_wallet_with_deletion"]), (12, 8))
        for v in range(1, 5):
            for n, amount in enumerate((1000, 2000, 5000), 4):
                for label, increase in (("exact_cap", amount), ("cap_plus_one", amount-1),
                                        ("one_free", 1), ("full", 0)):
                    row, = self.calls[v, n, label]
                    self.assertEqual(row[:4], [1, 1000000-increase, 1000000, 1000000])
                    self.assertEqual(row[4:], [1, [5], 1, []] if n != 6 else [None, [], 1, []])

    def test_depletion_does_not_undo_an_earlier_write(self):
        self.assertEqual(self.doc["order"], ["condition", "work_96", "wallet_cap", "set_field_9",
                                             "delete_if_present_in_section"])
        self.assertEqual(self.doc["failed_delete_with_increase"], 20)
        for v in range(1, 5):
            for n, amount, result in ((4, 1000, 1), (5, 2000, 0)):
                first, retry = self.calls[v, n, "match"]
                self.assertEqual(first[4:], [1, [5], 1, []])
                self.assertEqual(retry, [0, 100+amount, 1000000, 100+2*amount, result, [], result, []])
                for case, left in (("missing", []), ("outside_bag", [0]), ("other", [5])):
                    row, = self.calls[v, n, case]
                    self.assertEqual(row, [0, 100, 1000000, 100+amount, result, [], result, left])

    def test_two_same_items_distinguish_numbered_and_unnumbered_deletion(self):
        for v in range(1, 5):
            low = self.calls[v, 4, "two"]
            mid = self.calls[v, 5, "two"]
            self.assertEqual([r[5:] for r in low], [[[5, 19], 1, []], [[], 1, []], [[], 1, []]])
            self.assertEqual([r[5:] for r in mid], [[[5], 1, [19]], [[19], 1, []], [[], 0, []]])
            self.assertEqual([r[0] for r in low], [1, 0, 0])
            self.assertEqual([r[0] for r in mid], [1, 1, 0])
            self.assertEqual([self.calls[v, n, "last"][0][5] for n in (4, 5)], [[19], [19]])

    def test_direct_action_is_independent_of_selection(self):
        self.assertEqual((self.doc["condition_false"], self.doc["false_with_increase"]), (80, 80))
        for v in range(1, 5):
            for n in (4, 5, 6):
                for label, cap in (("level_30", 1000000), ("trans_one", 2800000)):
                    row, = self.calls[v, n, label]
                    self.assertEqual((row[0], row[2], row[5]), (0, cap, [] if n == 6 else [5]))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_repeated_pet_condition_and_experience_are_separate_questions(self):
        self.assertEqual([self.doc[k] for k in ("experience_key_reads", "other_character_int_writes",
                                               "pet_record_changes")], [0, 0, 0])
        for profile in self.doc["profiles"]:
            self.assertEqual(profile["gold_literals"], [1000, 2000, 5000])
            self.assertEqual(profile["experience_literals"], [1000, 16000, 81000])
            v = profile["village"]
            self.assertEqual(self.calls[v, 6, "match"], [[1, 100, 1000000, 5100, None, [], 1, []],
                                                        [1, 5100, 1000000, 10100, None, [], 1, []]])
            for case in ("missing", "other", "pet_level_two"):
                self.assertEqual(self.calls[v, 6, case][0][0], 0)

    def test_reject_different_fixture_or_receipt(self):
        scripts = effects.courier.contract()
        fixtures = deepcopy(self.doc["fixtures"])
        rows = deepcopy(self.doc["rows"])
        rows[0][3][0][0] = True
        with self.assertRaisesRegex(ValueError, "observations"):
            effects._collect(scripts, fixtures, rows)
        fixtures[0][6][0][1] += 1
        with self.assertRaisesRegex(ValueError, "fixtures"):
            effects._collect(scripts, fixtures, self.doc["rows"])

    def test_missing_private_source_cannot_fall_back_to_receipts(self):
        with TemporaryDirectory() as tmp, self.assertRaisesRegex(ValueError, "missing"):
            effects.report(tmp)


if __name__ == "__main__":
    unittest.main()
