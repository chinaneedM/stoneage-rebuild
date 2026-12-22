import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.stoneage_map_world_portable_npc import matching,report_input,metadata_files
import zipfile

class NPCIncrementTests(unittest.TestCase):
    def test_exact_member_filter(self):
        rows=[("a/gmsv/data/enemy.txt",9),("b/gmsv/data/enemy.txt",8),("c/enemy.txt",9)]
        self.assertEqual(matching(rows,"/gmsv/data/enemy.txt",9),["a/gmsv/data/enemy.txt"])
    def test_bad_input_rejected(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"inputs.zip"
            with zipfile.ZipFile(p,"w") as z:z.writestr("unexpected","not source")
            with self.assertRaises(ValueError):report_input(p)
    def test_metadata(self):
        self.assertEqual(len(metadata_files()),7)
if __name__=="__main__":unittest.main()
