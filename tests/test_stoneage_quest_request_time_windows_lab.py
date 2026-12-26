from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_time_windows_lab as lab


def _records(name):
    return [json.loads(text) for text,_ in lab._plans()[name][1]]


class TimedHandIns(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(lab.audit, "_measure", side_effect=AssertionError("private input")):
            cls.plans = lab._plans()

    def test_coverage_and_rejected_callbacks(self):
        doc = lab.report()
        self.assertEqual(doc["source"], lab.audit.BLOB)
        self.assertEqual((doc["sections"],doc["profiles"]), (9,54))
        self.assertEqual(doc["counts"], dict(offered=54, valid_confirmation=27, expired_confirmation=18,
                                             cancelled=9, no_selection=18, credit_without_debit=27))
        self.assertEqual(doc["rejected"], dict(different_group=153, different_stage=153, replayed=153))
        self.assertFalse(any(doc["limits"].values()))

    def test_no_write_after_initial_save_and_full_reopen(self):
        outcomes = Counter()
        for name, (state, steps) in self.plans.items():
            with self.subTest(name=name), lab._Trial(name) as trial:
                root = Path(trial.temp.name)
                self.assertEqual(trial.store.root,root.resolve())
                before = trial.last.encode()
                with patch.object(type(trial.store), "save", side_effect=AssertionError("unsafe write")):
                    for text, goal in steps:
                        self.assertEqual(trial.apply(json.loads(text)), goal)
                        trial.reopen()
                        self.assertEqual(trial.store.load(lab.SLOT).encode(), before)
                        self.assertEqual(trial.state,state)
                    outcomes[steps[-1][1]] += 1
                    self.assertEqual(trial.apply(json.loads(steps[-1][0])), "closed")
            self.assertFalse(root.exists())
        self.assertEqual(outcomes,dict(cancelled=9, no_selection=18, credit_without_debit=27))

    def test_identical_confirmation_window_does_not_imply_selection(self):
        for n in range(9):
            expired = _records(f"{n}-expires_first")
            late = _records(f"{n}-expires_last")
            again = _records(f"{n}-reopens")
            self.assertEqual(expired[1]["callback"],again[1]["callback"])
            self.assertEqual(expired[1]["callback"][3],late[1]["callback"][3])
            self.assertEqual(late[1]["callback"][3],lab.audit.CONFIRM)
            self.assertNotEqual(expired[1]["callback"][2],late[1]["callback"][2])
            with lab._Trial(f"{n}-reopens") as trial:
                self.assertEqual(trial.apply(again[0]), "offered")
                self.assertEqual(trial.apply(expired[1]), "unexpected")
                self.assertEqual(trial.apply(dict(again[1],callback=late[1]["callback"])), "unexpected")
                self.assertEqual(trial.apply(again[1]), "expired_confirmation")
                self.assertEqual(trial.apply(expired[2]), "unexpected")
                self.assertEqual(trial.apply(dict(again[2],callback=expired[2]["callback"])), "unexpected")
                self.assertEqual(trial.apply(again[2]), "credit_without_debit")

    def test_success_code_cannot_replace_material_removal(self):
        count = 0
        for name, (state, steps) in self.plans.items():
            if steps[-1][1] != "credit_without_debit":
                continue
            record = _records(name)[-1]
            final = record["callback"]
            self.assertEqual(final[2]["EventDelItem"], [1])
            self.assertEqual(final[6], [])
            self.assertEqual(final[-1][0], [*record["before"][0], [7,record["credit"]]])
            for index, value in ((6,[5,6]), (8,[5]), (9,record["before"])):
                changed = deepcopy(record)
                changed["callback"][index] = value
                with self.assertRaises(ValueError):
                    lab._classify(changed,state)
            count += 1
        self.assertEqual(count,27)

    def test_same_bag_and_reward_do_not_authorize_different_time_plan(self):
        with lab._Trial("0-steady") as a, lab._Trial("0-expires_last") as b:
            self.assertEqual(a.state,b.state)
            original = _records("0-steady")[0]
            other = _records("0-expires_last")[0]
            self.assertEqual(original["callback"], other["callback"])
            self.assertEqual(a.apply(other), "unexpected")
            self.assertEqual(a.apply(dict(original,plan=other["plan"])), "unexpected")
            self.assertEqual(a.apply(dict(original,stage=False)), "unexpected")
            a.store.save(lab.SLOT,b.last)
            with self.assertRaises(ValueError):
                a.reopen()
            with self.assertRaises(ValueError):
                a.apply(original)


if __name__ == "__main__":
    unittest.main()
