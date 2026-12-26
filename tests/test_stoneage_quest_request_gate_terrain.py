import tempfile
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_terrain as terrain


class GateTerrainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = terrain.report()
        cls.cells = cls.doc["cells"]

    def test_bounds_and_ordinary_terrain_are_separate(self):
        self.assertEqual(self.doc["dimensions"], [800, 1200])
        self.assertEqual([c["ref"] for c in self.cells], list(range(1081, 1087)))
        self.assertEqual([c["destination"] for c in self.cells], [[200, 587, y] for y in range(313, 319)])
        self.assertEqual([c["valid"] for c in self.cells], [1]*6)
        for field in ("ordinary", "model"):
            self.assertEqual([c[field] for c in self.cells], [1]*5+[0])

    def test_object_layer_short_circuits_only_on_last_cell(self):
        for c, tile in zip(self.cells[:-1], [404, 406, 407, 400, 2045], strict=True):
            self.assertEqual((c["tile_part"], c["walkable_flags"], c["lookup_order"]),
                             ([tile, 0], [1, 1], [0, tile]))
        last = self.cells[-1]
        self.assertEqual((last["tile_part"], last["walkable_flags"], last["lookup_order"]),
                         ([2038, 2], [1, 0], [2]))

    def test_no_character_movement_or_service(self):
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(terrain._Terrain.native_functions,
                         {"_MAP_IsValidCoordinate", "_MAP_getTileAndObjData",
                          "_MAP_walkAbleFromPoint", "_MAP_getImageInt"})

    def test_modified_or_partial_comparison_fails(self):
        targets = terrain._targets()
        for column, value in ((2, [2038, 0]), (3, [1, 1]), (4, [2, 2038]), (5, 0), (6, 1), (7, 1)):
            rows = terrain._expected(targets)
            rows[-1][column] = value
            with self.subTest(column=column), patch.object(terrain, "_private", return_value=rows):
                with self.assertRaisesRegex(ValueError, "terrain evidence"):
                    terrain.report(".")
        with patch.object(terrain, "_private", return_value=rows[:-1]), self.assertRaises(ValueError):
            terrain.report(".")

    def test_missing_source_is_not_replaced_by_receipt(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(ValueError, "missing"):
            terrain.report(tmp)


if __name__ == "__main__":
    unittest.main()
