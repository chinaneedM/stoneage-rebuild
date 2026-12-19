import struct
import tempfile
from pathlib import Path
from unittest import TestCase
from tools.stoneage_map_world_cross_version_original_ten import row

class OriginalTenTests(TestCase):
    def test_ordinal_only(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"1214.dat"
            p.write_bytes(struct.pack("<IIHHH",1,1,1,2,3))
            r=row(p,1214,"fixture")
            self.assertEqual(r["geometry"],[1,1])
            self.assertEqual([x["ordinal"] for x in r["planes"]],[1,2,3])
            self.assertFalse(r["native_collision_verified"])
            self.assertFalse(r["authenticated_deployed_floor"])
