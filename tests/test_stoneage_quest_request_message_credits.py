from copy import deepcopy
import unittest
from unittest.mock import Mock

from tools import stoneage_quest_request_message_credits as audit


class MessageCreditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.load_report()
        cls.rows = audit.by_group()

    def test_all_declared_credit_groups_and_independent_trials(self):
        totals = self.doc["summary"]
        self.assertEqual([totals[k] for k in ("scripts", "sections", "groups", "observations")], [26, 28, 31, 100])
        self.assertEqual(list(self.rows), audit._keys(audit._blocks()))
        self.assertEqual([totals[k]["selected"] for k in ("primary", "target_cases")], [29, 31])
        self.assertEqual([totals[k]["target_insertions"] for k in ("primary", "target_cases")], [27, 29])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_full_bag_keeps_selection_separate_from_grant(self):
        for row in self.rows.values():
            for trial in (row, row["preloaded"]):
                if not trial:
                    continue
                full = trial["full"]
                self.assertEqual(full["selected"], trial["selected"])
                self.assertFalse(full["requested"] or full["inserted"] or full["ops"])
                self.assertEqual(full["post"], audit._post(audit._pad(audit._state(trial["input"]), 0)))
        self.assertEqual(self.doc["summary"]["one_free"]["inserted_slots"], 28)

    def test_prior_item_controls_select_the_two_later_targets(self):
        for ordinal, code, held in ((2, 18554, [18556]), (3, 18555, [18556, 18554])):
            row = self.rows[audit.TEAM, ordinal, 1]
            self.assertEqual(row["status"], "redirected")
            self.assertEqual(row["selected"], [1, 1])
            self.assertEqual(row["requested"], [18556])
            self.assertEqual(row["declared"], [code])
            control = row["preloaded"]
            self.assertEqual([n for slot, n in control["input"][0]], held)
            self.assertEqual(control["selected"], [ordinal, 1])
            self.assertEqual(control["requested"], [code])
            self.assertEqual(control["one_free"]["inserted"], [19])

    def test_two_insertions_require_two_free_slots_in_this_fixture(self):
        row = self.rows[audit.PAIR, 0, 1]
        self.assertEqual(row["declared"], [18544])
        self.assertEqual(row["requested"], [18544, 18544])
        self.assertEqual(row["inserted"], [5, 6])
        self.assertEqual(row["two_free"]["inserted"], [18, 19])
        self.assertEqual(row["one_free"]["header"], [0, 1, 231])
        self.assertEqual(row["one_free"]["requested"], [])

    def test_unchanged_initial_page_remains_unacknowledged(self):
        for j in (1, 2):
            row = self.rows[audit.WAIT, 4, j]
            for trial in (row, row["one_free"], row["full"]):
                self.assertEqual(trial["selected"], [4, j])
                self.assertEqual(trial["header"], [0, 32, 231])
                self.assertFalse(trial["requested"] or trial["inserted"] or trial["ops"])
            self.assertEqual(row["input"], row["post"])

    def test_flag_reassertions_are_distinct_from_the_new_flag(self):
        self.assertEqual(self.doc["summary"]["primary"]["takes"], 8)
        changes = [r for r in self.rows.values() if r["post"][1] != r["input"][1]]
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["script"], "quiz/equiz_02")
        self.assertEqual(changes[0]["post"][1], [47])
        self.assertTrue(changes[0]["roster"])
        self.assertEqual(changes[0]["full"]["post"][1], [])

    def test_unknown_boundary_stops_without_a_reply(self):
        probe = Mock()
        probe.start.return_value = ({}, {})
        probe.step.side_effect = ValueError("unknown service")
        with self.assertRaisesRegex(ValueError, "unknown service"):
            audit._open(probe, b"", ("test", 1, 1), audit.Start(), [[1, 0, 1]])
        probe.step.assert_called_once_with(b"", {}, {}, None, None, None)
        self.assertEqual(probe.roster, ())

    def test_reject_tampered_identity_outcome_and_scope(self):
        for key, value in (("group", True), ("section", "0"*64), ("trace_sha256", "0"*64),
                           ("selected", [1, 2]), ("inserted", []), ("preloaded", {})):
            altered = deepcopy(self.doc)
            altered["entries"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit.verify(altered)
        altered = deepcopy(self.doc)
        altered["entries"][0]["full"]["ops"] = [["create"]]
        with self.assertRaises(ValueError):
            audit.verify(altered)


if __name__ == "__main__":
    unittest.main()
