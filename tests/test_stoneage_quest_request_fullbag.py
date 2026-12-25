"""Original window observations and the isolated save must remain distinct."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_fullbag as full


class FullBagTests(unittest.TestCase):
    def setUp(self):
        self.data = deepcopy(full.load_report())

    def check(self):
        return full.collect(self.data["capacity"], self.data["quantity"], self.data["lab"])

    def test_public_record(self):
        self.assertEqual(full.verify(self.data), dict(issue_cases=16, finish_cases=31,
                                                      registrations=26, direct=4, saved_items=15,
                                                      reward_delivered=False, safe_to_promote=False))
        self.assertEqual(self.data["lab"]["retained"], dict(items_2417=15, now=[4], end=[]))

    def test_reject_helper_substitution(self):
        self.data["quantity"]["windows"][1]["deletion"]["flag"] = 1
        with self.assertRaisesRegex(ValueError, "delivery"):
            self.check()

    def test_reject_implicit_completion_or_lost_item(self):
        for key, value in (("end", [4]), ("now", []), ("items_2417", 14)):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "draft"):
                self.data["lab"]["retained"] = dict({"items_2417": 15, "now": [4], "end": []}, **{key: value})
                self.check()

    def test_cannot_claim_safe(self):
        self.data["summary"]["safe_to_promote"] = True
        with self.assertRaisesRegex(ValueError, "drift"):
            full.verify(self.data)
