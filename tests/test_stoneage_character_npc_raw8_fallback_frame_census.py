import unittest
from tools.stoneage_character_npc_raw8_fallback_frame_census import classify
class FrameCensusTests(unittest.TestCase):
    def test_absent_and_ambiguous_preserved(self):
        self.assertEqual(classify([],None,0,None),dict(status="BITMAP_ABSENT",adrn_indices=[]))
        self.assertEqual(classify([(1,b""),(2,b"")],None,0,None),dict(status="BITMAP_AMBIGUOUS",adrn_indices=[1,2]))
