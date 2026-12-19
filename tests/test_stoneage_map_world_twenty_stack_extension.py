import struct
from types import SimpleNamespace
from unittest import TestCase
from tools.stoneage_map_world_twenty_stack_extension import compare

class TwentyStackTests(TestCase):
    def test_plane_comparison_ignores_event_plane(self):
        raw=struct.pack("<II6H",2,1,100,101,0,102,3,4)
        m=SimpleNamespace(width=2,height=1,tile_ids=(100,103),object_ids=(0,102))
        self.assertEqual(compare(raw,m),(1,0))
        m.width=3
        self.assertEqual(compare(raw,m),(None,None))
