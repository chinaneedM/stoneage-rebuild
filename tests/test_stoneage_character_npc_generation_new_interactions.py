import unittest
from tools.stoneage_character_npc_generation_new_interactions import parameter_kind
class NewGenerationInteractionTests(unittest.TestCase):
    def test_parameter_shapes(self):
        self.assertEqual(parameter_kind(b"",[]),"EMPTY")
        self.assertEqual(parameter_kind(b"HP:100",[]),"INLINE")
        self.assertEqual(parameter_kind(b"file:genout/a",[["genout/a","EXACT_SAME_NPC_SUBTREE_PATH","sha"]]),"EXACT_FILE")
        with self.assertRaises(ValueError):parameter_kind(b"file:missing",[])
        with self.assertRaises(ValueError):parameter_kind(b"file:a|b",[["a"]])
