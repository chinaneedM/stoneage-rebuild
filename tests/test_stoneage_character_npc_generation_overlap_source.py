import unittest
from tools.stoneage_character_npc_generation_overlap_source import compare,classify

class GenerationOverlapTests(unittest.TestCase):
    def test_duplicate_fields_not_erased(self):
        a=[(b"x",b"1"),(b"x",b"2")]
        b=[(b"x",b"2")]
        self.assertEqual(compare(a,b)["different_fields"],["x"])
        self.assertEqual(compare(a,b)["repeated_fields"],["x"])
        self.assertFalse(compare(a,b)["field_values_equal"])
    def test_parameter_identity_not_name_or_geometry(self):
        a=dict(role="WarpMan",template_token="t",arguments=[dict(status="EXACT_FILE",sha256="a")],parsed_fields_sha256="a")
        self.assertEqual(classify(a,dict(a,role="NPCEnemy")),"DIFFERENT_ROLE")
        self.assertEqual(classify(a,dict(a,arguments=[dict(status="EXACT_FILE",sha256="b")])),"DIFFERENT_PARAMETER_BYTES")
        self.assertEqual(classify(a,dict(a,parsed_fields_sha256="b")),"SAME_PARAMETER_DIFFERENT_CREATE_FIELDS")
        self.assertEqual(classify(a,a),"IDENTICAL_PARSED_DEFINITION")
        self.assertEqual(classify(a,dict(a,arguments=[])),"ARGUMENT_UNRESOLVED")
