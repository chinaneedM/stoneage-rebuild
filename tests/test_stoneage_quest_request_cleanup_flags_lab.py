from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_cleanup_flags_lab as lab


class CleanupFlagSaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(lab.prior.audit, "sources", side_effect=AssertionError("private input")):
            cls.records = {n:json.loads(plan[0][0]) for n,(_,plan) in lab._plans().items()}

    def test_only_end_flag_inputs_get_profiles(self):
        doc = lab.report()
        self.assertEqual((doc["profiles"],len(lab._originals())), (28,14))
        self.assertEqual(doc["counts"], dict(simulated_accept_refused=14, simulated_failure_refused=14))
        self.assertEqual(doc["rejected"], dict(overlap=112, other_result=28, native_stop=28))
        self.assertFalse(any(doc["limits"].values()))

    def test_neither_result_can_replace_the_preconfirmation_save(self):
        for name, record in self.records.items():
            src = record["origin"]
            with self.subTest(name=name), lab._Trial(name) as trial:
                root = Path(trial.temp.name)
                self.assertEqual(trial.store.root, root.resolve())
                before = trial.last
                with patch.object(type(trial.store),"save",side_effect=AssertionError("unsafe write")):
                    self.assertEqual(trial.apply(record),trial.plan[0][1])
                    trial.reopen()
                    self.assertEqual(trial.store.load(lab.SLOT),before)
                    self.assertEqual(lab.prior._post(trial.state),src["before"])
                    self.assertIn(src["flag"],trial.state.end)
                    self.assertNotIn(src["flag"],trial.state.now)
                    if src["guarded"]:
                        self.assertEqual(trial.state.ids,(2479,))
                        self.assertEqual(trial.state.now,(6,))
                        self.assertIn(17,trial.state.end)
                    self.assertEqual(trial.apply(record),"closed")
            self.assertFalse(root.exists())

    def test_overlap_cases_cannot_be_relabelled_as_single_writes(self):
        for name, variants in lab._profiles()[1].items():
            with lab._Trial(name) as trial:
                for text in variants:
                    record = json.loads(text)
                    self.assertEqual(trial.apply(record), "unexpected")
                    with self.assertRaises(ValueError):
                        lab._classify(record, trial.state)
                self.assertEqual(trial.index,0)

    def test_reject_modified_write_status_or_converted_native_call(self):
        name, record = next((n,r) for n,r in self.records.items()
                            if r["mode"] == "accept_end" and r["origin"]["guarded"])
        with lab._Trial(name) as trial:
            for index in range(4):
                bad = deepcopy(record)
                if index == 0:
                    bad["trial"]["after"][1] = []
                elif index == 1:
                    bad["trial"]["writes"] = [["end",True]]
                elif index == 2:
                    bad["origin"]["callback"][4] = "return"
                else:
                    bad["trial"]["writes"] = [["now",1]]
                with self.assertRaises(ValueError):
                    lab._classify(bad,trial.state)
                self.assertEqual(trial.apply(bad),"unexpected")
            self.assertEqual(trial.index,0)

    def test_identical_inputs_still_require_correct_field30_and_profile(self):
        first = next(n for n,r in self.records.items()
                     if r["origin"]["field30"] == 1 and r["mode"] == "accept_end" and r["origin"]["guarded"])
        other = next(n for n,r in self.records.items()
                     if r["origin"]["field30"] == 8 and r["mode"] == "accept_end" and r["origin"]["guarded"])
        with lab._Trial(first) as a, lab._Trial(other) as b:
            self.assertEqual(a.state,b.state)
            self.assertEqual(a.apply(self.records[other]),"unexpected")
            a.store.save(lab.SLOT,b.last)
            with self.assertRaises(ValueError):
                a.reopen()

    def test_no_missing_or_duplicate_cases(self):
        entries = lab.audit.report()["entries"]
        for altered in (entries[:-1], entries+entries[:1]):
            with self.assertRaises(ValueError):
                lab._build(altered)
        changed = deepcopy(entries)
        del changed[0]["trials"]["refuse_second"]
        with self.assertRaises(ValueError):
            lab._build(changed)


if __name__ == "__main__":
    unittest.main()
