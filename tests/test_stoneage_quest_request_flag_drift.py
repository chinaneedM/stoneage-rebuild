"""Keep the measured response separate from eligibility to publish it."""
from collections import Counter
from unittest import TestCase
from unittest.mock import patch

from tools import stoneage_quest_request_flag_drift as drift


class FlagDriftTests(TestCase):
    def test_all_six_reply_positions(self):
        doc = drift.report(details=True)
        self.assertEqual(doc["cases"], 62)
        self.assertEqual(doc["observed"], {"no_grant": 32, "different_grant": 6, "original_grant": 24})
        self.assertEqual(doc["lab"], {"accepted": 6, "rejected": 56})
        by_page = Counter((name, page) for name, page, *_ in doc["entries"])
        self.assertEqual(by_page, {(drift.split.FIRST, i): 10 for i in range(1, 5)}
                         | {(drift.split.SECOND, i): 11 for i in range(1, 3)})
        self.assertFalse(any(doc["limits"].values()))

    def test_last_page_can_select_the_other_exchange(self):
        rows = drift._expand()
        for name, index, old, new, item in ((drift.split.FIRST, 4, 3, 1, 1292),
                                            (drift.split.SECOND, 2, 1, 3, 19645)):
            row, = [r for n, i, t, _, r in rows if (n, i, t) == (name, index, "other")]
            self.assertEqual(row["selected"][-2:], [[old, 1], [new, 1]])
            self.assertEqual(row["requested"], [item])

    def test_changed_input_never_reaches_staging_even_if_grant_matches(self):
        with patch.object(drift.guard.disk, "_stage", side_effect=AssertionError("draft before consent")):
            for name, change, tag, new in drift._cases():
                if tag != "same":
                    self.assertEqual(drift._lab(name, change, new), "rejected")

    def test_physical_debit_and_argument_order_are_bound(self):
        rows = drift._expand()
        row, = [r for n, i, t, _, r in rows if (n, i, t) == (drift.split.SECOND, 2, "duplicate")]
        self.assertEqual(row["cleared"], [6, 7, 8, 9, 10, 5])
        row["cleared"].sort()
        with self.assertRaises(ValueError):
            drift._verify(rows)
        with self.assertRaises(ValueError):
            drift._verify(drift._expand()[1:])
