import unittest
from tools.stoneage_character_npc_fifth_invariant_static_position import select,seed_gate,visual_only_eligible

class FifthInvariantTests(unittest.TestCase):
    def test_raw_direction_never_normalized(self):
        r=dict(key=["genout/ruri.create",53],floor=21009,graphic=10063,raw_direction=46,
               accepted_parser_value=46,static_index=4767,status="DIRECTION_INDEPENDENT_STATIC")
        report=dict(strict_invariant_rows=5,strict_invariant_out_of_range=1,probed_pairs=32,rows=[r])
        self.assertEqual(select(report)["raw_direction"],46)
        r["raw_direction"]=6
        with self.assertRaises(ValueError):select(report)

    def test_exact_blocker_disclosure(self):
        self.assertEqual(seed_gate(True,True,True,False,False)[1],[])
        self.assertEqual(seed_gate(True,True,False,False,True)[1],["exact_unique_occupant","active_warp"])
        self.assertEqual(seed_gate(False,False,False,True,False)[1],["spawn_integrity_eligible","position_matches","exact_unique_occupant","reserved"])

    def test_only_direction_quarantine_empty_cell(self):
        flags,_=seed_gate(False,True,False,False,False)
        self.assertTrue(visual_only_eligible(["NON_OCTANT_RAW_DIRECTION"],flags,(),False))
        self.assertFalse(visual_only_eligible(["NON_OCTANT_RAW_DIRECTION","GENERATION_DISABLED"],flags,(),False))
        self.assertFalse(visual_only_eligible(["NON_OCTANT_RAW_DIRECTION"],flags,(object(),),False))
        self.assertFalse(visual_only_eligible(["NON_OCTANT_RAW_DIRECTION"],flags,(),True))
        for key in ("reserved","active_warp"):
            self.assertFalse(visual_only_eligible(["NON_OCTANT_RAW_DIRECTION"],dict(flags,**{key:True}),(),False))
