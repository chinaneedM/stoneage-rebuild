from collections import Counter
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_keyword_competing_lab as guard


class CompetingSaveProfiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = guard._records()
        cls.entries = guard.audit.report()["entries"]

    def test_group_and_terminal_coverage(self):
        doc = guard.report()
        self.assertEqual(doc["source"],guard.audit.BLOB)
        self.assertEqual((doc["sections"],doc["groups"],doc["profiles"]),(18,72,144))
        self.assertEqual(doc["counts"],dict(cancelled=72,service_refused=42,debit_refused=30))
        self.assertEqual(doc["substitutions_rejected"],
                         dict(opposite_reply=144,sibling_group=132,same_selection=130,same_section_digest=36))
        self.assertFalse(any(doc["limits"].values()))

    def test_no_writes_after_initial_fixture(self):
        for name,record in self.records.items():
            with self.subTest(name=name),guard._Trial(name) as trial:
                root = Path(trial.temp.name)
                self.assertEqual(trial.store.root,root.resolve())
                before = trial.last.encode("utf-8")
                with patch.object(type(trial.store),"save",side_effect=AssertionError("unsafe save")):
                    self.assertEqual(trial.apply(record),trial.plan[0][1])
                    trial.reopen()
                    self.assertEqual(guard._post(trial.state),record["before"])
                    self.assertEqual(trial.store.load(guard.SLOT).encode("utf-8"),before)
                    self.assertEqual(trial.apply(record),"closed")
            self.assertFalse(root.exists())

    def test_opposite_reply_sibling_and_duplicate_selection_rejected(self):
        rejected = Counter()
        for name,record in self.records.items():
            if record["branch"]!="confirm":
                continue
            with guard._Trial(name) as trial:
                for key,foreign in guard._peers(name,self.records).items():
                    self.assertEqual(trial.apply(foreign),"unexpected")
                    self.assertEqual(trial.index,0)
                    rejected[key] += 1
                self.assertEqual(trial.apply(record),trial.plan[0][1])
        self.assertEqual(rejected,dict(opposite_reply=72,sibling_group=66,same_selection=65,
                                       same_section_digest=18))

    def test_partial_service_cannot_be_relabelled_a_success(self):
        name,row = next((n,r) for n,r in self.records.items() if r["branch"]=="confirm" and r["width"]==7)
        self.assertEqual(row["outcome"]["post"][0],[])
        with guard._Trial(name) as trial:
            for changes in (dict(stop="return",outer=1),dict(grant=1),dict(post=row["before"]),
                            dict(credit=[1],inserted=[5]),dict(cleared=[])):
                bad = deepcopy(row)
                bad["outcome"].update(changes)
                self.assertEqual(trial.apply(bad),"unexpected")
            self.assertEqual(trial.apply(row),"service_refused")
            trial.reopen()
            self.assertEqual(guard._post(trial.state),row["before"])

    def test_debit_return_does_not_publish_an_empty_bag(self):
        count = 0
        for name,row in self.records.items():
            if row["branch"]!="confirm" or row["width"]==7:
                continue
            with guard._Trial(name) as trial:
                self.assertEqual(row["outcome"]["outer"],1)
                self.assertEqual(row["outcome"]["cleared"],[5])
                self.assertEqual(trial.apply(row),"debit_refused")
                trial.reopen()
                self.assertEqual(guard._post(trial.state)[0],row["before"][0])
                count += 1
        self.assertEqual(count,30)

    def test_foreign_slot_with_matching_inventory_is_not_accepted(self):
        with guard._Trial("0-confirm") as a,guard._Trial("0-decline") as b:
            self.assertEqual(a.state,b.state)
            self.assertNotEqual(a.last,b.last)
            a.store.save(guard.SLOT,b.last)
            with self.assertRaises(ValueError):
                a.reopen()
            with self.assertRaises(ValueError):
                a.apply(self.records["0-confirm"])

    def test_source_identity_and_missing_groups(self):
        for key,value in (("group",True),("section",""),("before",[[],[],[],1,20]),
                          ("debit",True),("groups",[])):
            entries = deepcopy(self.entries)
            entries[0][key] = value
            with self.assertRaises(ValueError):
                guard._build(entries)
        with self.assertRaises(ValueError):
            guard._build(self.entries[:-1])
        with self.assertRaises(ValueError):
            guard._build(self.entries+self.entries[:1])


if __name__=="__main__":
    unittest.main()
