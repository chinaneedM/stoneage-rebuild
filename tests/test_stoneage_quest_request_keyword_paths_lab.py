from collections import Counter
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_keyword_paths_lab as guard


class KeywordPathProfiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = guard.paths.report()["entries"]
        cls.plans = guard._plans()

    def test_counts_and_limits(self):
        doc = guard.report()
        self.assertEqual(doc["source"],guard.paths.BLOB)
        self.assertEqual((doc["starts"],doc["steps"],doc["profiles"]),(4,48,100))
        self.assertEqual(doc["cross_step_rejected"],100)
        self.assertEqual(doc["counts"],dict(exchange_refused=71,unchanged=25,service_refused=4))
        self.assertFalse(any(doc["limits"].values()))

    def test_every_step_reopens_before_without_saving_its_output(self):
        outcomes = Counter()
        for name,(state,plan) in self.plans.items():
            with self.subTest(name=name),guard._Trial(name) as trial:
                root = Path(trial.temp.name)
                self.assertEqual(trial.store.root,root.resolve())
                payload = trial.last.encode("utf-8")
                record = guard._record(name)
                with patch.object(type(trial.store),"save",side_effect=AssertionError("unsafe write")):
                    trial.reopen()
                    self.assertEqual(guard._post(trial.state),record["before"])
                    self.assertEqual(trial.apply(record),plan[0][1])
                    trial.reopen()
                    self.assertEqual(trial.state,state)
                    self.assertEqual(trial.store.load(guard.SLOT).encode("utf-8"),payload)
                    self.assertEqual(trial.apply(record),"closed")
                    outcomes[plan[0][1]] += 1
            self.assertFalse(root.exists())
        self.assertEqual(sum(outcomes.values()),100)

    def test_same_input_different_option_and_next_step_are_rejected(self):
        for k in range(4):
            for step in range(12):
                first = guard._name(k,step,0)
                sibling = guard._name(k,step,1)
                next_name = guard._name(k,step+1,0 if step<11 else None)
                a,b,c = map(guard._record,(first,sibling,next_name))
                self.assertEqual(a["before"],b["before"])
                self.assertEqual(c["before"],self.entries[k]["steps"][step]["post"])
                with guard._Trial(first) as trial:
                    self.assertEqual(trial.apply(b),"unexpected")
                    self.assertEqual(trial.apply(c),"unexpected")
                    self.assertEqual(trial.apply(dict(a,opening=b["opening"])),"unexpected")
                    self.assertEqual(trial.index,0)
                    self.assertEqual(trial.apply(a),trial.plan[0][1])

    def test_terminal_cannot_become_a_grant(self):
        for k in range(4):
            name = guard._name(k,12,None)
            row = guard._record(name)
            self.assertNotIn("post",row["opening"])
            changed = deepcopy(row)
            changed["opening"]["post"] = row["before"]
            with guard._Trial(name) as trial:
                self.assertEqual(trial.apply(changed),"unexpected")
                self.assertEqual(trial.apply(row),"service_refused")
                trial.reopen()
                self.assertEqual(guard._post(trial.state),row["before"])

    def test_tampered_handoff_rejected_before_creating_a_slot(self):
        for n in range(5):
            entries = deepcopy(self.entries)
            old = entries[0]["steps"][1]["before"]
            altered = deepcopy(old)
            altered[n] = ([[5,999]], [12], [101], 30, 42)[n]
            entries[0]["steps"][1]["before"] = altered
            with self.assertRaises(ValueError):
                guard._build(entries)

    def test_wrong_option_slot_or_start_identity(self):
        first = guard._name(0,0,0)
        sibling = guard._name(0,0,1)
        with guard._Trial(first) as a,guard._Trial(sibling) as b:
            self.assertEqual(a.state,b.state)
            self.assertNotEqual(a.last,b.last)
            record = guard._record(first)
            self.assertEqual(a.apply(dict(record,start=self.entries[1]["start"])),"unexpected")
            a.store.save(guard.SLOT,b.last)
            with self.assertRaises(ValueError):
                a.reopen()
            self.assertEqual(a.index,0)

    def test_same_step_rejects_bool_and_foreign_post(self):
        name = guard._name(0,0,0)
        row = guard._record(name)
        with guard._Trial(name) as trial:
            self.assertEqual(trial.apply(dict(row,step=False)),"unexpected")
            changed = deepcopy(row)
            changed["opening"]["post"] = self.entries[1]["steps"][2]["post"]
            self.assertEqual(trial.apply(changed),"unexpected")
            self.assertEqual(trial.index,0)


if __name__=="__main__":
    unittest.main()
