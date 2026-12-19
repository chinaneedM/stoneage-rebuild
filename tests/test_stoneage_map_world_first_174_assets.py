from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile
from tools.stoneage_map_world_first_174_assets import accepted_rows, First174Assets, canonical, digest

class First174AssetsTests(TestCase):
    def test_accepted_scope(self):
        rows,refs=accepted_rows()
        self.assertEqual(len(rows),174)
        self.assertEqual(len(refs),155)
        self.assertEqual(sum(len(r["sample_frames"]) for r in rows),457)
        self.assertEqual(sum("server_path" in r for r in rows),48)
        self.assertNotIn(147,{r["floor"] for r in rows})

    def test_wrong_manifest_rejected(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"bad.zip"
            raw=canonical({"schema":"wrong"})
            with ZipFile(p,"w") as pack:pack.writestr("manifest.json",raw)
            with self.assertRaisesRegex(ValueError,"trusted manifest hash mismatch"):
                First174Assets(p,"0"*64)
            with self.assertRaisesRegex(ValueError,"manifest source identity"):
                First174Assets(p,digest(raw))
