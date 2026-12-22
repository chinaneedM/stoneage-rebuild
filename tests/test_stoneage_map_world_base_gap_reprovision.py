import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools.stoneage_map_world_base_gap_reprovision import build_gap

M="tools.stoneage_map_world_base_gap_reprovision."
class BaseGapReprovisionTest(unittest.TestCase):
    def test_refuse_existing_owner_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"world-gap.zip";p.write_bytes(b"original")
            with patch(M+"export") as export:
                with self.assertRaises(ValueError):build_gap("a","r","p","tw",p)
                export.assert_not_called()
            self.assertEqual(p.read_bytes(),b"original")

    def test_stage_readback_and_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"world-gap.zip"
            def export(a,r,p,out,**kwargs):out.write_bytes(b"base")
            def later(root,out,refs):out.write_bytes(b"later")
            def combine(base,later,out):out.write_bytes(base.read_bytes()+later.read_bytes())
            def inspect(path):return {"bytes":path.read_bytes()}
            with patch(M+"export",side_effect=export),patch(M+"export_private",side_effect=later),patch(M+"pinned_refs",return_value={}),patch(M+"combine_private",side_effect=combine),patch(M+"inspect_complete",side_effect=inspect):
                self.assertEqual(build_gap("a","r","p","tw",p),{"bytes":b"baselater"})
            self.assertEqual(list(Path(d).iterdir()),[p])
            self.assertEqual(p.read_bytes(),b"baselater")

    def test_failed_final_readback_removes_only_new_output(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"world-gap.zip"
            def combine(base,later,out):out.write_bytes(b"fixture")
            with patch(M+"export"),patch(M+"export_private"),patch(M+"pinned_refs",return_value={}),patch(M+"combine_private",side_effect=combine),patch(M+"inspect_complete",side_effect=[{"ok":1},{"ok":2}]):
                with self.assertRaises(ValueError):build_gap("a","r","p","tw",p)
            self.assertFalse(p.exists())
            self.assertEqual(list(Path(d).iterdir()),[])
if __name__=="__main__":unittest.main()
