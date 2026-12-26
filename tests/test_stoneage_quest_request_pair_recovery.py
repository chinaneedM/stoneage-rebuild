from dataclasses import replace
import json
import unittest

from tools import stoneage_quest_request_pair_recovery as audit


class PairRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.links = tuple(audit._links())

    def test_distinct_numbers_not_profiles_or_windows(self):
        result = audit.summary()
        self.assertEqual((result["denominator"], result["numbers"], result["profiles"], result["windows"]),
                         (28, 16, 12, 21))
        self.assertEqual(result["replay"], dict(pages=137, commits=61, contacts=61))
        self.assertEqual(sorted(int(k) for k in result["witnesses"]),
                         [1, 3, 5, 8, 9, 18, 19, 23, 24, 25, 26, 32, 33, 34, 41, 42])
        self.assertEqual(result["other_pairs"], dict(conflicting_flags=[38], independent_input=[13, 39, 40, 65],
                                                      offer_declined=[15, 16, 35, 44, 63, 64], service_stop=[45]))
        self.assertFalse(any(result["limits"].values()))

    def test_wrong_indices_repeated_profile_and_unrelated_source_are_rejected(self):
        ref = json.loads(audit._reference())
        name, blob, _ = self.links[0]
        for first in ((name, blob, ((1, 0, 1),)), (name, blob, ((1, False, 2),)),
                      (name, blob, ((13, 0, 2),)), (name, self.links[1][1], ((1, 0, 2),)),
                      (name, blob, ((1, 0, 2), (1, 0, 2))), self.links[1]):
            with self.assertRaises(ValueError):
                audit._join(ref, (first, *self.links[1:]))
        # Removing one of two valid orders still leaves every number.
        with self.assertRaises(ValueError):
            audit._join(ref, self.links[:3] + self.links[4:])

    def test_changed_classification_cannot_expand_coverage(self):
        ref = json.loads(audit._reference())
        next(r for r in ref["pairs"] if r["number"] == 45)["kind"] = "same_sequence"
        with self.assertRaises(ValueError):
            audit._join(ref, self.links)

    def test_missing_intermediate_active_flag_invalidates_the_window(self):
        plan = audit.recovery._plan("route-10")
        changed = list(plan.steps)
        changed[3] = replace(changed[3], after=replace(changed[3].after, now=(10, 11)))
        with self.assertRaisesRegex(ValueError, "activity interrupted"):
            audit._window(9, replace(plan, steps=tuple(changed)), 0, 6)

    def test_supplement_preserves_the_original_denominator(self):
        before = audit.summary()
        self.assertEqual(before["numbers"], 16)
        extra = before["supplied"]
        self.assertEqual(extra["numbers"], 4)
        self.assertEqual({k: len(v) for k, v in extra["profiles"].items()}, {"13": 6, "39": 1, "40": 1, "65": 1})
        self.assertTrue(set(extra["profiles"]).isdisjoint(before["witnesses"]))
        self.assertEqual(extra["replay"], dict(contacts=19, pages=44, commits=18, unchanged=1))
        self.assertFalse(extra["materials_earned"])
        with self.assertRaises(ValueError):
            audit._supplied([13, 39, 40, 45])
