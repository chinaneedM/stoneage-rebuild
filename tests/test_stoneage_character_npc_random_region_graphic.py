import unittest,struct
from tools.stoneage_character_npc_random_region_graphic import export_identity

class RandomRegionGraphicTests(unittest.TestCase):
    def test_exact_named_export(self):
        b=bytearray(0x600);struct.pack_into("<I",b,0x3c,0x80);b[0x80:0x84]=b"PE\0\0"
        struct.pack_into("<H",b,0x86,1);struct.pack_into("<H",b,0x94,0xe0)
        opt=0x98;struct.pack_into("<H",b,opt,0x10b);struct.pack_into("<I",b,opt+28,0x400000)
        struct.pack_into("<II",b,opt+96,0x1000,0x100)
        struct.pack_into("<4I",b,opt+0xe0+8,0x400,0x1000,0x400,0x200)
        struct.pack_into("<IIHH7I",b,0x200,0,0,0,0,0x1040,1,1,1,0x1050,0x1054,0x1058)
        b[0x240:0x248]=b"testdll\0"
        struct.pack_into("<IIH",b,0x250,0x1100,0x1060,0);b[0x260:0x265]=b"rand\0"
        r=export_identity(bytes(b),"rand")
        self.assertEqual((r["ordinal"],r["va"],r["name_index"]),(1,0x401100,0))
        with self.assertRaises(ValueError):export_identity(bytes(b),"missing")
