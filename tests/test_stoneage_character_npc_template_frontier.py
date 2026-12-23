import unittest
from tools.stoneage_character_npc_template_frontier import template_shape,classification
class TemplateFrontierTests(unittest.TestCase):
    def test_empty_and_duplicate_are_distinct(self):
        a=template_shape([(b"templatename",b"silent"),(b"graphicname",b"16207")])
        self.assertEqual(classification([a]),"EMPTY_ROLE_WITHOUT_DIRECT_CALLBACK")
        b=template_shape([(b"templatename",b"silent"),(b"talkedfunc",b"example")])
        self.assertEqual(classification([b]),"EMPTY_ROLE_WITH_DIRECT_CALLBACK")
        self.assertEqual(classification([a,a]),"DUPLICATE_IDENTICAL_PARSED_FIELDS")
        self.assertEqual(classification([a,b]),"DUPLICATE_SAME_ROLE_DIFFERENT_FIELDS")
        self.assertNotIn("example",str(b))
        self.assertEqual(classification([]),"NO_MAGIC_TEMPLATE")
