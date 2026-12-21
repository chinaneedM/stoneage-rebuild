import hashlib
import json
import unittest
from unittest.mock import patch

from tools.stoneage_map_world_original_117_fee_probe import screen, IMM117


class FeeCandidateTests(unittest.TestCase):
    def test_exact_immediate_not_prefix_or_register_offset(self):
        self.assertTrue(IMM117.search("cmp eax,0x75"))
        self.assertTrue(IMM117.search("push 0x075"))
        self.assertFalse(IMM117.search("cmp eax,0x750"))
        self.assertFalse(IMM117.search("mov eax,0x175"))

    def test_bounded_candidate_and_drift(self):
        ins=[(100,"mov eax,0x0"),(101,"cmp eax,0x75"),(102,"ret")]
        pin=(100,len(ins),hashlib.sha256(json.dumps(ins,separators=(",",":")).encode()).hexdigest())
        f=dict(va=100,symbol="test",instructions=ins)
        with patch("tools.stoneage_map_world_original_117_fee_probe.PINS",{"test":pin}):
            got=screen([f])["test"]
            self.assertEqual([x["hit_va"] for x in got["candidates"]],[101])
            with self.assertRaises(ValueError):
                screen([dict(f,va=101)])
            with self.assertRaises(ValueError):
                screen([f,f])
