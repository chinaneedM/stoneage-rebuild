from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_delivery_revisits as audit


class TwoContacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = {entry["key"]: entry for entry in audit.report()["entries"]}
        cls.cases = {c.key:c for c in audit._cases()}

    def test_distinct_first_and_second_contacts(self):
        self.assertEqual(len(self.entries), 117)
        self.assertEqual(Counter(e["event"] for e in self.entries.values()), {4:3, 28:4, 53:38, -1:72})
        self.assertFalse(any(audit.report()["limits"].values()))
        for key, entry in self.entries.items():
            with self.subTest(key=key):
                first, again = entry["first"], entry["again"]
                self.assertEqual(first["cleared"], [])
                self.assertEqual(again["cleared"], [])
                self.assertEqual(again["post"][0][:len(first["post"][0])], first["post"][0])

    def test_followup_request_is_not_a_replacement(self):
        a, b = self.entries["28-normal"], self.entries["28-insert"]
        self.assertEqual(a["again"]["post"], b["again"]["post"])
        self.assertEqual(a["again"]["post"][1:3], [[31], [28]])
        self.assertEqual(a["first"]["inserted"], [10])
        self.assertEqual(a["again"]["requested"], [])
        self.assertEqual(b["first"]["inserted"], [])
        self.assertEqual(b["again"]["inserted"], [10])
        self.assertEqual(b["again"]["replies"], [32, 4, 1])
        c = self.entries["28-full"]
        self.assertEqual(c["first"]["post"], c["again"]["post"])
        self.assertEqual(c["again"]["post"][1], [])

    def test_finished_flags_do_not_prove_delivery(self):
        for tag in ("normal", "factory", "insert"):
            e = self.entries["4-"+tag]
            self.assertEqual(e["again"]["selected"], [[2, 1]])
            self.assertEqual(e["first"]["requested"], [2418])
            self.assertEqual(e["again"]["post"], [e["before"][0], [], [4], 1, 20])
        partial = [e for e in self.entries.values() if e["outcome"] == "no_top_up"]
        self.assertEqual(Counter(len(e["first"]["inserted"]) for e in partial), {0:6, 1:5, 2:4})
        for e in partial:
            self.assertEqual(e["again"]["replies"], [4])
            self.assertEqual(e["again"]["post"], e["first"]["post"])
            self.assertEqual(e["again"]["requested"], [])

    def test_same_slot_pair_controls(self):
        for i in range(9):
            for tag in audit.CLOCK_CASES:
                e = self.entries[f"time-{i}-{tag}"]
                a, b = e["first"], e["again"]
                self.assertEqual(b["post"][0][:2], e["before"][0][:2])
                if tag == "last_space":
                    self.assertEqual((a["inserted"], b["inserted"], b["retired"]), ([19], [], 1))
                elif tag in ("factory", "insert"):
                    self.assertEqual((a["inserted"], b["inserted"]), ([], [7]))
                    self.assertEqual(a["retired"], int(tag == "insert"))
                elif tag in ("decline", "expires_last"):
                    self.assertEqual(a["post"], b["post"])
                    self.assertFalse(b["requested"])
                else:
                    self.assertEqual((a["inserted"], b["inserted"]), ([7], [8]))
                    self.assertEqual(a["requested"], b["requested"])

    def test_no_swapped_traces_or_changed_clock_checks(self):
        c = self.cases["time-0-reopens"]
        a, b = c.first, c.again
        steady = self.cases["time-0-steady"].again
        self.assertEqual(audit._summary(c, b), audit._summary(c, steady))
        for wrong in ([b, a], [a, steady], [a, b[:-1]], [a, self.cases["time-1-reopens"].again]):
            with self.assertRaises(ValueError):
                audit._join(c, wrong)
        altered = deepcopy(b)
        altered[-1][2]["EventDelItem"] = [True]
        with self.assertRaises(ValueError):
            audit._join(c, [a, altered])

    def test_checked_receipt_not_inferred_from_previous_control(self):
        doc = audit._load(audit.NAME, audit.BLOB)
        for column in (0, 1, 2, 3):
            altered = deepcopy(doc)
            altered["checks"][0][column] = None
            with patch.object(audit, "_load", return_value=altered), self.assertRaises(ValueError):
                audit._verified()
        edited = audit.report()
        edited["entries"][0]["again"].clear()
        self.assertTrue(audit.report()["entries"][0]["again"])


if __name__ == "__main__":
    unittest.main()
