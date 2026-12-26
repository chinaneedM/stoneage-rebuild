from copy import deepcopy
from itertools import product
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_flag_prerequisites as p


class FlagPrerequisites(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = p._expand()
        cls.doc = p.source_scope()

    def test_exact_cartesian_coverage(self):
        expected = {(script, items, now, done + extra)
                    for script, items, mask, (now, extra) in product(
                        p.SCRIPTS, p.BAGS, range(8), (((), ()), ((71,), ()), ((), (71,))))
                    for done in [tuple(n for n, bit in ((4, 1), (69, 2), (70, 4)) if bit & mask)]}
        got = {(path, tuple(n for _, n in before[0]), tuple(before[1]), tuple(before[2]))
               for path, before, _ in self.rows}
        self.assertEqual(len(got), 240)
        self.assertEqual(got, expected)
        self.assertEqual(self.doc["full_sha256"], p.digest(self.rows))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_selection_in_each_fixture_and_stops(self):
        self.assertEqual((self.doc["stopped"], self.doc["unchanged"]), (230, 238))
        self.assertEqual([r[1] for r in self.doc["selected"]], [5, 2, 3, 2, 2, 1, 1, 1, 5, 0])
        self.assertEqual([r[2] for r in self.doc["selected"]], [811, 814, 809, 814, 808, 813, 807, 813, 811, 812])
        for _, before, row in self.rows:
            if before[1:3] == [[71], [4, 69, 70]]:
                self.assertEqual(row["stop"], "return")
                self.assertEqual(row["selected"][0][1], 1)
            else:
                self.assertEqual((row["stop"], row["selected"]), ("_rand", [[-1, -1]]))
                self.assertEqual(row["post"], before)
                self.assertFalse(row["changes"])

    def test_two_changes_do_not_share_inventory(self):
        first, second = self.doc["mutations"]
        self.assertEqual([first["index"], second["index"]], [70, 166])
        self.assertEqual([first["cleared"], second["cleared"]], [[5, 6, 7, 8], [6, 7, 8, 9, 5]])
        self.assertEqual(first["post"], [[[5, 19645]], [71], [4, 69, 70], 1, 20])
        self.assertEqual(second["post"], [[[5, 1292]], [71], [4, 69, 70, 122, 123], 1, 20])
        self.assertNotEqual(first["post"], self.rows[166][1])

    def test_digest_includes_slots_fallback_and_unchanged_state(self):
        for i, edit in ((166, dict(cleared=[9, 10, 11, 12, 5])), (0, dict(stop="return")),
                        (22, dict(post=self.rows[0][1])), (46, dict(selected=[[2.0, 1], None]))):
            rows = deepcopy(self.rows)
            rows[i][2].update(edit)
            with self.assertRaisesRegex(ValueError, "observations"):
                p._summarize(rows)
        with patch.object(p, "_measure", return_value=self.rows[::-1]), self.assertRaises(ValueError):
            p.private_check(".")

    def test_missing_sources_prevent_private_check(self):
        with TemporaryDirectory() as root, self.assertRaisesRegex(ValueError, "missing or external"):
            p.private_check(root)


if __name__ == "__main__":
    unittest.main()
