import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_condition_coverage_lab as openings


class OpeningIsolation(unittest.TestCase):
    def test_profile_boundaries(self):
        report = openings.report()
        self.assertEqual(report["profiles"], 29)
        self.assertEqual(report["counts"], dict(returned=1, early_debit=22, reasserted=2, stopped=2,
                                                 unchanged=3))
        self.assertFalse(any(report["limits"].values()))

    def test_never_save_an_opening_change(self):
        for name in openings._plans():
            with self.subTest(name=name), openings._Trial(name) as trial:
                for text,goal in trial.plan:
                    row = json.loads(text)
                    if type(goal) is not str:
                        self.assertEqual(trial.apply(row), "returned")
                        continue
                    old = trial.last
                    with patch.object(type(trial.store),"save",side_effect=AssertionError("unexpected write")):
                        self.assertEqual(trial.apply(dict(row, header=None, confirm=True)), "unexpected")
                        self.assertEqual(trial.apply(row), goal)
                        self.assertEqual(trial.apply(row), "closed")
                    trial.reopen()
                    self.assertEqual(old, trial.store.load(openings.lab.SLOT))

    def test_grant_retry_and_revisit_preserve_the_same_slot(self):
        with openings._Trial("fresh") as trial:
            grant, visit = (json.loads(text) for text,_ in trial.plan)
            original = trial.last
            self.assertEqual(trial.apply(visit),"unexpected")
            with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                self.assertEqual(trial.apply(grant),"failed")
            trial.reopen()
            self.assertEqual(trial.last, original)
            self.assertEqual(trial.apply(grant),"returned")
            trial.reopen()
            before = trial.last
            self.assertEqual(trial.state, openings.Start((2593,),level=5))
            self.assertEqual(trial.apply(grant),"unexpected")
            self.assertEqual(trial.apply(dict(visit,opening=None)),"unexpected")
            self.assertEqual(trial.apply(visit),"early_debit")
            trial.reopen()
            self.assertEqual(trial.state, openings.Start((2593,),level=5))
            self.assertEqual(trial.store.load(openings.lab.SLOT),before)
            self.assertNotEqual(before,original)

    def test_same_item_cannot_cross_profiles(self):
        with openings._Trial("fresh") as a, openings._Trial("repeat-3") as b:
            a.apply(json.loads(a.plan[0][0]))
            self.assertEqual(a.state,b.state)
            b.store.save(openings.lab.SLOT,a.last)
            with self.assertRaises(ValueError):
                b.reopen()


if __name__ == "__main__":
    unittest.main()
