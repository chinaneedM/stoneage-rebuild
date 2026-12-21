import unittest
from tools.stoneage_map_world_117_return_chain import fee

class Return117Controls(unittest.TestCase):
    def test_fee_boundaries(self):
        for gold,expected in [(0,0),(1,1),(9,9),(10,9),(11,9),(19,17),(99999,89999),(2147483647,1932735282)]:
            self.assertEqual(fee(gold),expected)
        for bad in (-1,True,1.0,2147483648):
            with self.assertRaises(ValueError):
                fee(bad)
