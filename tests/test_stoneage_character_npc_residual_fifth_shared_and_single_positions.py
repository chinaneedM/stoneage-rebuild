import unittest
from tools.stoneage_character_npc_residual_fifth_shared_and_single_positions import select
class FifthGateTests(unittest.TestCase):
    def test_incomplete_gate_rejected(self):
        with self.assertRaises(ValueError):select(dict(unique_target_cells=18))
