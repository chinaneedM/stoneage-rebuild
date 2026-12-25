from copy import deepcopy
import unittest

from tools import stoneage_quest_request_roster as r


class RosterOfferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = r.load_report()

    def test_shared_station_independent_prerequisite(self):
        self.assertEqual([v[:4] for v in self.doc["sources"]["owners"]],
                         [[0,11006,11,11],[1,11006,11,7]])
        self.assertFalse(any(self.doc["limits"].values()))
        for n, lv, end in ((15,10,[]),(16,16,[15])):
            data = self.doc["observations"][str(n)]
            self.assertEqual(data["low"]["post"], [[], [], end, lv-1, 20])
            self.assertEqual(data["request"]["post"], [[], [n], end, lv, 20])
            self.assertEqual(data["auxiliary"]["selected"], [[0,1]] if n == 15 else [[-1,-1]])
            self.assertFalse(data["auxiliary"]["changes"])

    def test_offer_only_strictly_above_and_field_zero(self):
        for data in self.doc["observations"].values():
            offers = data["offers"]
            self.assertEqual({k for k, row in offers.items() if row["header"][-1] == 235}, {"above","fifth"})
            self.assertEqual(offers["equal"]["fields"], [[0,53],[0,67],[0,8]]*2)
            self.assertEqual(offers["wrong"]["fields"], [[0,53]]*2)
            self.assertEqual(offers["other_field"]["fields"], [[0,53],[0,67]]*2)
            self.assertIn([4,8], offers["fifth"]["fields"])
            for tag, row in offers.items():
                self.assertEqual(row["post"], data["request"]["post"])
                self.assertEqual(row["declined_header"], None if tag in ("above","fifth") else [0,1,231])

    def test_no_hidden_reward_or_finish(self):
        for name, value in (("fields", []), ("post", [[],[],[15],10,20]), ("section", [0.0,1])):
            altered = deepcopy(self.doc)
            altered["observations"]["15"]["offers"]["above"][name] = value
            with self.assertRaises(ValueError):
                r.verify(altered)

    def test_reject_substitution_of_primary_placement(self):
        altered = deepcopy(self.doc)
        altered["sources"]["owners"].reverse()
        with self.assertRaises(ValueError):
            r.verify(altered)

    def test_reject_random_reward_claim(self):
        altered = deepcopy(self.doc)
        altered["limits"]["random_reward"] = True
        with self.assertRaises(ValueError):
            r.verify(altered)


if __name__ == "__main__":
    unittest.main()
