from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_room_indices as probe


class FullRoomIndicesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = probe.report()
        cls.rows = cls.report["rows"]

    def test_loaded_positions_persist_into_the_actor_record(self):
        simultaneous = [r for r in self.rows if r["case"] == "both_free"]
        self.assertEqual([(r["floor"], r["indices"], r["labels"]) for r in simultaneous], [
            (3014, [2, 8], [1, 2]), (4014, [3, 10], [1, 2]),
            (3014, [4, 10], [2, 1]), (4014, [6, 11], [2, 1])])
        self.assertEqual(self.report["actor_int"], 39)
        for row in simultaneous:
            a, b = row["indices"]
            x, y = row["labels"]
            self.assertEqual(row["attempts"], [[a, []], [b, [x]]])
            for t, cursor, checks, added, counts, chain, _ in row["phases"]:
                self.assertEqual(cursor, 12)
                self.assertEqual(checks, [] if t == 999999 else list(range(12)))
                self.assertEqual(added, [a, b] if t == 1 else [])
                self.assertEqual(counts, [1]*12)
                self.assertEqual(chain, [[0, 1, x, a], [1, 2, y, b]])

    def test_delayed_row_joins_the_tail_and_does_not_displace_the_head(self):
        delayed = [r for r in self.rows if r["case"] != "both_free"]
        self.assertEqual(len(delayed), 8)
        for row in delayed:
            order = [1, 0] if row["case"] == "first_at_cap" else [0, 1]
            a, b = [row["indices"][i] for i in order]
            x, y = [row["labels"][i] for i in order]
            self.assertEqual((row["initially_free"], row["released"]), ([a], [b]))
            self.assertEqual(row["attempts"], [[a, []], [b, [x]]])
            first, early, due, next_due = row["phases"]
            self.assertEqual(first, [1, 12, list(range(12)), [a], [1]*12, [[0, 1, x, a]], 0])
            released = [int(j != b) for j in range(12)]
            self.assertEqual(early, [999999, 12, [], [], released, first[5], 0])
            chain = [[0, 1, x, a], [1, 2, y, b]]
            self.assertEqual(due, [1000000, b+1, list(range(b+1)), [b], [1]*12, chain, 1000000])
            wrap = [*range(b+1, 12), *range(b+1)]
            self.assertEqual(next_due, [2000000, b+1, wrap, [], [1]*12, chain, 2000000])

    def test_full_counters_do_not_create_ten_more_actors(self):
        data = self.report
        self.assertEqual((data["trials"], data["registrations"], data["releases"]), (12, 24, 8))
        self.assertEqual((data["record_count"], data["other_counters_at_cap"]), (12, 10))
        for row in self.rows:
            for phase in row["phases"]:
                self.assertEqual(len(phase[4]), 12)
                self.assertLessEqual(len(phase[5]), 2)
                for i in set(range(12))-set(row["indices"]):
                    self.assertEqual(phase[4][i], 1)
                    self.assertNotIn(i, phase[3])
        self.assertIsNone(data["selected"])
        self.assertFalse(any(data["limits"].values()))

    def test_reject_compaction_stale_counters_or_mismatched_actor_reference(self):
        for column, value in ((1, 2), (2, [0, 1]), (3, [0, 1]), (4, [1, 1]),
                              (5, [[0, 1, 1, 0], [1, 2, 2, 1]]), (5, [[0, 1, 1, 8], [1, 2, 2, 2]])):
            rows = deepcopy(self.rows)
            rows[0]["phases"][0][column] = value
            with self.subTest(column=column), patch.object(probe, "_measure", return_value=rows):
                with self.assertRaises(ValueError):
                    probe.report("unused")

    def test_unverified_case_or_missing_original_inputs(self):
        for indices, case in (((2, 2), "both_free"), ((6, 12), "first_at_cap"), ((2, 8), "unobserved")):
            with self.assertRaises(ValueError):
                probe._release(indices, case)
        with TemporaryDirectory() as root, self.assertRaises(ValueError):
            probe.report(root)
        with patch.object(probe, "FIELD", 40), self.assertRaises(ValueError):
            probe.report()


if __name__ == "__main__":
    unittest.main()
