import gzip
import hashlib
import tempfile
import unittest
from pathlib import Path
from tools.stoneage_map_world_residual_alias_catalog import inspect_catalog

class ResidualAliasTest(unittest.TestCase):
    def test_effective_alias_join_not_bitmap_number_guess(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            def write(name,txt):
                raw=gzip.compress(txt.encode(),mtime=0)
                (p/name).write_bytes(raw)
                return len(raw),hashlib.sha256(raw).hexdigest()
            ap=write("ADRN-R1.tsv.gz","index\tbitmapno\tadder\tsize\txoff\tyoff\twidth\theight\trd_flag\trd_width\trd_height\trd_size_field\tattr_sha256\trd_block_sha256\n0\t8327\t0\t16\t0\t0\t1\t1\t0\t1\t1\t16\ta\tb\n1\t42\t16\t16\t0\t0\t1\t1\t0\t1\t1\t16\tc\td\n")
            cp=write("COLLISION-ATTR-R1.tsv.gz","map_number\tadrn_index\tbitmapno\tatari_x\tatari_y\thit_raw\thit_flag\tpriority_type\theight_flag\n8326\t1\t42\t0\t0\t1\t1\t0\t0\n")
            rows=inspect_catalog(p,ap,cp,2,1,(8326,8327))
            self.assertEqual(rows[0]["adrn_record"]["bitmapno"],42)
            self.assertEqual(rows[1]["status"],"ABSENT_FROM_SAVED_EFFECTIVE_ALIAS_INDEX")
            with self.assertRaises(ValueError):inspect_catalog(p,(ap[0],"x"),cp,2,1,(8326,))
if __name__=="__main__":unittest.main()
