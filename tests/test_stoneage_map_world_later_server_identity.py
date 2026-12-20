from hashlib import sha1
import struct
from unittest import TestCase
from tools.stoneage_map_world_later_server_identity import compare_candidate

class LaterIdentityTests(TestCase):
    def test_blob_header_and_planes(self):
        raw=b"LS2MAP"+struct.pack(">H",600)+b"A"+bytes(31)+struct.pack(">4H",1,1,100,0)
        row=dict(path="EDEN/moon/600",token=600,bytes=len(raw),
            git_blob=sha1(b"blob %d"%len(raw)+bytes(1)+raw).hexdigest())
        f=dict(visual_source="DAT",payload_sha256="fixture",geometry=[1,1])
        self.assertEqual(compare_candidate(row,raw,f,((100,),(0,)))["relation"],"EXACT_TWO_PLANES")
        self.assertEqual(compare_candidate(row,raw,f,((101,),(0,)))["relation"],"SAME_DIMENSION_DIFFERENT_PLANES")
        self.assertEqual(compare_candidate(dict(row,token=601),raw,f,((100,),(0,)))["relation"],"HEADER_ID_DIFFERENCE")
        with self.assertRaises(ValueError):compare_candidate(row,raw[:-1]+b"X",f,((100,),(0,)))
