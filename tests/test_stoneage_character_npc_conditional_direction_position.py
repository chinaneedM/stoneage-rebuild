import unittest
from tools.stoneage_character_npc_conditional_direction_position import fixed_cell

class ConditionalDirectionPositionTests(unittest.TestCase):
    def test_fixed_only(self):
        self.assertEqual(fixed_cell(dict(floor=100,birth_rect=[3,4,3,4])),(100,3,4))
        self.assertIsNone(fixed_cell(dict(floor=100,birth_rect=[3,4,5,6])))
        self.assertIsNone(fixed_cell(dict(floor=100,birth_rect=None)))
