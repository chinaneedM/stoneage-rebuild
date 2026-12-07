import struct
import unittest

from tools.stoneage_recovered25_enemy_exp_runtime import Recovered25EnemyExpRuntime
from tools.stoneage_recovered25_enemy_exp_binary_preflight import (
    read_table, scan, sections,
)

def fixture():
    data = bytearray(2048)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 0x3c, 0x80)
    data[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HH", data, 0x84, 0x14c, 1)
    struct.pack_into("<H", data, 0x94, 0xe0)
    struct.pack_into("<H", data, 0x98, 0x10b)
    struct.pack_into("<I", data, 0x98+28, 0x400000)
    off = 0x98+0xe0
    data[off:off+8] = b".data\0\0\0"
    struct.pack_into("<IIII", data, off+8, 1024, 0x2000, 1024, 512)
    struct.pack_into("<I", data, off+36, 0xc0000040)
    vals = tuple(range(1,201))
    data[528:1328] = struct.pack("<200i",*vals)
    return data, vals

class BinaryPreflightTests(unittest.TestCase):
    def test_table_read_and_comments(self):
        header = b"static int enemybaseexptbl[] = {" + b",\n// row\n".join(
            str(x).encode() for x in range(1,201)) + b",};"
        self.assertEqual(read_table(header), tuple(range(1,201)))
        with self.assertRaises(ValueError):
            read_table(header.replace(b"200,",b""))

    def test_exact_and_prefix_distinguished(self):
        data, vals = fixture()
        hits = scan(data, vals, "  401020:\t8b 04 85 10 20 40 00 \tmov eax,DWORD PTR [eax*4+0x402010]")
        self.assertEqual([len(hits[str(n)]) for n in (200,32,12)], [1,1,1])
        hit = hits["200"][0]
        self.assertEqual((hit["file_offset"],hit["va"],hit["section_executable"]),
                         (528,0x402010,False))
        self.assertEqual(hit["decoded_absolute_operand_candidates"],
                         [{"instruction_va":0x401020,"mnemonic":"mov"}])
        data[528+199*4] ^= 1
        hits = scan(data, vals)
        self.assertEqual([len(hits[str(n)]) for n in (200,32,12)], [0,1,1])

    def test_wrong_architecture_rejected(self):
        data, _ = fixture()
        struct.pack_into("<H", data, 0x84, 0x8664)
        with self.assertRaises(ValueError):
            sections(data)

    def test_calculation_uses_level_index_rank_and_float32_modifier(self):
        runtime = Recovered25EnemyExpRuntime(tuple(range(100, 300)))
        self.assertEqual(runtime.calculate(1, 0, 23, 1), 103)
        self.assertEqual(runtime.calculate(1, -1, 23, 1), 103)
        self.assertEqual(runtime.calculate(200, 5, 0, 0), 299)
        self.assertEqual(runtime.calculate(100, 5, -7, 0), 191)
        self.assertEqual(runtime.calculate(100, 5, 0, -100), 1)
        self.assertEqual(runtime.calculate(0, 0, 0, 0), 0)
        self.assertEqual(runtime.calculate(201, 0, 0, 0), 0)
