import unittest,struct
from io import BytesIO
from tools.stoneage_map_world_cn50_residual_original import inspect,WANTED
class CN50ResidualTest(unittest.TestCase):
    def test_full_record_absence_and_duplicate_inventory(self):
        def row(alias):
            return struct.pack("<IIIiiii",1,0,1,0,0,1,1)+bytes(48)+struct.pack("<I",alias)
        refs={k:{"status":"ABSENT_FROM_SAVED_EFFECTIVE_ALIAS_INDEX"} for k in WANTED}
        got=inspect(row(15402)+row(15402)+row(10651),BytesIO(b"x"),1,refs)
        self.assertEqual([r["full_ADRN_match_count"] for r in got],[1,0,2,0])
        self.assertTrue(all(c["status"]=="OUTSIDE_BOUNDED_RD_EXTENT" for r in got for c in r["candidates"]))
    def test_bad_extent(self):
        with self.assertRaisesRegex(ValueError,"ADRN record extent"):
            inspect(b"x",BytesIO(b""),0,{})
if __name__=="__main__":unittest.main()
