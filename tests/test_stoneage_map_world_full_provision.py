import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools.stoneage_map_world_full_provision import compact_refs, provision
M="tools.stoneage_map_world_full_provision."

class FullProvisionTest(unittest.TestCase):
    def test_missing_encounter_refused_without_guessing(self):
        from tools.stoneage_map_world_owner_encount import select_owner_encount
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);server=root/"server-map";server.mkdir()
            with self.assertRaisesRegex(ValueError,"--encount"):select_owner_encount(server)
            bad=root/"encount.txt";bad.write_bytes(b"not original")
            with self.assertRaisesRegex(ValueError,"身份不一致"):select_owner_encount(server)
            self.assertEqual(bad.read_bytes(),b"not original")

    def test_compact_pinned_references(self):
        rows=compact_refs()
        self.assertEqual({k:v[0]["native_index"] for k,v in rows.items()},
                         {10651:240610,10681:240635,15402:321888,15404:321890})
    def test_existing_incomplete_gap_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"assets").mkdir()
            gap=root/"assets/world-gap.zip";gap.write_bytes(b"existing")
            paths={k:root/k for k in ("client_dat_dir","server_map_root","client_adrn")}
            with patch(M+"ordinary"),patch(M+"resolve_bundle",return_value=paths),patch(M+"generation_metadata"),patch(M+"qualify_carrier"),patch(M+"select_owner_encount",return_value=(root/"encount.txt",None)),patch(M+"inspect_complete",side_effect=ValueError("incomplete")),patch(M+"build_gap") as build:
                with self.assertRaisesRegex(ValueError,"incomplete"):provision(root,"carrier","real","palette","tw85")
                build.assert_not_called()
            self.assertEqual(gap.read_bytes(),b"existing")
            self.assertFalse((root/".expansion-install-lock").exists())
    def test_reuse_both_verified_groups(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"assets").mkdir();(root/"expansion").mkdir()
            gap=root/"assets/world-gap.zip";gap.write_bytes(b"existing")
            paths={k:root/k for k in ("client_dat_dir","server_map_root","client_adrn")}
            with patch(M+"ordinary"),patch(M+"resolve_bundle",return_value=paths),patch(M+"generation_metadata"),patch(M+"qualify_carrier"),patch(M+"select_owner_encount",return_value=(root/"encount.txt",None)),patch(M+"inspect_complete",return_value={"complete":1536}),patch(M+"expansion_check",return_value={"layouts":243}),patch(M+"build_gap") as build,patch(M+"open_bridge") as bridge:
                result=provision(root,"carrier","real","palette","tw85")
                self.assertTrue(result["reused_complete_base_gap"] and result["reused_complete_expansion"])
                self.assertFalse(result["full_1067_joint_private_acceptance"])
                build.assert_not_called();bridge.assert_not_called()
            self.assertEqual(gap.read_bytes(),b"existing")
            self.assertFalse((root/".expansion-install-lock").exists())
if __name__=="__main__":unittest.main()
