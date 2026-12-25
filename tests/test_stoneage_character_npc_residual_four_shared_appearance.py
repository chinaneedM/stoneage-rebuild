import unittest
from tools.stoneage_character_npc_residual_four_shared_appearance import select,EXPECTED
class SharedGateTests(unittest.TestCase):
    def test_missing_original_group_rejected(self):
        with self.assertRaises(ValueError):select(dict(rows=[],baseline_objects=4312,registry_unchanged=True,unique_target_cells=19))
    def test_exact_gate_and_wrong_seed(self):
        rows=[dict(cell=list(c),disposition="SHARED_APPEARANCE_REVIEW",peers=[dict(key=list(k),graphic=g,direction=d,role=role,private_material_read=True) for k in keys],current_occupants=[dict(id="npc-placement:"+str(i)) for i in ids],current_visible_keys=[],active_warp=False,reserved=False) for c,(g,d,role,keys,ids) in EXPECTED.items()]
        r=dict(rows=rows,baseline_objects=4312,registry_unchanged=True,unique_target_cells=19)
        self.assertEqual(len(select(r)),4)
        rows[0]["current_occupants"][0]["id"]="wrong"
        with self.assertRaises(ValueError):select(r)
