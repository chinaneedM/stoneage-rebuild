from copy import deepcopy
import unittest

from tools import stoneage_quest_request_quiz as quiz


class Event44(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = quiz.load_report()

    def test_two_sets_of_owners(self):
        points = self.doc["points"]
        self.assertEqual([p[:4] for p in points], [[810,1,29,16],[850,4,29,16],[810,2,28,16],[850,5,28,16]])
        self.assertEqual(len({p[5] for p in points}), 2)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_hold_item_after_two_declines(self):
        for n, (request, declined, repeat) in self.doc["observations"]["trials"].items():
            slot = int(n)+5
            self.assertEqual(request["inserted"], [slot])
            self.assertEqual(request["post"][0][-1], [slot,2753])
            self.assertEqual(declined, repeat)
            self.assertEqual(declined["replies"], [8])
            self.assertEqual(declined["post"], request["post"])
            self.assertEqual(declined["post"][1:3], [[44],[]])

    def test_revisit_is_not_automatically_cancelled(self):
        rows = self.doc["observations"]["controls"]
        self.assertEqual(rows["cancel"]["post"], [[],[],[],1,19])
        self.assertEqual(rows["revisit"]["post"], [[[5,2753]],[44],[],1,20])
        for name in ("no_inputs","missing","low","inactive"):
            self.assertEqual(rows[name]["stop"], "_rand")

    def test_blocked_issue(self):
        rows = self.doc["observations"]["controls"]
        for name in ("factory","insert","full"):
            self.assertFalse(rows[name]["inserted"])
            self.assertEqual(rows[name]["post"][1:3], [[],[]])
        self.assertEqual(len(rows["full"]["post"][0]), 15)

    def test_claimed_grant_or_wrong_owner(self):
        doc = deepcopy(self.doc)
        doc["points"][0][0] = 850
        with self.assertRaises(ValueError):
            quiz.verify(doc)
        doc = deepcopy(self.doc)
        doc["observations"]["trials"]["0"][1]["post"] = [[],[],[44],1,20]
        with self.assertRaises(ValueError):
            quiz.verify(doc)


if __name__ == "__main__":
    unittest.main()
