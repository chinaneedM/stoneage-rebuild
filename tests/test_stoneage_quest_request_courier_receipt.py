from unittest.mock import patch
import unittest

from tools import stoneage_quest_request_courier_receipt as receipt


class CourierReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = receipt.report()
        cls.villages = {p["village"]: p for p in cls.doc["profiles"]}
        cls.cases = {(v, c[0]): dict(zip(cls.doc["case_columns"], c, strict=True))
                     for v, p in cls.villages.items() for c in p["cases"]}

    def test_eight_distinct_placements_and_four_script_identities(self):
        self.assertEqual(len({p["script_sha256"] for p in self.villages.values()}), 4)
        for v, xy in enumerate(([14, 20], [16, 16], [16, 16], [19, 16]), 1):
            self.assertEqual(self.villages[v]["single"], [1000*v+11, *xy])
            self.assertEqual(self.villages[v]["overlapping"], [1000*v+14, *xy])
            self.assertEqual(len(self.villages[v]["cases"]), 37)
        self.assertEqual(self.doc["cases"], 296)
        self.assertEqual(self.doc["independent_predicates"], 2072)
        self.assertEqual(self.doc["independent_message_checks"], 24)

    def test_fourth_village_uses_different_hint_and_issuer_numbers(self):
        for v, profile in self.villages.items():
            self.assertEqual(profile["separate_issuer_item"], 2621+v)
            self.assertEqual(profile["section_4_5_items"], [[2623, 12879], [2622, 4224],
                                                            [2625, 4212], [2624, 12874]][v-1])
        self.assertEqual(self.villages[4]["section_2_3_items"], [2622, 4224])
        self.assertEqual(self.cases[4, "local_issuer"]["bag"], [2625])
        self.assertEqual(self.cases[4, "local_issuer"]["true_sections"], [])
        self.assertEqual(self.cases[4, "section2"]["true_sections"], [2])
        self.assertEqual(self.cases[4, "low"]["true_sections"], [4])

    def test_multiple_matches_keep_script_order_independent_of_slots(self):
        self.assertEqual(self.doc["multiple"], 68)
        self.assertEqual(self.doc["unmatched"], 74)
        for v in self.villages:
            for name in ("both_local_first", "both_target_first"):
                self.assertEqual(self.cases[v, name]["true_sections"], [4] if v == 4 else [2, 4])
            for name in ("section2_first", "section2_last"):
                row = self.cases[v, name]
                self.assertEqual((row["true_sections"], row["first_true_if_scanned"]), ([2, 4], 2))
            for name in ("ten_section3_first", "ten_section3_last"):
                self.assertEqual(self.cases[v, name]["true_sections"], [3, 5])
            self.assertEqual(self.cases[v, "all_items_low"]["true_sections"], [2, 3, 4])
            self.assertEqual(self.cases[v, "all_items_mid"]["true_sections"], [2, 3, 5])

    def test_boundaries_and_repeated_items(self):
        for v in self.villages:
            for name in ("low", "low_twice", "nine_low"):
                self.assertEqual(self.cases[v, name]["true_sections"], [4])
            for name in ("ten_mid", "ten_twice", "ten_both_levels", "nineteen_mid"):
                self.assertEqual(self.cases[v, name]["true_sections"], [5])
            for name in ("low_trans_one", "nine_mid", "ten_low", "ten_trans_one", "twenty_mid", "pet_trans_one"):
                self.assertEqual(self.cases[v, name]["true_sections"], [])
            self.assertEqual(self.cases[v, "ticket_stop"]["true_sections"], [1])

    def test_pet_number_match_precedes_level_check(self):
        for v in self.villages:
            self.assertEqual(self.villages[v]["section_6_field53"], 13 if v < 3 else 292)
            for name in ("pet_first", "pet_last", "pet_other_then_target", "twenty_nine"):
                self.assertEqual(self.cases[v, name]["true_sections"], [6])
            self.assertEqual(self.cases[v, "pet_other_then_target"]["section_6_pet_slots"], [0, 1, 2, 3, 4])
            self.assertEqual(self.cases[v, "pet_and_hint"]["true_sections"], [2, 6])
            for name, hits in (("pet_wrong_level_first", [1]), ("pet_right_level_first", [6])):
                row = self.cases[v, name]
                self.assertEqual(row["section_6_pet_slots"], [0])
                self.assertEqual(row["true_sections"], hits)
                self.assertEqual([pet[0] for pet in row["pets"]], [0, 4])

    def test_non_dialogue_default_is_not_a_selected_item(self):
        for v in self.villages:
            for name, default in (("thirty", 0), ("thirty_one", 1)):
                row = self.cases[v, name]
                self.assertEqual(row["separate_default_predicate"], default)
                self.assertEqual(row["true_sections"], [])
                self.assertIsNone(row["first_true_if_scanned"])
        self.assertEqual(self.doc["comparison_order"], [1, 2, 3, 4, 5, 6])

    def test_stops_are_independent_from_condition_calls(self):
        self.assertEqual(self.doc["boundary"], "before_connection_call")
        self.assertEqual(self.doc["direct_talk_stops"], 8)
        self.assertEqual(self.doc["caller_predicates"], 0)
        self.assertIsNone(self.doc["selected"])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_reject_changed_numbers_or_traces(self):
        rows = receipt._expected()
        with self.assertRaises(ValueError):
            receipt._check("missing", rows)
        next(r for r in rows if r[0] == 4014 and r[1] == "both_target_first")[2] = [2, 4]
        with self.assertRaises(ValueError):
            receipt._check(receipt.TRACE, rows)
        with patch.dict(receipt.NUMBERS, {4: (2625, 4224, 2624, 12874, 292, 2625)}), self.assertRaises(ValueError):
            receipt.report()


if __name__ == "__main__":
    unittest.main()
