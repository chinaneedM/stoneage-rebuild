from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_other_debits_lab as guard


def record(name):
    return json.loads(guard._plans()[name][1][0][0])


class MaterialSaveProfiles(unittest.TestCase):
    def test_forks_and_outcomes(self):
        doc = guard.report()
        self.assertEqual(doc["source"],guard.audit.BLOB)
        self.assertEqual(doc["profiles"],98)
        self.assertEqual(doc["outcomes"],dict(cancelled=46,redirect=6,lost_condition=8,
                                              incomplete=15,missing_debit=23))
        self.assertEqual(doc["retained_materials_by_grant_count"],{"0":6,"1":5,"2":4,"3":23})
        self.assertFalse(any(doc["limits"].values()))

    def test_never_write_a_callback_result(self):
        for name,(initial,plan) in guard._plans().items():
            with self.subTest(name=name),guard._Trial(name) as trial:
                directory = Path(trial.temp.name)
                self.assertEqual(trial.store.root,directory.resolve())
                before = trial.store.load(guard.lab.SLOT)
                row = record(name)
                with patch.object(type(trial.store),"save",side_effect=AssertionError("unsafe publication")):
                    self.assertEqual(trial.apply(dict(row,verified=True)),"unexpected")
                    self.assertEqual(trial.index,0)
                    self.assertEqual(trial.apply(row),plan[0][1])
                    trial.reopen()
                    self.assertEqual(trial.apply(row),"closed")
                    self.assertEqual((trial.last,trial.state),(before,initial))
                    self.assertEqual(trial.store.load(guard.lab.SLOT),before)
            self.assertFalse(directory.exists())

    def test_refuse_even_a_full_grant_and_reasserted_success(self):
        with guard._Trial("active") as trial:
            row = record("active")
            self.assertEqual(row["row"]["effects"]["returns"]["EventDelItem"],[1])
            self.assertEqual(len(row["row"]["inserted"]),3)
            for key,value in (("cleared",[5]),("changes",[]),("decline",1),("post",row["row"]["cancel_post"])):
                wrong = deepcopy(row)
                wrong["row"][key] = value
                self.assertEqual(trial.apply(wrong),"unexpected")
            self.assertEqual(trial.apply(row),"missing_debit")
            trial.reopen()
            self.assertEqual(trial.state.now,(53,))
            self.assertEqual(trial.state.end,())
            self.assertEqual(trial.state.ids,guard.audit.UNION)
            self.assertEqual(trial.state.field17,20)

    def test_same_effects_do_not_identify_the_input(self):
        a,b = "drop-1-2702","drop-2-2702"
        correct,foreign = record(a),record(b)
        self.assertEqual(correct["row"],foreign["row"])
        with guard._Trial(a) as trial:
            self.assertEqual(trial.apply(foreign),"unexpected")
            foreign["input"]["tag"] = a
            self.assertEqual(trial.apply(foreign),"unexpected")
            self.assertEqual(trial.apply(record("cancel-"+a)),"unexpected")
            self.assertEqual(trial.apply(correct),"missing_debit")
            trial.reopen()
            self.assertIn(2702,trial.state.ids)

    def test_external_loss_and_cancel_are_separate(self):
        for phase in (1,2):
            for item in guard.audit.REQUIRED:
                tag = f"drop-{phase}-{item}"
                for name,other,reason in ((tag,"cancel-"+tag,"lost_condition"),("cancel-"+tag,tag,"cancelled")):
                    with guard._Trial(name) as trial:
                        self.assertEqual(trial.apply(record(other)),"unexpected")
                        self.assertEqual(trial.apply(record(name)),reason)
                        trial.reopen()
                        self.assertEqual(trial.state.ids,guard.audit.UNION)

    def test_foreign_slots_and_missing_evidence(self):
        with self.assertRaises(ValueError):
            guard._Trial("no-source")
        with guard._Trial("union") as first,guard._Trial("cancel-union") as second:
            self.assertEqual(first.state,second.state)
            first.store.save(guard.lab.SLOT,second.last)
            with self.assertRaises(ValueError):
                first.reopen()
            with self.assertRaises(ValueError):
                first.apply(record("union"))
            self.assertEqual(first.index,0)


if __name__=="__main__":
    unittest.main()
