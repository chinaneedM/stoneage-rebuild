from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_revisit_guard as guard


class RevisitGuardTests(unittest.TestCase):
    def test_all_paired_contacts_stay_off_disk(self):
        summary = guard.report()
        self.assertEqual(summary["profiles"], 117)
        self.assertEqual(summary["first"], {"incomplete": 39, "retained": 78})
        self.assertEqual(summary["unchanged_first_inputs"], 18)
        self.assertEqual(sum(summary["refused_followups"].values()), 117)
        self.assertFalse(any(summary["limits"].values()))

    def test_cold_orphans_never_attempt_replacement(self):
        for key in guard._pairs():
            pair = guard._pair(key)
            first = guard._record(pair, "first")
            second = guard._record(pair, "again")
            with self.subTest(key=key), guard._Trial(key) as trial:
                before = trial.store.load(guard.SLOT)
                root = trial.store.root
                self.assertIsNot(trial.store, trial.store)
                with patch.object(type(trial.store), "save", side_effect=AssertionError("unsafe save")):
                    self.assertEqual(trial.check(second), "orphan")
                    reason = trial.check(first)
                    self.assertIn(reason, ("incomplete", "retained"))
                    self.assertEqual(trial.check(second), "orphan")
                    self.assertEqual(trial.check(first), reason)
                    self.assertEqual(trial.store.load(guard.SLOT), before)
            self.assertFalse(root.exists())
            with self.assertRaises(ValueError):
                trial.check(first)

    def test_identical_input_still_needs_an_accepted_predecessor(self):
        pair = guard._pair("time-0-factory")
        first, second = (guard._record(pair, phase) for phase in ("first", "again"))
        self.assertEqual(first["before"], second["before"])
        self.assertEqual(first["row"]["inserted"], [])
        self.assertEqual(second["row"]["inserted"], [7])
        with guard._Trial(pair["key"]) as trial:
            self.assertEqual(trial.check(first), "incomplete")
            self.assertEqual(trial.check(second), "orphan")
            self.assertEqual(trial.check(dict(second, phase="first")), "unexpected")
            self.assertEqual(trial.check(dict(first, phase="again")), "unexpected")

    def test_foreign_control_same_bag_and_damaged_payload(self):
        left, right = "time-0-steady", "time-0-decline"
        first = guard._record(guard._pair(left), "first")
        other = guard._record(guard._pair(right), "first")
        self.assertEqual(first["before"], other["before"])
        with guard._Trial(left) as trial, guard._Trial(right) as foreign:
            self.assertEqual(trial.check(other), "unexpected")
            for text in (foreign.store.load(guard.SLOT), "", trial.store.load(guard.SLOT) + " "):
                trial.store.save(guard.SLOT, text)
                with self.assertRaises(ValueError):
                    trial.check(first)
                self.assertEqual(trial.store.load(guard.SLOT), text)

    def test_same_profile_unearned_completion_is_not_a_checkpoint(self):
        pair = guard._pair("53-active")
        # Fully encoded, matching profile. A completion and three rewards
        # still leave the original physical materials in place.
        slots, now, end, level, field = pair["first"]["post"]
        self.assertEqual((now, end), ([], [53]))
        state = guard.Start(tuple(v for _, v in slots), tuple(now), tuple(end), level, field)
        payload = guard.disk._image(guard._profile(pair), state, tuple(map(tuple, slots)), {})
        with guard._Trial(pair["key"]) as trial:
            trial.store.save(guard.SLOT, payload)
            for phase in ("first", "again"):
                with self.assertRaises(ValueError):
                    trial.check(guard._record(pair, phase))
                self.assertEqual(trial.store.load(guard.SLOT), payload)

    def test_preserve_exact_contacts_and_types(self):
        pair = guard._pair("28-factory")
        first, again = (guard._record(pair, phase) for phase in ("first", "again"))
        self.assertFalse(first["row"]["inserted"])
        self.assertTrue(again["row"]["inserted"])
        with guard._Trial(pair["key"]) as trial:
            for record in (first, again):
                for malformed in (None, {}, dict(record, verified=True),
                                  dict(record, event=28.0), dict(record, row=pair["before"])):
                    self.assertEqual(trial.check(malformed), "unexpected")
                wrong = deepcopy(record)
                wrong["row"]["post"][0][0][0] += 1
                self.assertEqual(trial.check(wrong), "unexpected")
                wrong = deepcopy(record)
                wrong["row"]["cleared"] = [5]
                self.assertEqual(trial.check(wrong), "unexpected")
            self.assertEqual(trial.check(first), "incomplete")
            self.assertEqual(trial.check(again), "orphan")
        with self.assertRaises(ValueError):
            guard._Trial("unknown")


if __name__ == "__main__":
    unittest.main()
