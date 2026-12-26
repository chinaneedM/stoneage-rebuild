import struct
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_landing as land


class GateLandingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = land.report()

    def test_matched_talks_only(self):
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual([(v["birth"], v["gate"], v["mode"]) for v in self.doc["rows"]],
                         [(i, k, mode) for i in (3, 4) for k in (0, 1) for mode in land.LISTS])
        for r in self.doc["rows"]:
            start, target = ((28, 33), (32, 27))[r["gate"]]
            self.assertEqual(r["start"], [10202, 21, start])
            self.assertEqual(r["target"], [10202, 21, target])
            self.assertEqual((r["warp"], r["flag12"], r["actor"], r["obj"]),
                             (1, 1, r["target"], r["target"]))

    def test_distinguishes_missing_member_from_successful_move(self):
        rows = self.doc["rows"]
        self.assertEqual((len(rows), sum(v["moved"] for v in rows)), (28, 20))
        for row in rows:
            left, right = land.LISTS[row["mode"]]
            self.assertEqual(row["moved"], int(1 in left))
            self.assertEqual(row["source_chain"], [n for n in left if n != 1])
            self.assertEqual(row["target_chain"], right + ([1] if 1 in left else []))
            if row["mode"] == "shared_target":
                self.assertEqual(row["target_chain"], [2, 3, 1])
            if not row["moved"]:
                self.assertIn(row["mode"], ("empty_source", "foreign_source"))
                self.assertEqual((row["warp"], row["target_chain"]), (1, []))

    def test_cells_and_links_checked_independently(self):
        a, b = (10202, 21, 28), (10202, 21, 33)
        heads, links = land._layout(a, b, [2, 1], [3])
        values = struct.unpack("<2400I", heads)
        self.assertEqual([(i, x) for i, x in enumerate(values) if x],
                         [(28*40+21, land.NODE+8), (33*40+21, land.NODE+16)])
        self.assertEqual(struct.unpack("<6I", links), (1, 0, 2, land.NODE, 3, 0))
        for left, right in (([1], [1]), ([2, 2], []), ([True], []), ([], [4])):
            with self.assertRaises(ValueError):
                land._layout(a, b, left, right)
        for point in [*land.BAD, (10202, -1, 0)]:
            with self.assertRaises(ValueError):
                land._cell(point)

    def test_bad_target_does_not_call_list_update(self):
        self.assertEqual(len(self.doc["rejected"]), 6)
        for r in self.doc["rejected"]:
            self.assertIn(tuple(r["requested"]), land.BAD)
            self.assertEqual((r["warp"], r["moved"], r["flag12"]), (0, None, 0))
            self.assertEqual((r["actor"], r["obj"]), ([10202, 21, 32], [10202, 21, 32]))
            self.assertEqual((r["source_chain"], r["target_chain"]), ([1], []))

    def test_actor_roundtrip_cannot_distinguish_a_missing_node(self):
        self.assertEqual(self.doc["same_actor_bytes_for"], ["single", "empty_source"])
        self.assertEqual(self.doc["pairs"], [[i, k, [10202, 21, y], 1, 8]
                                             for i in (3, 4) for k, y in enumerate((33, 27))])
        self.assertEqual(self.doc["item_change"], [59, 1, 0])

    def test_refuses_changed_source_or_incomplete_readback(self):
        previous = land.check.report()
        previous["gates"][1]["rows"][0]["position"][1] = 20
        with patch.object(land.check, "report", return_value=previous), self.assertRaises(ValueError):
            land.report()
        for key in ("rows", "pairs", "rejected"):
            changed = land._expected()
            changed[key].pop()
            with patch.object(land, "_measure", return_value=changed), self.assertRaises(ValueError):
                land.report("unused")


if __name__ == "__main__":
    unittest.main()
