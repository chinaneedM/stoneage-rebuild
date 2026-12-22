import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.stoneage_character_npc_activity_catalogue import area_kind,argument_source,DESCENDANT_CHARACTER_TYPES,digest

class ActivityCatalogueTests(unittest.TestCase):
    def test_area_not_walk_command(self):
        self.assertEqual(area_kind(None),"ABSENT")
        self.assertEqual(area_kind([2,3,2,3]),"FIXED")
        self.assertEqual(area_kind([2,3,8,9]),"REGION")
        with self.assertRaises(ValueError):area_kind([8,3,2,9])
        self.assertEqual(DESCENDANT_CHARACTER_TYPES["NPCEnemy"],"CHAR_TYPENPCENEMY")
        self.assertNotIn("CHAR_TYPEENEMY",DESCENDANT_CHARACTER_TYPES.values())
    def test_exact_argument_file_not_guessed(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"a.arg";p.write_bytes(b"fixture")
            files={"a.arg":p}
            self.assertEqual(argument_source(b"file:a.arg",files),("EXACT_FILE","a.arg",digest(b"fixture")))
            self.assertEqual(argument_source(b"file:other/a.arg",files),("MISSING_FILE","other/a.arg",None))
            self.assertEqual(argument_source(b"file:a.arg|x",files),("INLINE_OR_COMPLEX",None,None))
            self.assertEqual(argument_source(b"",files),("NO_ARGUMENT",None,None))
if __name__=="__main__":unittest.main()
