import unittest
from tools.stoneage_character_npc_raw8_fallback_complete_visual import PINS,terminal_ok
class TerminalPinTests(unittest.TestCase):
    def test_two_exact_witnesses_only(self):
        fields=("adrn_sha256","rd_sha256","indices_sha256","png_sha256")
        for key,values in PINS.items():
            row=dict(zip(fields,values));row.update(candidate_pixels_verified=True,render_status="bounded_terminal_zero")
            self.assertTrue(terminal_ok(key,row))
            self.assertFalse(terminal_ok(key+1,row))
            for field in fields:
                self.assertFalse(terminal_ok(key,dict(row,**{field:"changed"})))
