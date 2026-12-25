import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_unpaired_lab as u


class UnpairedLab(unittest.TestCase):
    def test_cached_plans_are_read_only(self):
        for cls in (u.lab._Trial, u._Trial):
            with self.assertRaises(TypeError):
                cls.profiles()["invalid"] = (None, ())
            with self.assertRaises(ValueError):
                cls("invalid")

    def test_separate_profiles(self):
        report = u.report()
        profiles = report["profiles"]
        self.assertEqual(report["counts"], dict(returned=11, unchanged=6, overlap=4))
        self.assertEqual(report["reused"], {"37": "other_lab.shared"})
        self.assertNotIn("37", profiles)
        self.assertFalse(any(report["limits"].values()))
        self.assertEqual(profiles["30"]["post"], [[[5, 2549]], [30, 54], [4], 1, 20])
        self.assertEqual(profiles["54"]["post"], [[], [30, 54], [4], 1, 20])
        self.assertEqual(profiles["independent-54-3"]["post"][0], [[5, 2532]])
        self.assertEqual(profiles["70"]["post"], [[], [69, 70], [4], 1, 20])
        self.assertEqual(profiles["173"]["post"][1], [172, 173])
        for row in profiles.values():
            self.assertFalse(set(row["post"][1]) & set(row["post"][2]))

    def test_every_failed_replace_reopens_and_retries(self):
        attempts = 0
        for name in u._plans():
            with self.subTest(name=name), u._Trial(name) as trial:
                for text, goal in trial.plan:
                    before, i = trial.last, trial.index
                    if type(goal) is str:
                        break
                    row = json.loads(text)
                    with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                        self.assertEqual(trial.apply(row), "failed")
                    trial.reopen()
                    self.assertEqual((trial.store.load(u.lab.SLOT), trial.index), (before, i))
                    self.assertEqual(trial.apply(row), "returned")
                    trial.reopen()
                    self.assertEqual(trial.state, goal)
                    attempts += 1
        self.assertEqual(attempts, 11)

    def test_no_save_on_conflict_or_decline(self):
        conflicts = set()
        for name in u._plans():
            with self.subTest(name=name), u._Trial(name) as trial:
                for text, goal in trial.plan:
                    row = json.loads(text)
                    if type(goal) is not str:
                        self.assertEqual(trial.apply(row), "returned")
                        continue
                    before = trial.last
                    with patch.object(type(trial.store), "save", side_effect=AssertionError("unexpected save")):
                        altered = json.loads(text)
                        if goal == "overlap":
                            conflicts.add(name)
                            altered["post"][1] = sorted(set(row["post"][1]) - set(row["post"][2]))
                        else:
                            altered["decline"] = False
                        self.assertEqual(trial.apply(altered), "unexpected")
                        self.assertEqual(trial.apply(row), goal)
                        self.assertEqual(trial.apply(row), "closed")
                    trial.reopen()
                    self.assertEqual(trial.store.load(u.lab.SLOT), before)
        self.assertEqual(conflicts, {"29", "30", "70", "independent-54-3"})

    def test_no_substitution_of_54_or_cross_profile_reload(self):
        with u._Trial("30") as a, u._Trial("54") as b:
            self.assertEqual(a.apply(json.loads(a.plan[0][0])), "returned")
            self.assertEqual(a.apply(json.loads(b.plan[0][0])), "unexpected")
            self.assertEqual(b.apply(json.loads(a.plan[1][0])), "unexpected")
            self.assertEqual(a.apply(json.loads(a.plan[1][0])), "returned")
            self.assertEqual(b.apply(json.loads(b.plan[0][0])), "returned")
            a.store.save(u.lab.SLOT, b.last)
            with self.assertRaises(ValueError):
                a.reopen()
        for name in ("37", "54/3", "other-shared", 30):
            with self.assertRaises(ValueError):
                u._Trial(name)


if __name__ == "__main__":
    unittest.main()
