from unittest import TestCase
from tools.stoneage_map_world_reciprocal_local_layout_batch import load

class LocalBatchTests(TestCase):
    def test_scope(self):
        _,(rows,points,floors)=load()
        self.assertEqual((len(rows),len(points),len(floors)),(104,104,28))
        self.assertTrue(all(not r["both_endpoints_exact_later_layouts"] for r in rows))
        self.assertTrue(all(r["later_reverse_geometry_present"] for r in rows))
