from collections import Counter
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_team_checks_lab as lab


class TeamCheckSaves(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(lab.audit, "sources", side_effect=AssertionError("private material")):
            cls.records = lab._records()

    def test_observed_siblings_only(self):
        doc = lab.report()
        self.assertEqual((doc["groups"],doc["profiles"]),(42,203))
        self.assertEqual(doc["counts"], dict(handoff_refused=191, empty_return_refused=12))
        self.assertFalse(any(doc["limits"].values()))
        expected = Counter()
        for row in self.records.values():
            siblings = [other for other in self.records.values() if lab._key(row) == lab._key(other)
                        and other["before"] == row["before"] and other["case"] != row["case"]]
            pairs = [(r["initial"],r["final"]) for r in siblings]
            expected["changed_team"] += any(p != (row["initial"],row["final"]) for p in pairs)
            expected["same_input_other_case"] += (row["initial"],row["final"]) in pairs
            expected["stale_selection"] += row["selected"] != [row["ordinal"],row["group"]]
        self.assertEqual(expected, doc["rejected"])
        self.assertEqual(expected, dict(changed_team=203, same_input_other_case=60, stale_selection=60))

    def test_every_reopen_preserves_the_pre_offer_bytes(self):
        for name,row in self.records.items():
            with self.subTest(name=name), lab._Trial(name) as trial:
                root = Path(trial.temp.name)
                self.assertEqual(root.resolve(), trial.store.root)
                before = trial.last
                with patch.object(type(trial.store), "save", side_effect=AssertionError("unsafe write")):
                    goal = "handoff_refused" if row["stop"] == lab.audit.TRANSFER else "empty_return_refused"
                    self.assertEqual(trial.apply(row),goal)
                    trial.reopen()
                    self.assertEqual(trial.store.load(lab.SLOT),before)
                    self.assertEqual(lab._post(trial.state),row["before"])
                    self.assertEqual(trial.apply(row),"closed")
            self.assertFalse(root.exists())

    def test_inspected_position_does_not_authorize_transfer(self):
        name,row = next((n,r) for n,r in self.records.items() if r["inspected"])
        with lab._Trial(name) as trial:
            for change in (dict(inspected=[]), dict(inspected=[True]), dict(initial=[]), dict(final=[]),
                           dict(stop="return"), dict(post=row["before"]), dict(transfer=True)):
                self.assertEqual(trial.apply(dict(row,**change)),"unexpected")
            self.assertEqual(trial.index,0)
            self.assertEqual(trial.apply(row),"handoff_refused")

    def test_empty_team_return_cannot_reuse_an_old_choice(self):
        name,row = next((n,r) for n,r in self.records.items() if r["stop"] == "return")
        self.assertEqual(row["final"],[])
        with lab._Trial(name) as trial:
            old = dict(row,selected=[row["ordinal"],row["group"]])
            self.assertEqual(trial.apply(old),"unexpected")
            self.assertEqual(trial.apply(dict(row,final=row["initial"])),"unexpected")
            self.assertEqual(trial.apply(row),"empty_return_refused")

    def test_same_actor_and_team_do_not_authorize_a_different_case(self):
        first,second = next((i,j) for i,r in self.records.items() for j,s in self.records.items()
                            if i != j and lab._key(r) == lab._key(s) and r["initial"] == s["initial"]
                            and r["before"] == s["before"] and r["final"] == s["final"])
        with lab._Trial(first) as a, lab._Trial(second) as b:
            self.assertEqual(a.state,b.state)
            self.assertNotEqual(a.last,b.last)
            self.assertEqual(a.apply(self.records[second]),"unexpected")
            a.store.save(lab.SLOT,b.last)
            with self.assertRaises(ValueError):
                a.reopen()

    def test_missing_or_relabelled_source_is_rejected(self):
        rows = list(self.records.values())
        for changed in (rows[:-1], rows+rows[:1]):
            with self.assertRaises(ValueError):
                lab._build(changed)
        for change in (dict(before=[]), dict(group=True), dict(section=""), dict(ordinal=None),
                       dict(initial=[[0, 0, 0]]), dict(inspected=[True]), dict(results=[0]),
                       dict(case="foreign"), dict(post=rows[0]["before"])):
            changed = deepcopy(rows)
            changed[0].update(change)
            with self.assertRaises(ValueError):
                lab._build(changed)


if __name__ == "__main__":
    unittest.main()
