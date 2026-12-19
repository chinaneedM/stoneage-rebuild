from unittest import TestCase
from copy import deepcopy
import json
from tools.stoneage_map_world_residual_67_catalog import ROOT,SERVER_SEED,SERVER_BLOB,partition
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_inventory_audit import ci_result

class Residual67Tests(TestCase):
    def test_source_partition_and_147_held(self):
        seed=json.loads(pinned(ROOT/SERVER_SEED,SERVER_BLOB))
        census=ci_result("SOURCE-CENSUS")
        c,s=partition(census,seed)
        self.assertEqual((len(c),len(s)),(50,17))
        self.assertNotIn(147,s)
        bad=deepcopy(seed)
        bad["rows"][0]["source_sha256"]="a"*64
        with self.assertRaisesRegex(ValueError,"server gap identity"):
            partition(census,bad)
