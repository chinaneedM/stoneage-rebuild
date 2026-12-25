import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.stoneage_map_world_npc_reference_materials import validate,PINS,DIRS
class ReferenceMaterialsTests(unittest.TestCase):
    def test_scope(self):
        self.assertEqual(len(PINS),8)
        self.assertEqual(DIRS,{"stoneage2.5","stoneage2.5/data","stoneage2.5/data/pal"})
    def test_unknown_directory_rejected(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);(root/"unknown").write_bytes(b"preserve")
            with self.assertRaises(ValueError):validate(root)
            self.assertEqual((root/"unknown").read_bytes(),b"preserve")
