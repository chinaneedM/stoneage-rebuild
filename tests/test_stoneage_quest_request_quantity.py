import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_quantity as q


class QuantityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(q, "sources", side_effect=AssertionError("private dependency")):
            cls.scope = q.source_scope()
        cls.direct = {(r["held"], r["flag"]): r for r in cls.scope["direct"]}

    def test_public_projection_matches_measured_numeric_trace(self):
        self.assertEqual(q.digest(self.scope), "7a8ed3cdfced8a9ee3fa59af71483c78c21568e86bef69d71832de46ce5b8744")
        self.assertEqual(json.loads(json.dumps(self.scope)), self.scope)
        self.assertEqual(self.scope["summary"], dict(windows=2, phases=6, decline_forks=1,
                                                     window_deletions=1, direct_calls=4))
        self.assertEqual(self.scope["source"]["item_field8"], 1)
        self.assertEqual(self.scope["source"]["terms"], [[2417, 15]])
        self.assertFalse(any(self.scope["limits"].values()))

    def test_short_input_and_original_full_window(self):
        short, full = self.scope["windows"]
        self.assertEqual((short["ordinal"], short["headers"][0], short["replies"]), (1, [12, 232], [8, 1]))
        self.assertIsNone(short["deletion"])
        self.assertEqual((short["active"], short["completed"]), ([4], []))
        self.assertEqual((full["ordinal"], full["headers"], full["replies"]), (0, [[12, 235], [1, 430]], [4, 1]))
        self.assertEqual(full["deletion"], self.direct[15, 0])
        self.assertEqual((full["requested"], full["inserted"], full["retired_new"]), ([2418], [], [2001]))
        self.assertEqual((full["grant"], full["outer"]), ([0], [1]))
        self.assertEqual((full["active"], full["completed"]), ([], [4]))

    def test_direct_is_a_separate_boundary_even_with_fourteen_units(self):
        for n in (14, 15):
            zero, one = self.direct[n, 0], self.direct[n, 1]
            for r in (zero, one):
                self.assertEqual((r["conversions"], r["field8_reads"], r["result"]), ([2417, 15], 0, 1))
            self.assertEqual([zero[k] for k in ("slot_reads", "id_reads", "cleared", "retired_old", "remaining")],
                             [0, 0, 0, 0, n])
            self.assertEqual([one[k] for k in ("slot_reads", "id_reads", "cleared", "retired_old", "remaining")],
                             [20, 2 * n, n, n, 0])
            detail = q._direct([[2417, 15]], n, 1)
            self.assertEqual(detail["scan"], list(range(20)))
            self.assertEqual(detail["clear"], list(range(5, n + 5)))
            self.assertEqual(detail["retire"], detail["clear"])

    def test_cannot_substitute_flag_one_or_count_reads_as_clears(self):
        source, rows = q._reference()
        terms = source["terms"]
        helpers = {(n, flag): q._direct(terms, n, flag) for n in q.COUNTS for flag in (0, 1)}
        for flag in (0, 1):
            trace = q.debit._projection(terms, flag, q.inventory(q.entrance.BAG))
            if flag == 0:
                trace["reads"] = [[5, 0]]
            with self.subTest(flag=flag), self.assertRaisesRegex(ValueError, "disagree"):
                q._package(source, rows, [None, trace], helpers)


if __name__ == "__main__":
    unittest.main()
