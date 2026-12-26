from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_cleanup_revisit_lab as lab


class RevisitSaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(lab.audit, "sources", side_effect=AssertionError("unexpected private read")):
            cls.plans = lab._plans()
        cls.base = next(iter(lab.guard._originals().values()))[2]

    def test_all_callbacks_and_equal_notice_substitutions(self):
        doc = lab.report()
        self.assertEqual((doc["profiles"],doc["callbacks"],doc["same_notice_rejected"]), (56,224,168))
        self.assertEqual(doc["counts"]["conflict_refused"], 28)
        self.assertEqual(doc["counts"]["consistent_refused"], 28)
        self.assertFalse(any(doc["limits"].values()))

    def test_reopen_after_every_stage_and_never_publish(self):
        for name,(state,plan) in self.plans.items():
            with self.subTest(name=name), lab._Trial(name) as trial:
                root = Path(trial.temp.name)
                self.assertEqual(root.resolve(),trial.store.root)
                initial = trial.last
                with patch.object(type(trial.store),"save",side_effect=AssertionError("second save")):
                    for text,goal in plan:
                        r = json.loads(text)
                        self.assertEqual(trial.apply(r),goal)
                        trial.reopen()
                        self.assertEqual(trial.store.load(lab.SLOT),initial)
                        self.assertEqual(trial.state,state)
                        self.assertEqual(lab.guard.prior._post(state), r["origin"]["before"])
                        self.assertIn(r["origin"]["flag"],trial.state.end)
                    self.assertEqual(trial.apply(r),"closed")
            self.assertFalse(root.exists())

    def test_conflicts_keep_original_flag_regardless_of_readback(self):
        for mode,label in (("ack_without_write","offer_repeated"),("write_without_ack","fallback_refused")):
            name = self.base+"-"+mode
            with lab._Trial(name) as trial:
                rows = [json.loads(t) for t,_ in trial.plan]
                self.assertEqual(trial.apply(rows[0]),"offer")
                self.assertEqual(trial.apply(rows[3]),"unexpected")
                self.assertEqual(trial.apply(rows[1]),"conflict_refused")
                self.assertEqual(trial.apply(rows[2]),"notice_closed")
                self.assertEqual(trial.apply(rows[3]),label)
                self.assertIn(rows[1]["origin"]["flag"],trial.state.end)

    def test_same_notice_cannot_change_readback_or_source(self):
        with lab._Trial(self.base+"-accept") as trial:
            opened, notice = [json.loads(t) for t,_ in trial.plan[:2]]
            trial.apply(opened)
            other = json.loads(self.plans[self.base+"-ack_without_write"][1][1][0])
            self.assertEqual(notice["scan"][:6], other["scan"][:6])
            self.assertNotEqual(notice["scan"][6], other["scan"][6])
            bad = deepcopy(notice)
            bad["origin"]["section"] = "0"*64
            for foreign in (other, bad, dict(notice,result=other["result"]), dict(notice,scan=other["scan"])):
                self.assertEqual(trial.apply(foreign),"unexpected")
                self.assertEqual(trial.index,1)
            self.assertEqual(trial.apply(notice),"consistent_refused")

    def test_foreign_preconfirmation_profile_rejected(self):
        with lab._Trial(self.base+"-refuse") as a, lab._Trial(self.base+"-write_without_ack") as b:
            self.assertEqual(a.state,b.state)
            a.store.save(lab.SLOT,b.last)
            with self.assertRaises(ValueError):
                a.reopen()

    def test_receipt_order_and_result_binding(self):
        doc,rows = lab.audit.collect()
        rows[0]["outcomes"]["accept"]["stored"] = False
        with self.assertRaises(ValueError):
            lab._build(doc,rows)
        doc["entries_sha256"] = lab.audit.digest(rows)
        with self.assertRaises(ValueError):
            lab._build(doc,rows)


if __name__ == "__main__":
    unittest.main()
