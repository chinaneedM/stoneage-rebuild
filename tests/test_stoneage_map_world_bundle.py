import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools.stoneage_map_world_bundle import (
    resolve_bundle,default_bundle,REQUIRED_DIRS,REQUIRED_FILES,OPTIONAL_FILES,
)

class BundleLayoutTest(unittest.TestCase):
    def populate(self,root):
        for name in REQUIRED_DIRS.values():(root/name).mkdir(parents=True)
        for name in REQUIRED_FILES.values():
            p=root/name
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(b"fixture; identity verified later by runtime")
    def test_one_root_and_optional_actor(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve()
            self.populate(root)
            got=resolve_bundle(root)
            self.assertEqual(set(got),set(REQUIRED_DIRS)|set(REQUIRED_FILES)|set(OPTIONAL_FILES))
            self.assertIsNone(got["actor_preview"])
            (root/"assets/actor.zip").write_bytes(b"fixture")
            self.assertEqual(resolve_bundle(root)["actor_preview"],root/"assets/actor.zip")
    def test_missing_file_is_not_silently_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve()
            self.populate(root)
            (root/"assets/village3000.zip").unlink()
            with self.assertRaisesRegex(ValueError,"village3000.zip"):resolve_bundle(root)
    def test_frozen_location_independent_of_working_directory(self):
        with patch("sys.frozen",True,create=True),patch("sys.executable",str(Path.cwd()/"StoneAgeMap.exe")):
            self.assertEqual(default_bundle(),Path.cwd().resolve())

if __name__=="__main__":unittest.main()
