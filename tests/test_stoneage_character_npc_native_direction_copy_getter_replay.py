import unittest
from tools.stoneage_character_npc_native_direction_copy_getter_replay import offset

class DirectionCopyTests(unittest.TestCase):
    def test_field7_is_original_buffer_offset(self):
        self.assertEqual(offset(7),32)
        self.assertEqual(offset(0),4)
        for value in (-1,126,True):
            with self.assertRaises(ValueError):offset(value)
