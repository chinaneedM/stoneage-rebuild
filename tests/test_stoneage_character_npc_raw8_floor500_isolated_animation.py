import unittest
from tools.stoneage_character_npc_raw8_floor500_isolated_animation import choose,EXPECTED,CLIENT_SHA,SERVER_SHA
class Floor500AnimationGateTests(unittest.TestCase):
    def test_exact_global_and_local_gate(self):
        rows=[dict(key=list(k),cell=list(c[1:]),graphic=g,raw_direction=8,local_gate="QUALIFIED_TEMPORARY_ADDITION",disposition="LOCAL_9X9_STATIC_REFERENCE_REVIEW",nearest_difference=dict(chebyshev_distance=d),windows=[dict(radius=r,different_cells=0,cells=(2*r+1)**2)]) for k,c,g,d,r in EXPECTED]
        report=dict(client_sha256=CLIENT_SHA,runtime_sha256=SERVER_SHA,total_cells=640000,different_cells=513578,object_differences=45,global_map_equivalence=False,local=rows)
        self.assertEqual(choose(report),EXPECTED)
        rows[0]["windows"][0]["different_cells"]=1
        with self.assertRaises(ValueError):choose(report)
