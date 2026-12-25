"""Unit constructors, registration slots, carried inventory and award refusal."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_capacity as cap


class CapacityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = [cap._constructor(n, ids) for n, ids in cap.BATCHES]
        cls.traces = {c.tag: cap.entrance._expected(c) for c in cap._cases()}

    def test_scoped_registration_controls(self):
        doc = cap.source_scope()
        self.assertEqual(doc["registration_counts"], [2, 2, 18, 4])
        self.assertEqual(doc["unit_values"], [[2417, 1, 0], [2418, 1, 0]])
        self.assertEqual(doc["fields"], [0, 8, 9])
        self.assertEqual(self.data[2]["slots"], list(range(2, 20)))
        self.assertFalse(any(doc["limits"].values()))

    def test_full_range_issue(self):
        for occupied in range(16):
            r = self.traces[f"issue-{occupied}"]
            self.assertEqual(r["post"][1:3], [[4], []])
            self.assertEqual(r["inserted"], [] if occupied else list(range(5, 20)))
            self.assertEqual(r["requested"], [] if occupied else [2417] * 15)

    def test_full_is_not_the_predicate(self):
        for n in range(15):
            for total in (n, 15):
                r = self.traces[f"finish-{n}-{total}"]
                self.assertEqual(r["selected"][0], [1, 1])
                self.assertEqual(r["requested"], [])
                self.assertEqual(r["post"][1:3], [[4], []])
        r = self.traces["finish-15-15"]
        self.assertEqual(r["selected"][0], [0, 1])
        self.assertEqual(r["requested"], [2418])
        self.assertEqual(r["inserted"], [])
        self.assertEqual(r["post"], [[[i, 2417] for i in range(5, 20)], [], [4], 1, 20])

    def test_reject_shared_registration(self):
        data = deepcopy(self.data)
        data[2]["slots"][-1] -= 1
        with self.assertRaisesRegex(ValueError, "registration"):
            cap._validate(data, self.traces)

    def test_reject_rewritten_field_and_transfer(self):
        data = deepcopy(self.data)
        data[1]["rows"][0][1] = [2418, 15, 0]
        with self.assertRaisesRegex(ValueError, "constructor"):
            cap._validate(data, self.traces)
        traces = deepcopy(self.traces)
        traces["finish-15-15"]["inserted"] = [5]
        with self.assertRaisesRegex(ValueError, "handoff"):
            cap._validate(self.data, traces)
