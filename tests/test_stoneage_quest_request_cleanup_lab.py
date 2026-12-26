from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_cleanup_lab as lab


class CleanupSaveProfiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(lab.audit, "sources", side_effect=AssertionError("private input")):
            cls.profiles = lab._plans()
        cls.first = {n:json.loads(p[0][0]) for n, (_,p) in cls.profiles.items()}

    def test_all_recorded_forks_without_double_counting_openings(self):
        report = lab.report()
        self.assertEqual(report["source"], lab.audit.BLOB)
        self.assertEqual((report["sections"],report["groups"],report["profiles"]), (5,7,40))
        self.assertEqual(Counter(r["fork"] for r in self.first.values()),
                         dict(confirm=14,decline=14,without_flag=7,with_item=5))
        self.assertEqual(report["counts"], dict(clear_refused=14,cancelled=14,notice=12,closed_notice=12,
                                                random_refused=11,redirected=1))
        self.assertEqual(report["rejected"], dict(other_script=40,changed_flag=40,
                                                  original_confirm=12,replayed=64))
        self.assertFalse(any(report["limits"].values()))

    def test_no_second_save_and_exact_restoration_after_every_callback(self):
        for name, (state, plan) in self.profiles.items():
            with self.subTest(name=name), lab._Trial(name) as trial:
                root = Path(trial.temp.name)
                self.assertEqual(trial.store.root, root.resolve())
                initial = trial.last.encode()
                with patch.object(type(trial.store), "save", side_effect=AssertionError("unsafe write")):
                    for text, goal in plan:
                        record = json.loads(text)
                        self.assertEqual(record["before"], lab._post(state))
                        self.assertEqual(trial.apply(record), goal)
                        trial.reopen()
                        self.assertEqual(trial.state, state)
                        self.assertEqual(trial.store.load(lab.SLOT).encode(), initial)
                    self.assertEqual(trial.apply(self.first[name]), "closed")
            self.assertFalse(root.exists())

    def test_clear_is_a_stop_not_an_active_flag_write_or_completed_operation(self):
        for name, record in self.first.items():
            if record["fork"] != "confirm":
                continue
            with self.subTest(name=name), lab._Trial(name) as trial:
                self.assertEqual(record["callback"][4:], ["_NPC_NowEndEventSetFlgCls",record["flag"],[]])
                for index, value in ((4,"_NPC_NowEventSetFlgCls"),(4,"return"),(5,6),
                                     (6,[["clear",record["flag"]]]),(3,[0,1,231])):
                    malformed = deepcopy(record)
                    malformed["callback"][index] = value
                    with self.assertRaises(ValueError):
                        lab._classify(malformed,trial.state)
                    self.assertEqual(trial.apply(malformed), "unexpected")
                self.assertEqual(trial.index, 0)
                self.assertEqual(trial.apply(record), "clear_refused")
                self.assertIn(record["flag"],trial.state.end)

    def test_changed_preconditions_do_not_reuse_confirmation(self):
        for name, record in self.first.items():
            if record["fork"] not in ("without_flag","with_item"):
                continue
            with self.subTest(name=name), lab._Trial(name) as trial:
                self.assertNotEqual(record["before"], record["offered"])
                stale = next(r for r in self.first.values() if r["script"] == record["script"]
                             and r["field30"] == record["field30"] and r["guarded"]
                             and r["fork"] == "confirm")
                self.assertEqual(stale["opening"],record["opening"])
                self.assertEqual(trial.apply(stale), "unexpected")
                self.assertEqual(trial.apply(dict(stale,before=record["before"])), "unexpected")
                close, fresh = [json.loads(text) for text,_ in trial.plan[1:]]
                self.assertEqual(trial.apply(close), "unexpected")
                self.assertEqual(trial.apply(record), "notice")
                self.assertEqual(trial.apply(fresh), "unexpected")
                self.assertEqual(trial.apply(close), "closed_notice")
                self.assertEqual(trial.apply(stale), "unexpected")
                self.assertEqual(trial.apply(fresh), trial.plan[-1][1])

    def test_identical_snapshot_fields_cannot_authorize_another_branch(self):
        pairs = 0
        for name, row in self.first.items():
            if row["flag"] != 2:
                continue
            sibling = next(n for n, r in self.first.items() if r["script"] == row["script"]
                           and r["fork"] == row["fork"] and r["guarded"] == row["guarded"]
                           and r["field30"] != row["field30"])
            with lab._Trial(name) as trial, lab._Trial(sibling) as other:
                self.assertEqual(trial.state, other.state)
                self.assertEqual(trial.apply(self.first[sibling]), "unexpected")
                self.assertEqual(trial.apply(dict(row,field30=self.first[sibling]["field30"])), "unexpected")
                trial.store.save(lab.SLOT,other.last)
                with self.assertRaises(ValueError):
                    trial.reopen()
                with self.assertRaises(ValueError):
                    trial.apply(row)
                pairs += 1
        self.assertEqual(pairs, 24)

    def test_receipt_substitution_rejected_even_with_updated_entry_digest(self):
        doc = lab.audit.report()
        doc["entries"][0]["cases"][0]["phases"]["confirm"][4] = "_NPC_NowEventSetFlgCls"
        doc["entries_sha256"] = lab.audit.digest(doc["entries"])
        with self.assertRaises(ValueError):
            lab._build(doc)


if __name__ == "__main__":
    unittest.main()
