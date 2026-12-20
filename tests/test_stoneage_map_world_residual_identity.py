from types import SimpleNamespace
from unittest import TestCase
from tools.stoneage_map_world_residual_identity import name_binding,relation
from tools.stoneage_stable_map_name_decode_probe import RESOLVED

class IdentityTests(TestCase):
    def test_exact_name_requires_exact_layout(self):
        r=dict(name="原名",name_status=RESOLVED,relation="SAME_DIMENSION_DIFFERENT_PLANES")
        self.assertEqual(name_binding([r]),(None,"NO_EXACT_LAYOUT_NAME"))
        r["relation"]="EXACT_TWO_PLANES"
        self.assertEqual(name_binding([r]),("原名","EXACT_LAYOUT_NAME"))
        self.assertEqual(name_binding([r,dict(r,name="異名")]),(None,"NAME_CONFLICT_OR_UNDECODABLE"))
        self.assertEqual(name_binding([r,dict(r,name_status="EMPTY")]),(None,"NAME_CONFLICT_OR_UNDECODABLE"))

    def test_same_number_and_geometry_are_insufficient(self):
        f=dict(geometry=[1,1],visual_source="DAT",payload_sha256="a")
        m=SimpleNamespace(width=1,height=1,tile_ids=(100,),object_ids=(0,))
        self.assertEqual(relation(f,((101,),(0,)),m,"b"),"SAME_DIMENSION_DIFFERENT_PLANES")
        self.assertEqual(relation(f,((100,),(0,)),m,"b"),"EXACT_TWO_PLANES")
        self.assertEqual(relation(dict(f,geometry=[2,1]),((100,),(0,)),m,"b"),"DIMENSION_DIFFERENCE")
        self.assertEqual(relation(dict(f,visual_source="LS2MAP"),((100,),(0,)),m,"a"),"EXACT_SERVER_PAYLOAD")

    def test_original_header_null_termination(self):
        from tools.stoneage_map_world_residual_identity import header_name
        from tools.stoneage_stable_map_name_decode_probe import _decode_consensus
        encoded="原名".encode("big5")
        raw=b"LS2MAP"+bytes(2)+encoded+bytes(1)+b"ignored"+bytes(32-len(encoded)-8)+bytes(4)
        self.assertEqual(len(raw),44)
        self.assertEqual(header_name(raw),encoded)
        self.assertEqual(_decode_consensus(header_name(raw)),("原名",RESOLVED))
        self.assertEqual(header_name(b"LS2MAP"+bytes(2)+b"A"*32+bytes(4)),b"A"*32)
        self.assertEqual(header_name(b"LS2MAP"+bytes(38)),b"")
