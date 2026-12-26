from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_message_keywords_lab as guard


def _cases(tag, goal=None):
    for name, (_, ((text, expected),)) in guard._plans().items():
        row = json.loads(text)
        if row["tag"] == tag and (goal is None or expected == goal):
            yield name, row


class KeywordSaveTests(unittest.TestCase):
    def test_scope(self):
        report = guard.report()
        self.assertEqual(report["profiles"], 312)
        self.assertEqual(report["counts"], dict(exchange_refused=192, unchanged=120))
        self.assertEqual([report[k] for k in ("two_for_one", "already_held", "full_bag")], [48, 48, 48])
        self.assertFalse(any(report["limits"].values()))

    def test_full_bag_slot_reuse_does_not_overwrite_the_fixture(self):
        cases = list(_cases("full", "exchange_refused"))
        self.assertEqual(len(cases), 48)
        for name, row in cases:
            with guard._Trial(name) as trial:
                opening = row["opening"]
                self.assertEqual(opening["cleared"], [5])
                self.assertEqual(opening["inserted"], [5])
                self.assertEqual(opening["before"][0][1:], opening["post"][0][1:])
                self.assertEqual(trial.apply(row), "exchange_refused")
                trial.reopen()
                self.assertEqual(trial.state.ids[0], row["debit_id"])
                self.assertEqual(len(trial.state.ids), 15)

    def test_no_save_reopen_or_replay_can_publish_a_change(self):
        for name, (_, ((text, goal),)) in guard._plans().items():
            with self.subTest(name=name), guard._Trial(name) as trial:
                row = json.loads(text)
                before = trial.store.load(guard.SLOT)
                with patch.object(type(trial.store), "save", side_effect=AssertionError("unsafe write")):
                    self.assertEqual(trial.apply(dict(row, reply=4)), "unexpected")
                    self.assertEqual(trial.apply(row), goal)
                    trial.reopen()
                    self.assertEqual(guard._post(trial.state), row["opening"]["before"])
                    self.assertEqual(before, trial.store.load(guard.SLOT))
                    self.assertEqual(trial.apply(row), "closed")

    def test_two_materials_for_one_credit_never_reach_storage(self):
        cases = list(_cases("extra", "exchange_refused"))
        self.assertEqual(len(cases), 48)
        for name, row in cases:
            with guard._Trial(name) as trial:
                effect = row["opening"]
                self.assertEqual(sorted(effect["cleared"]), [5, 6])
                self.assertEqual(effect["post"][0], [[5, row["credit_id"]]])
                self.assertEqual(trial.apply(row), "exchange_refused")
                trial.reopen()
                self.assertEqual(trial.state.ids, (row["debit_id"],)*2)

    def test_existing_credit_survives_without_a_duplicate(self):
        cases = list(_cases("held", "exchange_refused"))
        self.assertEqual(len(cases), 48)
        for name, row in cases:
            with guard._Trial(name) as trial:
                self.assertEqual([n for _, n in row["opening"]["post"][0]].count(row["credit_id"]), 2)
                self.assertEqual(trial.apply(row), "exchange_refused")
                trial.reopen()
                self.assertEqual(trial.state.ids.count(row["credit_id"]), 1)
                self.assertEqual(trial.state.ids.count(row["debit_id"]), 1)

    def test_empty_keyword_cannot_be_relabelled_as_the_matching_input(self):
        empty = {(q["script"], q["ordinal"]): q for _, q in _cases("empty")}
        name, primary = next(_cases("primary", "exchange_refused"))
        other = empty[primary["script"], primary["ordinal"]]
        self.assertEqual(other["opening"]["before"], primary["opening"]["before"])
        altered = dict(other, tag="primary")
        with guard._Trial(name) as trial:
            self.assertEqual(trial.apply(altered), "unexpected")
            self.assertEqual(trial.apply(other), "unexpected")
            trial.reopen()
            self.assertEqual(trial.apply(primary), "exchange_refused")

    def test_invented_slot_or_partial_effect_is_rejected(self):
        name, row = next(_cases("extra", "exchange_refused"))
        with guard._Trial(name) as trial:
            for field, value in (("inserted", [6]), ("cleared", [5]), ("credit", []), ("stop", "_rand")):
                altered = deepcopy(row)
                altered["opening"][field] = value
                self.assertEqual(trial.apply(altered), "unexpected")
                with self.assertRaises(ValueError):
                    trial.classify(altered, trial.state)
            trial.reopen()
            self.assertEqual(trial.index, 0)

    def test_missing_material_never_turns_a_fallback_into_a_trade(self):
        missing = list(_cases("missing", "unchanged"))
        self.assertEqual(len(missing), 48)
        self.assertTrue(any(r["opening"]["header"] is None for _, r in missing))
        for _, record in missing:
            row = record["opening"]
            self.assertFalse(row["cleared"] or row["inserted"])
            self.assertEqual(row["before"], row["post"])

    def test_completion_flag_controls_keep_the_material(self):
        for tag in ("with17", "with17_empty"):
            controls = list(_cases(tag, "unchanged"))
            self.assertEqual(len(controls), 12)
            for name, row in controls:
                with guard._Trial(name) as trial:
                    self.assertEqual(trial.apply(row), "unchanged")
                    trial.reopen()
                    self.assertEqual(trial.state.end, (17,))
                    self.assertEqual(trial.state.ids, (row["debit_id"],))

    def test_foreign_fixture_is_not_a_retry(self):
        with guard._Trial("input-0") as a, guard._Trial("input-1") as b:
            a.store.save(guard.SLOT, b.last)
            with self.assertRaises(ValueError):
                a.reopen()


if __name__ == "__main__":
    unittest.main()
