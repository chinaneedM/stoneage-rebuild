import unittest
from tools.stoneage_character_npc_template_service_reference import prepare
class TemplateServiceTests(unittest.TestCase):
    def test_older_pack_no_new_windows(self):
        self.assertEqual(prepare(None,{})[0],{})
