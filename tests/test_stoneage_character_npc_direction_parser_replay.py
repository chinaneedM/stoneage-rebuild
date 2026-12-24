import unittest
from tools.stoneage_character_npc_direction_parser_replay import c_atoi_fixture

class DirectionParserTests(unittest.TestCase):
    def test_c_prefix_not_normalized(self):
        for raw,value in ((b"8",8),(b"46",46),(b"6abc",6),(b"4 text",4),(b"word",0),(b" -1",-1),(b"+7",7)):
            self.assertEqual(c_atoi_fixture(raw),value)
    def test_unbounded_integer_rejected(self):
        with self.assertRaises(ValueError):c_atoi_fixture(b"99999999999")
