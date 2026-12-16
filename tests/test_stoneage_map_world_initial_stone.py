"""Synthetic parser controls only; actual source checked by real-start smoke."""
import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from tools import stoneage_map_world_initial_stone as g


class InitialStone(unittest.TestCase):
    def test_exact_unique_numeric_assignment(self):
        self.assertEqual(g.parse_gold(b"# GOLD=7\r\nOTHER=1\r\n gold = 123 # note\r\n"),123)
        self.assertEqual(g.parse_gold(b"GOLD=0"),0)
        for raw in (b"",b"GOLD=1\nGold=2",b"GOLD=-1",b"GOLD=1.2",b"GOLD=2147483648",b"GOLD="):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                g.parse_gold(raw)

    def test_hash_gate_and_positive_receipt(self):
        with TemporaryDirectory() as d:
            path=Path(d)/"setup.cf"
            raw=b"GOLD=65\n"
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"identity"):
                g.load_initial_stone(path)
            with patch.object(g,"SETUP_BYTES",len(raw)),patch.object(g,"SETUP_SHA256",sha256(raw).hexdigest()):
                self.assertEqual(g.load_initial_stone(path),65)
                path.write_bytes(b"GOLD=66\n")
                with self.assertRaisesRegex(ValueError,"identity"):
                    g.load_initial_stone(path)
            raw=b"GOLD=0\n"
            path.write_bytes(raw)
            with patch.object(g,"SETUP_BYTES",len(raw)),patch.object(g,"SETUP_SHA256",sha256(raw).hexdigest()):
                with self.assertRaisesRegex(ValueError,"positive"):
                    g.load_initial_stone(path)


if __name__=="__main__":
    unittest.main()
