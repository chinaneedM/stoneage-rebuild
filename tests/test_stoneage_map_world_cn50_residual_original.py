import unittest,struct
from hashlib import sha256
from io import BytesIO
from tools.stoneage_map_world_cn50_residual_original import inspect,WANTED,reference_checks
class CN50ResidualTest(unittest.TestCase):
    def test_full_record_absence_and_duplicate_inventory(self):
        def row(alias):
            return struct.pack("<IIIiiii",1,0,1,0,0,1,1)+bytes(48)+struct.pack("<I",alias)
        refs={k:{"status":"ABSENT_FROM_SAVED_EFFECTIVE_ALIAS_INDEX"} for k in WANTED}
        got=inspect(row(15402)+row(15402)+row(10651),BytesIO(b"x"),1,refs)
        self.assertEqual([r["full_ADRN_match_count"] for r in got],[1,0,2,0])
        self.assertTrue(all(c["status"]=="OUTSIDE_BOUNDED_RD_EXTENT" for r in got for c in r["candidates"]))
    def test_exact_catalogue_attr_slice_and_storage_fields(self):
        raw=b"synthetic RD"
        record=struct.pack("<IIIiiii",7,12,len(raw),-32,-24,64,48)+bytes(range(52))
        ref=dict(index=3,bitmapno=7,adder=12,size=len(raw),xoff=-32,yoff=-24,width=64,height=48,
                 attr_sha256=sha256(record[28:]).hexdigest(),rd_block_sha256=sha256(raw).hexdigest())
        self.assertTrue(all(reference_checks(3,record,raw,ref).values()))
        self.assertFalse(reference_checks(3,record,raw,{**ref,"attr_sha256":sha256(record).hexdigest()})["attr_sha256"])
        self.assertFalse(reference_checks(3,record,raw,{**ref,"adder":13})["adder"])
    def test_bad_extent(self):
        with self.assertRaisesRegex(ValueError,"ADRN record extent"):
            inspect(b"x",BytesIO(b""),0,{})
if __name__=="__main__":unittest.main()
