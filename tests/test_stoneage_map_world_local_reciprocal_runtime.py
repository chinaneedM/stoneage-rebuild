from unittest import TestCase
from tools.stoneage_map_world_local_reciprocal_runtime import select

class LocalRuntimeTests(TestCase):
    def test_scope(self):
        records,cells=select()
        self.assertEqual((len(records),len(cells)),(100,100))
        self.assertFalse({1306,1307,1463,1464}&{r["line"] for r in records})
        self.assertTrue(all(r["later_reverse_geometry_present"] for r in records))
