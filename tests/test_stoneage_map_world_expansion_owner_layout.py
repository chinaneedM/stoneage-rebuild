from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock,patch
from tools.stoneage_map_world_expansion_owner_layout import (
    EXPANSION_FILES,resolve_expansion_bundle,install_packs,
)

MODULE="tools.stoneage_map_world_expansion_owner_layout"


class ExpansionOwnerLayoutTests(TestCase):
    def inputs(self,root):
        result=[]
        for name in ("source.rar","first.zip","residual.zip"):
            p=root/name;p.write_bytes(name.encode())
            result.append(p)
        return result

    def test_install_then_no_overwrite(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);sources=self.inputs(root)
            with patch(MODULE+".qualify_carrier") as check,patch(MODULE+".ExpansionAssetBridge") as bridge,patch(MODULE+".replay",return_value={"sample_frames_replayed":660}):
                reader=bridge.return_value.__enter__.return_value
                reader.first.verify_all.return_value=2893
                reader.residual.verify_all.return_value=5244
                report=install_packs(root,*sources,root,root)
                self.assertTrue(report["fixed_owner_layout"])
                self.assertEqual(check.call_count,2)
                resolved=resolve_expansion_bundle(root)
                self.assertEqual(set(resolved),set(EXPANSION_FILES))
                self.assertEqual([resolved[k].read_bytes() for k in EXPANSION_FILES],[p.read_bytes() for p in sources])
                with self.assertRaisesRegex(ValueError,"not overwritten"):
                    install_packs(root,*sources,root,root)
                self.assertFalse((root/".expansion-install-lock").exists())

    def test_bad_pack_rolls_back(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);sources=self.inputs(root)
            with patch(MODULE+".qualify_carrier"),patch(MODULE+".ExpansionAssetBridge",side_effect=ValueError("bad pack")):
                with self.assertRaisesRegex(ValueError,"bad pack"):
                    install_packs(root,*sources,root,root)
            self.assertFalse((root/"expansion").exists())
            self.assertFalse((root/".expansion-install-lock").exists())
            self.assertEqual(len(list(root.glob(".expansion-stage-*"))),0)

    def test_missing_file_refused(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);(root/"expansion").mkdir()
            with self.assertRaisesRegex(ValueError,"missing or escaped"):
                resolve_expansion_bundle(root)
