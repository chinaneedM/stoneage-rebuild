from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_ticket_points as points


class TicketPointsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = points.report()
        cls.rows = {(label, floor, amount): (reads, stop, result)
                    for label, floor, amount, reads, stop, result in cls.doc["rows"]}

    def test_counter_sites_and_two_different_amount_arguments(self):
        self.assertEqual(len(self.rows), 32)
        self.assertEqual(self.doc["connection_stops"], 8)
        self.assertEqual((self.doc["file_rows"], self.doc["file_columns"]), (10, 8))
        self.assertEqual((self.doc["projected_records"], self.doc["list_columns"]), (4, 9))
        self.assertEqual((self.doc["lookup_source_column"], self.doc["lookup_local_column"]), (5, 9))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_only_fourth_record_advances_and_no_result_is_invented(self):
        base = [[1, 9], [2, 9], [3, 9], [4, 9]]
        for amount in (80, 160):
            self.assertEqual(self.rows["projected", 4000, amount],
                             (base + [[4, 5], [4, 6], [4, 8]], "before_connection_lookup", None))
            for case in ("empty", "raw_eight", "first_three", "collapse_empty"):
                self.assertEqual(self.rows[case, 4000, amount], (base, "return", 0))

    def test_1100_does_not_read_the_point_table(self):
        for case in points.CASES:
            for amount in (80, 160):
                self.assertEqual(self.rows[case, 1100, amount], ([], "return", 0))

    def test_same_key_moves_with_the_record(self):
        for slot, case in enumerate(("last_to_first", "last_to_second", "last_to_third"), 1):
            for amount in (80, 160):
                reads, stop, result = self.rows[case, 4000, amount]
                self.assertEqual(reads, [[i, 9] for i in range(1, slot+1)]+[[slot, 5], [slot, 6], [slot, 8]])
                self.assertEqual(stop, "before_connection_lookup")
                self.assertIsNone(result)

    def test_projection_preserves_empty_field_and_redacts_unused_values(self):
        # Synthetic values unrelated to the original coordinates and roster.
        sample = [f"42|43|44|45|{i}|50||52".encode() for i in range(1, 11)]
        blank, raw, rows, short, collapsed, *moved = points._projections(b"\n".join(sample))
        self.assertEqual(raw, sample[:4])
        self.assertEqual(blank, [b""]*4)
        self.assertEqual(short, rows[:3]+[b""])
        for index, variant in enumerate(moved):
            self.assertEqual(variant[index], rows[-1])
            self.assertCountEqual(variant, rows)
        for i, row in enumerate(rows):
            self.assertEqual(row.split(b"|"), [b"0"]*4 + [b"50", b"", b"0", b"49", str(i+1).encode()])
            self.assertEqual(len(collapsed[i].split(b"|")), 8)
        for damaged in (sample[:-1], sample[::-1], [sample[0].replace(b"||", b"|")]+sample[1:]):
            with self.assertRaises(ValueError):
                points._projections(b"\n".join(damaged))

    def test_same_named_local_routine_cannot_replace_source_builder(self):
        def record(name, body=None):
            return dict(symbol=name, instructions=[body or name])
        source = [record(name) for name in ("_readFMPoint", "_writeFMPoint", "_ACFMPointList")]
        local = [record("_ACShowPointList"), record(points.TAX), record("_ACFMPointList", "different")]
        pins = {k: points.digest([k]) for k in points.STATIC}
        with patch.dict(points.STATIC, pins):
            self.assertEqual(points._routines(source, local)["_ACFMPointList"], ["_ACFMPointList"])
            for altered in (source[:-1], source+[source[-1]], source[:-1]+[local[-1]]):
                with self.assertRaises(ValueError):
                    points._routines(altered, local)

    def test_no_private_fallback_or_unobserved_service_return(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            for pair in ((path, path), (None, path), (path, None)):
                with self.assertRaises(ValueError):
                    points.report(*pair)
            changed = points.report()["rows"]
            row, = [v for v in changed if v[:3] == ["projected", 4000, 80]]
            row[-1] = 0
            with patch.object(points, "_measure", return_value=changed), self.assertRaises(ValueError):
                points.report(path, path)


if __name__ == "__main__":
    unittest.main()
