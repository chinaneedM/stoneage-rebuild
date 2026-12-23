import unittest
from tools.stoneage_character_npc_generation_interactions import inspect_argument
class GenerationInteractionTests(unittest.TestCase):
    def test_no_payload_publication(self):
        r=inspect_argument("TownPeople",b"first,second",b"name")
        self.assertEqual(r,{"disposition":"qualified","options":2})
        self.assertNotIn("first",str(r))
        self.assertEqual(inspect_argument("TownPeople",b"first,",b"name")["options"],0)
        r=inspect_argument("ExChangeMan",b"GetItem: 1,2\nMessage: private",b"")
        self.assertEqual(r["field_keys"],{"GetItem":1,"Message":1})
        self.assertFalse(r["callback_execution_verified"])
        self.assertNotIn("private",str(r))
