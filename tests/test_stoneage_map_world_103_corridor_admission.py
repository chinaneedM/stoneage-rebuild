import unittest
from tools.stoneage_map_world_103_corridor_admission import BEFORE,AFTER,SCOPE

class AdmissionBoundary(unittest.TestCase):
    def test_only_34_internal_edges(self):
        self.assertEqual(AFTER-BEFORE,34)
        self.assertEqual(SCOPE,set(range(10301,10309)))
