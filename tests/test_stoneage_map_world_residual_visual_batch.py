from hashlib import sha256
import struct
from unittest import TestCase
from tools.stoneage_map_world_residual_visual_batch import actual_aliases, make_request


class ResidualVisualBatchTests(TestCase):
    def test_actual_aliases_ignore_events_and_low_controls(self):
        raw=struct.pack("<II6H",2,1,101,60,0,102,999,101)
        self.assertEqual(actual_aliases(raw,len(raw),sha256(raw).hexdigest()),(2,1,{101,102}))
        with self.assertRaises(ValueError):
            actual_aliases(raw,len(raw),"0"*64)
        with self.assertRaises(ValueError):
            short=raw[:-1]
            actual_aliases(short,len(short),sha256(short).hexdigest())

    def test_deduplicate_request(self):
        rows=[dict(floor_id=1,missing_image_aliases=[10,20]),dict(floor_id=2,missing_image_aliases=[20,30])]
        self.assertEqual(make_request(rows)["missing_distinct_aliases"],3)
