import unittest
from collections import Counter
from unittest.mock import patch

from tools import stoneage_quest_request_collection_drift as drift


class DeliveryDriftTests(unittest.TestCase):
    def test_both_replies_check_all_presence_masks_and_physical_moves(self):
        rows = drift.report(details=True)["entries"]
        self.assertEqual(len(rows), 144)
        for n, total in ((13, 16), (45, 32)):
            groups = [{r[2]: r[3:] for r in rows if r[:2] == [n, i]} for i in range(2)]
            self.assertEqual(groups[0].keys(), groups[1].keys())
            self.assertEqual({int(tag[5:]) for tag in groups[0] if tag.startswith("mask-")}, set(range(total)))
            for name, (slots, row) in groups[0].items():
                later_slots, later = groups[1][name]
                self.assertEqual(slots, later_slots)
                self.assertEqual({**row, "phases": later["phases"]}, later)
                self.assertEqual(later["phases"][0], [[0, 1], [0, 1, 430]])
                if name.startswith("move-"):
                    self.assertEqual(len(slots), 15)
                    self.assertEqual(dict(slots)[6 if n == 13 else 7], int(name[5:]))

    def test_wrong_item_and_duplicate_are_separate_counts(self):
        retargeted = Counter()
        second = Counter()
        for n, _, _, slots, row in drift._expand():
            item = drift.events.ITEMS[n][0]
            if row["requested"] == [item]:
                retargeted[n] += 1
                self.assertEqual(row["cleared"], [])
                self.assertEqual(row["post"][1:3], [[n], []])
                self.assertEqual(row["calls"], [["create"], ["insert"]])
                if item in dict(slots).values():
                    self.assertEqual(list(dict(row["post"][0]).values()).count(item), 2)
                    second[n] += 1
        self.assertEqual(retargeted, {13: 14, 45: 64})
        self.assertEqual(second, {13: 14, 45: 30})

    def test_missing_issued_item_does_not_decide_both_cases(self):
        rows = {(n, change, name): row for n, change, name, _, row in drift._expand()}
        self.assertEqual(rows[13, 0, "mask-14"]["requested"], [2450])
        self.assertEqual(rows[13, 1, "mask-0"]["requested"], [])
        self.assertEqual(rows[45, 0, "mask-30"]["requested"], [2764])
        self.assertNotIn("post", rows[45, 1, "mask-31"])

    def test_guards_reject_changed_slots_even_with_unchanged_material_counts(self):
        for case in drift.cases():
            if case[4] in ("move-2429", "move-2761", "free-filler", "different-filler"):
                self.assertEqual(drift._guard(case), "rejected")

    def test_rehashed_fake_service_result_cannot_validate(self):
        rows = drift._expand()
        stopped = next(r[-1] for r in rows if r[-1]["stop"] == drift.events.SERVICE)
        stopped["post"] = [[], [], [45], 60, 20]
        with patch.object(drift, "TRACE", drift.digest(rows)), self.assertRaises(ValueError):
            drift._verify(rows)
