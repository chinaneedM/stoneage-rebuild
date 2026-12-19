from unittest import TestCase
from io import BytesIO
from PIL import Image
from tools.stoneage_map_world_tw85_155_pixels import readback, references


class TW85BatchTests(TestCase):
    def test_readback_flips_indexed_rows(self):
        im=Image.frombytes("P",(2,2),b"\x01\x02\x03\x04")
        im.putpalette([0]*768)
        buf=BytesIO()
        im.save(buf,format="PNG")
        readback(buf.getvalue(),b"\x03\x04\x01\x02",2,2)
        with self.assertRaises(ValueError):
            readback(buf.getvalue(),b"\x01\x02\x03\x04",2,2)

    def test_reject_wrong_reference_scope(self):
        with self.assertRaises(ValueError):
            references(dict(checks_passed=5,run_id=50484641842,job_id=155773951293,
                            result=dict(requested=[],tw85_patch_join=dict(rows=[]))))
