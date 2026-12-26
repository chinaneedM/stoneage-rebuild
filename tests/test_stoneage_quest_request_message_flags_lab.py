import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_message_flags_lab as guard


class FlagIsolation(unittest.TestCase):
    def setUp(self):
        self.names = {plan[0][1]: name for name, (_, plan) in guard._plans().items()}

    def test_all_profiles(self):
        result = guard.report()
        self.assertEqual((result["profiles"], result["changes_refused"]), (107, 7))
        self.assertFalse(any(result["limits"].values()))

    def test_never_write_opening_even_with_real_change(self):
        for kind in self.names:
            with self.subTest(kind=kind), guard._Trial(self.names[kind]) as t:
                before = t.last
                data = json.loads(t.plan[0][0])
                with patch.object(type(t.store), "save", side_effect=AssertionError("unexpected save")):
                    self.assertEqual(t.apply(data), kind)
                t.reopen()
                self.assertEqual((t.last, t.apply(data)), (before, "closed"))

    def test_mismatch_does_not_consume_the_expected_observation(self):
        with guard._Trial(self.names["activated"]) as t:
            before = t.last
            other = guard._plans()[self.names["redirect_credit"]][1][0][0]
            self.assertEqual(t.apply(json.loads(other)), "unexpected")
            row = json.loads(t.plan[0][0])
            row["row"]["post"][1] = []
            self.assertEqual(t.apply(row), "unexpected")
            self.assertEqual(t.index, 0)
            t.reopen()
            self.assertEqual(t.last, before)
            self.assertEqual(t.apply(json.loads(t.plan[0][0])), "activated")
