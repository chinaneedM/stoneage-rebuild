import struct
from unittest import TestCase
from tools.stoneage_map_world_cross_version_ten_resource_screen import map_planes,alias_scope

class TenResourceScreenTests(TestCase):
    def test_ordinal_alias_scope(self):
        w,h,p=map_planes(struct.pack("<II6H",2,1,60,101,0,102,999,0))
        self.assertEqual((w,h),(2,1))
        self.assertEqual(alias_scope(p),({101,102},{60,101,102}))
        with self.assertRaises(ValueError):map_planes(b"")
