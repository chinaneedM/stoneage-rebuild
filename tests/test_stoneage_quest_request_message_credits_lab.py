from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_message_credits_lab as lab


def _profiles(**match):
    for name, (_, ((text, goal),)) in lab._plans().items():
        row = json.loads(text)
        if all(row[k] == v for k, v in match.items()):
            yield name, row, goal


class MessageCreditSaveTests(unittest.TestCase):
    def test_coverage(self):
        report = lab.report()
        self.assertEqual(report["profiles"], 100)
        self.assertEqual(report["counts"], dict(unchanged=38, credit_refused=60, credit_and_flag_refused=2))
        self.assertEqual(report["refused_slots"], 64)
        self.assertEqual(report["reassertions"], 14)
        self.assertFalse(any(report["limits"].values()))

    def test_no_publication_or_retry_after_reopen(self):
        for name, row, goal in _profiles():
            with self.subTest(name=name), lab._Trial(name) as trial:
                before = trial.store.load(lab.SLOT)
                with patch.object(type(trial.store), "save", side_effect=AssertionError("unexpected write")):
                    self.assertEqual(trial.apply(dict(row, reply=4)), "unexpected")
                    self.assertEqual(trial.apply(row), goal)
                    trial.reopen()
                    self.assertEqual(trial.store.load(lab.SLOT), before)
                    self.assertEqual(lab.audit._post(trial.state), row["input"])
                    self.assertEqual(trial.apply(row), "closed")

    def test_new_flag_and_offer_stay_out_of_the_reopened_snapshot(self):
        results = {}
        for name, row, _ in _profiles(script="quiz/equiz_02"):
            with lab._Trial(name) as trial:
                results[row["tag"]] = trial.apply(row)
                trial.reopen()
                self.assertEqual(trial.state.end, (44,))
                self.assertNotIn(47, trial.state.now)
                self.assertNotIn(2753, trial.state.ids)
        self.assertEqual(results, dict(primary="credit_and_flag_refused", one_free="credit_and_flag_refused",
                                       full="unchanged"))

    def test_equal_inventory_and_selector_do_not_authorize_another_section(self):
        a, b = list(_profiles(tag="primary", status="redirected"))
        self.assertEqual(a[1]["input"], b[1]["input"])
        self.assertEqual(a[1]["selected"], b[1]["selected"])
        self.assertNotEqual(a[1]["ordinal"], b[1]["ordinal"])
        with lab._Trial(a[0]) as trial:
            self.assertEqual(trial.apply(b[1]), "unexpected")
            trial.reopen()
            self.assertEqual(trial.apply(a[1]), "credit_refused")

    def test_preloaded_items_survive_without_the_target_credit(self):
        for name, row, _ in _profiles(tag="preloaded_primary"):
            with lab._Trial(name) as trial:
                self.assertEqual(trial.apply(row), "credit_refused")
                trial.reopen()
                self.assertEqual(lab.audit._post(trial.state), row["input"])
                self.assertNotIn(row["requested"][0], trial.state.ids)

    def test_two_free_slots_cannot_be_partially_applied(self):
        (name, row, _), = _profiles(tag="two_free")
        attempted = deepcopy(row)
        attempted["inserted"].pop()
        with lab._Trial(name) as trial:
            self.assertEqual(trial.apply(attempted), "unexpected")
            self.assertEqual(trial.apply(row), "credit_refused")
            trial.reopen()
            self.assertEqual(len(trial.state.ids), 13)
            self.assertNotIn(18544, trial.state.ids)

    def test_foreign_profile_cannot_replace_input(self):
        with lab._Trial("input-0") as first, lab._Trial("input-1") as second:
            first.store.save(lab.SLOT, second.last)
            with self.assertRaises(ValueError):
                first.reopen()


if __name__ == "__main__":
    unittest.main()
