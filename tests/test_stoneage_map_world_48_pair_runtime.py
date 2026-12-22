import unittest
from tools.stoneage_map_world_48_pair_runtime import verify_selection
from tools.stoneage_map_world_mapwarp_frontier import PLAIN

class ReciprocalSelectionTest(unittest.TestCase):
    def test_scope_and_conflict(self):
        a,b=(1,2,3),(2,3,4)
        rows=[dict(line=5,origin=a,destination=b,flags=list(PLAIN)),
              dict(line=6,origin=b,destination=a,flags=list(PLAIN))]
        prior=dict(matched_pairs=[[5,6]],usable_pairs=[[5,6]])
        self.assertEqual(set(verify_selection(rows,prior,set())),{a,b})
        with self.assertRaises(ValueError):
            verify_selection(rows,prior,{a})
        with self.assertRaises(ValueError):
            verify_selection([rows[0]],prior,set())
        with self.assertRaises(ValueError):
            verify_selection(rows,dict(prior,usable_pairs=[]),set())
