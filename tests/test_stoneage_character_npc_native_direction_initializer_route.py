import unittest
from tools.stoneage_character_npc_native_direction_initializer_route import inspect

class InitializerRouteTests(unittest.TestCase):
    def test_copy_window_and_no_normalization_claim(self):
        r=inspect(dict(symbol="fixture",va=10,instructions=[(10,"mov    ecx,DWORD PTR [eax+0x20]"),(13,"call   55b150 <_memcpy>"),(18,"ret")]),10)
        self.assertEqual(r["calls"][0]["target"],"_memcpy")
        self.assertEqual(r["field_candidates"][0]["va"],10)
        self.assertEqual(r["instruction_count"],3)
