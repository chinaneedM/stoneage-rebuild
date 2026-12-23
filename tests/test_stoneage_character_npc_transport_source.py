import unittest
from tools.stoneage_character_npc_transport_source import region_extent
class TransportSourceTests(unittest.TestCase):
    def test_original_inclusive_rect(self):
        self.assertEqual(region_extent([230,180,525,200]),6216)
        self.assertEqual(region_extent([1,2,1,2]),1)
        with self.assertRaises(ValueError):region_extent([2,3,1,1])
