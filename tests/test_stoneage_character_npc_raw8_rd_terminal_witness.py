import struct,unittest
from tools.stoneage_character_npc_raw8_rd_terminal_witness import terminal_witness
class TerminalWitnessTests(unittest.TestCase):
    def test_exact_terminal_zero_only(self):
        def block(payload):return b"RD\x01\x00"+struct.pack("<III",2,2,len(payload)+16)+payload
        self.assertTrue(terminal_witness(block(b"\xc3\xc2"))["exact_terminal_zero"])
        self.assertFalse(terminal_witness(block(b"\xc4"))["exact_terminal_zero"])
        self.assertFalse(terminal_witness(block(b"\xc2\xc3"))["exact_terminal_zero"])
        with self.assertRaises(ValueError):terminal_witness(block(b"\xc6"))
