from copy import deepcopy
import unittest
from tools import stoneage_quest_request_unnumbered as u


class UnnumberedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = u.load_report()

    def test_keys_not_collapsed(self):
        self.assertEqual(len(self.d["observations"]), 23)
        self.assertEqual(len({s["key"] for s in self.d["sections"]}), 23)
        self.assertFalse(any(self.d["limits"].values()))
        for r in self.d["observations"].values():
            self.assertNotIn(-1, r["post"][1] + r["post"][2])

    def test_debit_and_issue_separate(self):
        self.assertEqual(len(self.d["no_grant"]), 5)
        self.assertEqual(len(self.d["held_debit"]), 5)
        self.assertEqual(len(self.d["cleared_debit"]), 2)
        self.assertEqual(sum(bool(r["inserted"]) for r in self.d["observations"].values()), 18)
        for k in self.d["held_debit"]:
            self.assertEqual(self.d["observations"][k]["cleared"], [])
        for k in self.d["cleared_debit"]:
            self.assertEqual(self.d["observations"][k]["cleared"], [5])

    def test_missing_or_synthetic_slot(self):
        for action in ("drop","inject"):
            doc = deepcopy(self.d)
            row = doc["observations"].pop(doc["held_debit"][0])
            if action == "inject":
                row["post"][1].append(-1)
                doc["observations"][doc["held_debit"][0]] = row
            with self.assertRaises(ValueError):
                u.verify(doc)

    def test_condition_unknown_field(self):
        with self.assertRaises(ValueError):
            u._inputs([[["ITEM","=",1,None,None]],[["other","=",2,None,None]]])
        doc = deepcopy(self.d)
        doc["sections"][0]["condition"] = "LV>0"
        with self.assertRaises(ValueError):
            u.verify(doc)


if __name__ == "__main__":
    unittest.main()
