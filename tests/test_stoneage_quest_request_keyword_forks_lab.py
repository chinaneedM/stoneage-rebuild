from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_keyword_forks_lab as lab


class CarriedAlternatives(unittest.TestCase):
    def test_marked_coverage(self):
        doc = lab.report()
        self.assertEqual(doc["profiles"], 144)
        self.assertEqual(doc["counts"], dict(cancelled=72, service_refused=42, debit_refused=30))
        self.assertEqual(doc["substitutions_rejected"], dict(unmarked=144, stripped=144))
        self.assertFalse(any(doc["limits"].values()))

    def test_restore_exact_input_and_never_save_an_outcome(self):
        for name, (state, ((text, goal),)) in lab._plans().items():
            record = json.loads(text)
            with self.subTest(name=name), lab._Trial(name) as trial:
                root = Path(trial.temp.name)
                before = trial.last
                with patch.object(type(trial.store), "save", side_effect=AssertionError("unsafe save")):
                    self.assertIn(state.end, ((2,), (17,)))
                    self.assertEqual(trial.apply(record), goal)
                    trial.reopen()
                    self.assertEqual(trial.store.load(lab.guard.SLOT), before)
                    self.assertEqual(trial.apply(record), "closed")
            self.assertFalse(root.exists())

    def test_reject_changed_origin_step_digest_and_post_flag(self):
        for name in ("0-confirm", "0-decline"):
            with lab._Trial(name) as trial:
                record = json.loads(trial.plan[0][0])
                bad = deepcopy(record)
                bad["outcome"]["post"][2] = []
                for changed in (bad, dict(record,start=[]), dict(record,step=0),
                                dict(record,observation_sha256="f"*64)):
                    self.assertEqual(trial.apply(changed), "unexpected")
                    self.assertEqual(trial.index, 0)
                self.assertEqual(trial.apply(record), trial.plan[0][1])

    def test_matching_item_and_branch_cannot_substitute_unmarked_snapshot(self):
        with lab._Trial("0-confirm") as marked, lab.guard._Trial("0-confirm") as plain:
            self.assertEqual(marked.state.ids, plain.state.ids)
            self.assertNotEqual(marked.state.end, plain.state.end)
            marked.store.save(lab.guard.SLOT, plain.last)
            with self.assertRaises(ValueError):
                marked.reopen()
            with self.assertRaises(ValueError):
                marked.apply(json.loads(marked.plan[0][0]))


if __name__ == "__main__":
    unittest.main()
