from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_issue_order as order


class IssueOrderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = order.report()
        cls.cases = {(f, b, case): (hits, first) for f, b, case, hits, first in cls.doc["rows"]}

    def test_direct_talk_stops_before_connection(self):
        self.assertEqual(self.doc["issuers"], [[3014, 14, 16], [4014, 17, 19]])
        self.assertEqual(self.doc["direct_talk_stops"], 2)
        self.assertEqual(self.doc["boundary"], "before_connection_call")
        self.assertEqual(self.doc["caller_condition_checks"], 0)
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertIsNone(self.doc["selected"])

    def test_independent_reader_and_condition_scope(self):
        self.assertEqual(self.doc["reader_block_numbers"], list(range(2, 9)))
        self.assertEqual(self.doc["comparison_order"], list(range(1, 8)))
        self.assertEqual(self.doc["independent_message_checks"], 14)
        self.assertEqual(len(self.cases), 36)
        self.assertEqual(self.doc["independent_predicates"], 252)
        self.assertEqual(self.doc["multiple"], 14)
        self.assertEqual(self.doc["unmatched"], 4)

    def test_two_true_conditions_keep_the_later_match_visible(self):
        for birth in (3, 4):
            for case in order.handoff.CASES[:7]:
                self.assertEqual(self.cases[3014, birth, case], ([1], 1))
                self.assertEqual(self.cases[4014, birth, case], ([1, 4], 1))
        self.assertEqual(self.doc["columns"][-1], "first_true_if_scanned")

    def test_issuer_controls_do_not_claim_a_default_grant(self):
        for floor in (3014, 4014):
            for birth in (3, 4):
                self.assertEqual(self.cases[floor, birth, "courier_2624"], ([4], 4))
                self.assertEqual(self.cases[floor, birth, "courier_2625"], ([], None))

    def test_reject_swapped_priority_dropped_hits_or_missing_reads(self):
        expected = self.doc["rows"]
        with self.assertRaises(ValueError):
            order._check("missing", expected, expected)
        for values in (([1, 4], 4), ([1], 1), ([4, 1], 4)):
            rows = deepcopy(expected)
            entry = next(r for r in rows if len(r[3]) == 2)
            entry[3:] = values
            with self.assertRaises(ValueError):
                order._check(order.TRACE, rows, expected)

    def test_reject_different_caller_and_session_claims(self):
        with self.assertRaises(ValueError):
            order._flow([dict(symbol=order.TALK, instructions=[])])
        prior = order.handoff.report()
        prior["selected"] = 1
        with patch.object(order.handoff, "report", return_value=prior), self.assertRaises(ValueError):
            order.report()


if __name__ == "__main__":
    unittest.main()
