from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import Mock

from tools import stoneage_quest_request_minus_roster as r
from tools import stoneage_quest_request_uncertain as prior


class MinusRosterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = r.load_report()
        cls.rows = {(x["script"], x["ordinal"], x["group"]): x for x in cls.doc["entries"]}

    def test_exact_scope_and_missing_member_controls(self):
        s = self.doc["summary"]
        self.assertEqual([s[k] for k in ("scripts", "sections", "groups", "sections_selected")], [10, 48, 75, 46])
        self.assertEqual(len(self.rows), 75)
        self.assertNotIn(r.index.DAMAGED, {k[:2] for k in self.rows})
        self.assertEqual(Counter(row["status"] for row in self.rows.values()),
                         {"selected": 73, "service_stop": 2})
        self.assertEqual(Counter(row["short"]["status"] for row in self.rows.values()),
                         {"redirected": 52, "no_match": 23})
        self.assertFalse(any(self.doc["limits"].values()))

    def test_count_order_threshold_and_flags(self):
        sample = [["ITEM", "=", 10, None, 2], ["PET", ">", 6, 10, 2],
                  ["ITEM", "!=", 11, None, None], ["PET", "=", 9, 13, None],
                  ["LV", ">", 3, None, None], ["ENDEV", "=", 4, None, None]]
        state, members = r._vector(sample)
        self.assertEqual(state, r.Start((10, 10), end=(4,), level=4))
        self.assertEqual(members, ((10, 0, 7), (10, 0, 7), (13, 0, 9)))
        for bad in (["PET", ">", 0, 10, 6], ["PET", "<", 1, 10, None], ["PET", "=", 1, 10, True]):
            with self.assertRaises(ValueError):
                r._vector([bad])

    def test_physical_slice_gap_does_not_claim_a_redirect(self):
        path = "extra/event/M_3000"
        for i in (3, 4):
            row = self.rows[path, i, 1]
            self.assertEqual(row["physical_selected"], [i + 1, 1])
            self.assertEqual(row["selected"], [i, 1])
            self.assertEqual(row["status"], "selected")
            self.assertEqual(row["short"]["selected"], [-1, -1])
            self.assertEqual(row["short"]["stop"], "_rand")
        with self.assertRaises(ValueError):
            r._logical(path, [3, 1])

    def test_name_service_does_not_become_a_match(self):
        a, b = [self.rows["jaruga/event/kikukuev", i, 1] for i in (0, 1)]
        self.assertNotEqual(a["section"], b["section"])
        self.assertEqual(a["roster"], b["roster"])
        for row in (a, b):
            self.assertEqual(row["stop"], "_CHAR_getUseName")
            self.assertIsNone(row["selected"])
            self.assertIsNone(row["header"])
            self.assertEqual(row["short"]["selected"], [3, 1])

    def test_unreviewed_service_must_propagate_without_retry(self):
        probe = Mock()
        probe.start.return_value = ({}, {})
        probe.stage.side_effect = ValueError("unreviewed callback")
        with self.assertRaisesRegex(ValueError, "unreviewed callback"):
            r._open(probe, b"", ("jaruga/event/kikukuev", 0, 1), r.Start(), ((1, 0, 1),))
        probe.stage.assert_called_once_with(b"", {}, {})
        self.assertEqual(probe.roster, ())

    def test_notice_and_crosscheck_of_independent_opening(self):
        path = "jaruga/event/bait_03a2"
        self.assertEqual(self.rows[path, 5, 1]["header"], [0, 1, 231])
        self.assertEqual(self.rows[path, 0, 4]["short"]["selected"], [5, 1])
        row = self.rows["seimu/event/event02_1", 2, 1]
        witness = prior.load_report()["observations"]["offers35"]["223"]["both"]
        self.assertEqual([row["input"], row["selected"], row["header"]],
                         [witness["post"], witness["selected"], witness["header"]])

    def test_reject_substitution_of_identity_control_or_trace(self):
        for key, value in (("group", True), ("section", "0"*64), ("physical_selected", [1, 1]),
                           ("trace_sha256", "0"*64), ("header", [0, 1, 231])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                altered = deepcopy(self.doc)
                altered["entries"][0][key] = value
                r.verify(altered)
        altered = deepcopy(self.doc)
        altered["entries"][0]["short"]["selected"] = [0, 1]
        with self.assertRaises(ValueError):
            r.verify(altered)


if __name__ == "__main__":
    unittest.main()
