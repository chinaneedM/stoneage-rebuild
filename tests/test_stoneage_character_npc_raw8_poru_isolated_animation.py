import unittest
from tools.stoneage_character_npc_raw8_poru_isolated_animation import choose
class PoruGateTests(unittest.TestCase):
    def test_incomplete_gate_refused(self):
        with self.assertRaises(ValueError):choose(dict(baseline_objects=4312,registry_unchanged=False))
