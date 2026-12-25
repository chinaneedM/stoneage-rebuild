import unittest
from tools.stoneage_character_npc_raw8_role_init_callback import summarize
class CallbackTests(unittest.TestCase):
    def test_exact_call_window(self):
        r=summarize(dict(symbol="fixture",va=1,instructions=[(1,"mov    eax,0x8"),(2,"call   42d <__CHAR_setInt>"),(3,"ret")]))
        self.assertEqual(r["calls"][0]["va"],2)
        self.assertEqual(len(r["calls"][0]["window"]),3)
