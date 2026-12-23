import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_template_unified_visual import prepare
class TemplateUnifiedTests(unittest.TestCase):
    def test_older_private_pack_is_unchanged(self):
        self.assertEqual(prepare(None,SimpleNamespace(),None,None,None,None,None,None)[:2],({},{}))
