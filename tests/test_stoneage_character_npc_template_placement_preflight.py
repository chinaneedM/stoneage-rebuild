import unittest
from tools.stoneage_character_npc_template_placement_preflight import classify_cell,source_shape
class TemplatePlacementTests(unittest.TestCase):
    def test_geometry_does_not_prove_role(self):
        self.assertEqual(classify_cell(True,False,False,False,False,2),"GEOMETRY_CLEAR_ROLE_PENDING")
        self.assertEqual(classify_cell(True,False,True,False,False,2),"EXISTING_OCCUPANT")
        self.assertEqual(classify_cell(True,False,False,False,True,2),"OTHER_SOURCE_AT_POINT")
        self.assertEqual(classify_cell(False,False,False,False,False,2),"OUTSIDE_TOPOLOGY")
        s=source_shape([(b"enemy",b"npcgen_mugon"),(b"name",b"")])
        self.assertEqual(s["name_status"],"EMPTY")
        self.assertEqual(s["argument_shape"],"EMPTY")
        self.assertEqual(s["direct_callback_keys"],[])
