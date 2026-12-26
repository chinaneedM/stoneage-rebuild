import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_exit as walk
from tools import stoneage_quest_request_gate_origin as origin


class ExitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = walk.report()

    def test_two_sided_blockers_do_not_establish_access(self):
        self.assertFalse(any(self.doc["limits"].values()))
        cell = origin.report()["rows"][-1]
        self.assertEqual((cell["ref"], cell["source_ordinary"], cell["target_ordinary"]), (1086, 0, 0))
        self.assertEqual(cell["source_flags"], cell["target_flags"])
        self.assertEqual(cell["source_lookup_order"], [2])
        self.assertEqual(cell["target_lookup_order"], [2])

    def test_same_draft_occupancy_after_arrival(self):
        for ref, headings in ((1085, [0, 1, 2, 6, 7]), (1086, [0, 6, 7])):
            rows = [x for k, x in self.doc["outward_by_ref"] if k == ref]
            self.assertEqual([x[0] for x in rows], list(range(8)))
            start = [200, 587, 317 if ref == 1085 else 318]
            self.assertEqual([d for d, _, rc, *_ in rows if rc is None], headings)
            for d, checks, rc, at, left, right, stop in rows:
                if d in headings:
                    self.assertEqual(at, list(walk._point(start, d)))
                    self.assertEqual((left, right, stop), ([], [2], "before_encounter"))
                    self.assertTrue(all(checks))
                else:
                    self.assertIn(0, checks)
                    self.assertEqual((rc, at, left, right, stop), (6, start, [2], [], "return"))

    def test_independent_approach_controls_never_enter(self):
        rows = self.doc["inward_by_floor"]
        self.assertEqual(len(rows), 7)
        for floor, cell, headings in ((3000, [3000, 73, 59], [3, 5, 6]), (200, [200, 587, 318], [1, 2, 3, 4])):
            selected = [x for f, x in rows if f == floor]
            self.assertEqual([x[0] for x in selected], headings)
            for d, reads, rc, at, left, right, stop in selected:
                self.assertEqual((reads, rc, left, stop), ([0], 6, [2], "return"))
                self.assertEqual(right, [0] if floor == 3000 else [])
                self.assertNotEqual(cell, at)
                self.assertEqual(cell, list(walk._point(at, d)))

    def test_direction_vectors_invert_in_both_grids(self):
        for p in ((3000, 73, 59), (200, 587, 318)):
            self.assertEqual(len({walk._point(p, d) for d in range(8)}), 8)
            for d in range(8):
                self.assertEqual(walk._point(walk._point(p, d), d, -1), p)

    def test_rejects_early_success_and_wrong_chain(self):
        for group, field, bad in ((0, 2, 1), (0, 5, []), (1, 4, []), (1, 6, "before_encounter")):
            rows = walk._expected(walk.step.terrain._targets()[-2:])
            rows[group][0][1][field] = bad
            with patch.object(walk, "_measure", return_value=rows), self.assertRaises(ValueError):
                walk.report("unused")


if __name__ == "__main__":
    unittest.main()
