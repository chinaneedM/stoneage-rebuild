from unittest import TestCase
from tools.stoneage_map_world_reciprocal_missing_layouts import select,FILES

class MissingLayoutsTests(TestCase):
    def test_scope(self):
        _,rows,targets=select()
        self.assertEqual(len(rows),128)
        self.assertEqual(len(targets),17)
        self.assertEqual(len(FILES),17)
        self.assertTrue(all(r["later_reverse_geometry_present"] for r in rows))
