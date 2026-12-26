from collections import Counter
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_pair_tiles as tiles


class GatePairTilesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = tiles.report()
        cls.rows = {row["ref"]: row for row in cls.doc["rows"]}

    def test_only_two_centers_change(self):
        self.assertEqual(len(self.rows), 14)
        changed = {ref: (r["server_tile"], r["dat_tile"]) for ref, r in self.rows.items()
                   if r["server_tile"] != r["dat_tile"]}
        self.assertEqual(changed, {3216: (107, 111), 4309: (177, 166)})
        self.assertEqual(self.doc["changed_tile_flags"], {"mapset_both": 1, "adrn_both": 1})
        self.assertTrue(all(r["server_ordinary"] and r["part"] == 0 for r in self.rows.values()))
        self.assertEqual(self.doc["part_differences"], 0)

    def test_two_distinct_room_exits_share_one_village_target(self):
        gate = self.rows[4309]
        self.assertEqual((gate["source"], gate["target"]), ([4000, 56, 93], [4014, 16, 21]))
        self.assertEqual([self.rows[k]["category"] for k in (4306, 4309, 4310, 4311)], [6, 7, 3, 3])
        self.assertEqual(self.rows[4310]["source"], gate["target"])
        self.assertNotEqual(self.rows[4311]["source"], gate["target"])
        for ref in (4310, 4311):
            self.assertEqual(self.rows[ref]["target"], gate["source"])
            self.assertEqual(self.rows[ref]["server_counts"], [4, 3])
        for ref in (4306, 4309, 3216):
            self.assertEqual(self.rows[ref]["server_counts"], [5, 5])
        for ref in (4306, 4309, 4310, 4311, 3216, 3217):
            row = self.rows[ref]
            self.assertTrue(row["model_ordinary"])
            self.assertEqual(row["server_counts"], row["model_counts"])

    def test_exact_and_adjacent_pairs_are_separate(self):
        self.assertEqual({r["entry"]: (r["exact"], r["adjacent"]) for r in self.doc["pairs"]},
                         {3216: (3217, []), 4267: (4268, [4269]), 4270: (4271, [4272]),
                          4306: (4307, [4308]), 4309: (4310, [4311])})
        for group in self.doc["pairs"]:
            a, b = self.rows[group["entry"]], self.rows[group["exact"]]
            self.assertEqual([a["source"], a["target"]], [b["target"], b["source"]])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_overlapping_windows_and_unresolved_controls(self):
        self.assertEqual((self.doc["unique_cells"], self.doc["model_cells"]), (90, 78))
        self.assertEqual(sum(p["changed_tiles"] for p in self.doc["profiles"]), 15)
        self.assertEqual([self.rows[k]["changed_tiles_in_nine"] for k in (4306, 4309, 3216)], [8, 6, 6])
        self.assertEqual(self.doc["model_differences"], 0)
        self.assertEqual([r for r, v in self.rows.items() if v["model_ordinary"] is None], [4267, 4270])
        self.assertEqual([r for r, v in self.rows.items() if v["model_counts"] is None], [4267, 4270])
        self.assertEqual({p["floor"]: (p["missing_part_anchors"], p["missing_in_model_rows"])
                          for p in self.doc["profiles"] if p["missing_part_anchors"]}, {3000: (2, 2), 4000: (4, 0)})

    def test_model_preserves_lower_row_footprints_and_declines_missing_inputs(self):
        # Synthetic two-column map. A lower-row object covers the sample,
        # while a higher-row object cannot affect it even with a tall stamp.
        attr, profile = tiles.client.ClientCollisionAttr, tiles.client.ClientCollisionProfile
        attrs = {100: attr(100, 1, 1, 1, 1), 101: attr(101, 2, 2, 2, 0)}
        count = Counter({100: 1, 101: 1})
        parts = [102, 0, 0, 0, 101, 0]
        data = (2, 3, [100]*6, parts, [0xc000]*6)
        points = {(0, 1), (1, 1)}
        model, missing, relevant = tiles._model(data, points, profile(attrs), count)
        self.assertEqual((missing, relevant), ([(0, 0, 102)], []))
        self.assertEqual(model, {p: False for p in points})
        complete = profile({**attrs, 102: attr(102, 3, 2, 9, 0)})
        full = tiles.client.build_client_hit_map(width=2, height=3, tile=data[2], parts=parts,
                                                 event=data[4], profile=complete)
        self.assertEqual(model, {p: not full.blocked_at(*p) for p in points})
        parts[4] = 102
        model, _, relevant = tiles._model(data, points, profile(attrs), count)
        self.assertIsNone(model)
        self.assertEqual(relevant, [(0, 2, 102)])
        parts[4] = 101
        count[101] = 2
        with self.assertRaises(ValueError):
            tiles._model(data, points, profile(attrs), count)

    def test_diagonals_require_center_and_both_sides(self):
        p = 3, 3
        area = {q: True for q in tiles._window(p)}
        self.assertEqual(tiles._approaches(p, area), [8, 8])
        area[3, 2] = False
        self.assertEqual(tiles._approaches(p, area), [7, 5])
        area[p] = False
        self.assertEqual(tiles._approaches(p, area), [7, 0])

    def test_reject_partial_or_changed_observations(self):
        for args in (("unused", None), (None, "unused")):
            with self.assertRaises(ValueError):
                tiles.report(*args)
        data = tiles._expected(tiles._sources())
        data[2][2][-1] = [True, [5, 5]]
        with patch.object(tiles, "_measure", return_value=data), self.assertRaises(ValueError):
            tiles.report("unused", "unused")


if __name__ == "__main__":
    unittest.main()
