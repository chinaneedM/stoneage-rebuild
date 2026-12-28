import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools import stoneage_quest_portable_metadata as meta


class QuestPortableMetadata(unittest.TestCase):
    def test_exact_package_metadata(self):
        rows=meta.metadata_manifest()
        self.assertEqual(len(rows),42)
        self.assertEqual(sum(r["bytes"] for r in rows.values()),6994867)
        self.assertTrue(all(k.startswith("research/recovered/") and Path(k).suffix in (".json",".txt") for k in rows))

    def test_fresh_process_uses_only_allowlisted_recovered_metadata(self):
        script="""import sys,os,json
from pathlib import Path
from tools import stoneage_quest_portable_metadata as m
root=(m.ROOT/m.REC).resolve()
allowed={(m.ROOT/p).resolve() for p in m.metadata_pins()}
def guard(event,args):
    if event=='open' and isinstance(args[0],(str,bytes)):
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(root) and p not in allowed:
            raise ValueError('unlisted derived quest metadata: '+p.name)
sys.addaudithook(guard)
print(json.dumps(m.source_preflight(),sort_keys=True))
"""
        out=subprocess.check_output([sys.executable,"-c",script],cwd=meta.ROOT,text=True)
        result=json.loads(out)
        self.assertEqual(result["exchange_cases"],55)
        self.assertEqual(result["exchange_sections"],14)
        self.assertEqual(result["exchange_sites"],12)
        self.assertEqual(result["keyword_cases"],6)
        self.assertEqual(result["courier_stages"],12)
        self.assertFalse(result["private_resources_loaded"])

    def test_missing_metadata_fails_closed(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises((OSError,ValueError)):
                meta.metadata_files(tmp)

    def test_fixed_owner_entry_and_no_legacy_save(self):
        base=["--bundle","fixture","--expansion-1067","--npc-live-reference","--npc-fixed-reference",
              "--npc-shop-itemset","item","--npc-shop-catalogue","catalogue","--npc-enemy-data","enemy"]
        with patch.object(meta,"source_preflight",return_value={}), \
                patch("tools.stoneage_map_world_npc_reference_materials.full_start_args",return_value=base):
            args=meta.owner_start_args("fixture")
            self.assertEqual(args[:len(base)],base)
            self.assertEqual(args[-4:],["--quest-reference",str(meta.ROOT/meta.REC/meta.INDEX),
                                       "--quest-runtime","--quest-exchange-runtime"])
            self.assertNotIn("--saves",args)
        self.assertTrue(meta.isolated_save_selftest())
