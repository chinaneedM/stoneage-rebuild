from pathlib import Path
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_origin as origin


class OriginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = origin.report()
        cls.rows = {r["ref"]: r for r in cls.doc["rows"]}

    def test_part_blocks_both_endpoints_before_tile_flag(self):
        row = self.rows[1086]
        self.assertEqual(row["source"], [3000, 73, 59])
        self.assertEqual(row["target"], [200, 587, 318])
        self.assertEqual(row["source_tile_part"], [2018, 2])
        self.assertEqual(row["target_tile_part"], [2038, 2])
        for end in ("source", "target"):
            self.assertEqual(row[end+"_flags"], [1, 0])
            self.assertEqual(row[end+"_lookup_order"], [2])
            self.assertEqual(row[end+"_ordinary"], 0)

    def test_five_adjacent_controls_defer_to_the_tile_on_both_ends(self):
        self.assertEqual(list(self.rows), list(range(1081, 1087)))
        for ref in range(1081, 1086):
            row = self.rows[ref]
            self.assertEqual(row["source"], [3000, 73, 54+ref-1081])
            self.assertEqual(row["target"], [200, 587, 313+ref-1081])
            for end in ("source", "target"):
                self.assertEqual(row[end+"_flags"], [1, 1])
                self.assertEqual(row[end+"_lookup_order"], [0, row[end+"_tile_part"][0]])
                self.assertEqual(row[end+"_ordinary"], 1)

    def test_neighbor_counts_are_conservative_static_filters(self):
        self.assertEqual(self.doc["component"]["adjacent_to_ref"], 4257)
        self.assertEqual(self.doc["component"]["cells"], 2534)
        self.assertEqual(self.doc["component"]["excluded_create_cells"], 55)
        self.assertEqual(self.doc["directions_per_source"], 8)
        self.assertEqual(self.rows[1086]["neighbor_counts"], [4, 3, 2, 0, 0])
        self.assertEqual(self.rows[1085]["neighbor_counts"], [6, 5, 3, 2, 1])
        for ref, row in self.rows.items():
            counts = row["neighbor_counts"]
            self.assertEqual(counts, sorted(counts, reverse=True))
            self.assertEqual(counts[-1], int(ref < 1086))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(origin._Village.native_functions, {origin.terrain.VALID, origin.terrain.POINT,
                                                            origin.terrain.PAIR, origin.terrain.IMAGE})

    def test_diagonal_side_terrain_and_placement_are_distinct(self):
        edge = origin.terrain._targets()[0]
        x, y = edge.source[1:]
        open_cells = {(x+i, y+j): True for i in range(-1, 2) for j in range(-1, 2)}
        near = set(open_cells) - {(x, y)}
        self.assertEqual(origin._counts(edge, open_cells, set(), near), [8, 8, 8, 8, 8])
        side = (x+1, y)
        near.remove(side)
        self.assertEqual(origin._counts(edge, open_cells, {side}, near), [8, 7, 7, 7, 5])
        open_cells[side] = False
        self.assertEqual(origin._counts(edge, open_cells, set(), near), [7, 7, 7, 5, 5])
        open_cells[x, y] = False
        self.assertEqual(origin._counts(edge, open_cells, set(), near), [7, 7, 7, 0, 0])
        with self.assertRaises(ValueError):
            origin._counts(edge, open_cells, set(), near | {side})

    def test_client_samples_and_event_scope(self):
        self.assertEqual(self.doc["client_comparison"], dict(village_cells=24, field_cells=6,
                         tile_differences=0, part_differences=0, source_event=3, target_event=0,
                         other_village_events=0))
        self.assertEqual(set(self.doc["client_sha256"]), {"3000", "200"})
        self.assertEqual(self.doc["terrain_sha256"], origin.terrain.OBS)
        self.assertEqual(self.doc["reverse_sha256"], origin.reverse.OBS)

    def test_reject_layer_event_or_read_flag_difference(self):
        a, b = (3000, 0, 0), (3000, 1, 0)
        tile, part, event = [4, 5], [0, 2], [0xc003, 0xc000]

        def check():
            return origin._client(Path(), 3000, (2, 1), {a: [4, 0], b: [5, 2]}, {a})

        with patch.object(origin, "checked"), patch.object(origin, "parse_dat", return_value=(2, 1, tile, part, event)):
            self.assertEqual(check(), [[list(a), 3], [list(b), 0]])
            for layer, i, value in ((tile, 0, 3), (part, 1, 0), (event, 0, 0x4003),
                                    (event, 0, 0xc006), (event, 1, 0xc003)):
                old, layer[i] = layer[i], value
                with self.assertRaises(ValueError):
                    check()
                layer[i] = old

    def test_reject_partial_roots_or_changed_private_measurement(self):
        for args in (("unused", None), (None, "unused")):
            with self.assertRaises(ValueError):
                origin.report(*args)
        changed = origin._expected(origin.terrain._targets())
        changed[1][-1][-1][-1] = 1
        previous = origin.terrain.report()
        with patch.object(origin, "_measure", return_value=changed), \
                patch.object(origin.terrain, "report", return_value=previous), self.assertRaises(ValueError):
            origin.report("unused", "unused")


if __name__ == "__main__":
    unittest.main()
