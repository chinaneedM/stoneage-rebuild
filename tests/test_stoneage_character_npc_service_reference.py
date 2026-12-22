import unittest
from tools.stoneage_character_npc_service_reference import ROLES,EXPECTED_ARG_COUNTS,parameter_summary,service_text,service_tag

class ServiceReferenceTests(unittest.TestCase):
    def test_source_partition(self):
        self.assertEqual(len(ROLES),21)
        self.assertEqual(sum(ROLES.values()),265)
        self.assertEqual({k:sum(v.values()) for k,v in EXPECTED_ARG_COUNTS.items()},ROLES)
    def test_conservative_fields(self):
        self.assertEqual(parameter_summary(b"Rate:500|Other:abc\nX:1,-2\nopaque"),([("Rate","500"),("Other",None),("X","1,-2")],1,"CP950_STRICT"))
        self.assertEqual(parameter_summary(b"\xfc"),([],0,"ENCODING_HELD"))
        self.assertEqual(parameter_summary(b""),([],0,"CP950_STRICT"))
    def test_reference_not_executed(self):
        row=dict(role="Healer",argument_status="INLINE_OR_COMPLEX",model="fixture",parse_status="CP950_STRICT",fields=[("Rate","500")],opaque_tokens=0)
        self.assertIn("尚未绑定执行",service_text(row))
        self.assertIn("不改变生命",service_text(row))
        self.assertNotEqual(service_tag(("a",0)),service_tag(("a",1)))
if __name__=="__main__":unittest.main()
