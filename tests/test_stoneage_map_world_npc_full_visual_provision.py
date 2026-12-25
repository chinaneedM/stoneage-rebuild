import unittest,zipfile
from tempfile import TemporaryDirectory
from pathlib import Path
from tools.stoneage_map_world_npc_full_visual_provision import INPUTS,report_input,publish
class FullVisualTests(unittest.TestCase):
    def test_incomplete_reports_rejected(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"partial.zip"
            with zipfile.ZipFile(p,"w") as z:z.writestr(next(iter(INPUTS)),b"bad")
            with self.assertRaises(ValueError):report_input(p)
    def test_existing_unrecognized_target_not_overwritten(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp);legacy=d/"legacy.zip";legacy.write_bytes(b"legacy")
            target=d/"npc-reference-full";target.mkdir();marker=target/"unknown";marker.write_bytes(b"preserve")
            with self.assertRaises(ValueError):publish(legacy,target,{},None,None,None)
            self.assertEqual(marker.read_bytes(),b"preserve")
            self.assertEqual(legacy.read_bytes(),b"legacy")
