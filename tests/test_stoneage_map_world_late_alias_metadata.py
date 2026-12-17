import unittest
from tools.stoneage_map_world_late_alias_metadata import inspect
class LateAliasTest(unittest.TestCase):
    def test_duplicate_aliases_preserve_both_and_absence_scope(self):
        def record(i,alias):
            return dict(index=str(i),map_number=str(alias),bitmapno=str(i),record_sha256=str(i)*64,
                        attr_sha256="a"*64,width="64",height="48",xoff="-32",yoff="-24",
                        hit_raw="0",atari_x="1",atari_y="1")
        p=[record(0,15402),record(1,15402)]
        pairs=[dict(patch_index=str(i),bitmapno=str(i),patch_record_sha256=p[i]["record_sha256"],
                    native_exact_indices=str(i),rd_sha256="b"*64,rd_status="HEADER_MATCH") for i in range(2)]
        n=[{**p[i],"rd_sha256":"b"*64,"rd_status":"HEADER_MATCH"} for i in range(2)]+[{"index":"2"}]
        r=inspect(p,pairs,n,patch_count=2,native_count=3,wanted=(15402,15404))
        self.assertEqual(r["native_only_records"],1)
        self.assertEqual(r["rows"][0]["patch_physical_match_count"],2)
        self.assertEqual(r["rows"][1]["status"],"ABSENT_FROM_FULL_PATCH_INDEX_NOT_FULL_NATIVE")
        with self.assertRaisesRegex(ValueError,"native identity drift"):
            inspect(p,pairs,[{**n[0],"rd_sha256":"c"*64},*n[1:]],patch_count=2,native_count=3)
if __name__=="__main__":unittest.main()
