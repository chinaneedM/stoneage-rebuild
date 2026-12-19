from hashlib import sha256
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
from unittest import TestCase

from tools.stoneage_map_world_outside_inventory import candidate_pins, inspect_planes, visual_gap_request


class OutsideInventoryTests(TestCase):
    def test_candidate_scope_and_duplicates(self):
        rows=[dict(floor=f,bytes=14,source_sha256="a"*64) for f in [40,*range(100,118)]]
        report=dict(original_inventory=826,source_screen_count=19,rows=rows)
        self.assertEqual(len(candidate_pins(report)),19)
        rows[-1]=rows[0]
        with self.assertRaises(ValueError):
            candidate_pins(report)

    def test_exact_three_planes_and_old_alias_count(self):
        raw=struct.pack("<II6H",2,1,15999,1,0,15999,0,3)
        row=dict(bytes=len(raw),source_sha256=sha256(raw).hexdigest(),
                 geometry=[2,1],old_missing_alias_occurrences={"15999":2})
        with TemporaryDirectory() as tmp:
            dat=Path(tmp)/"40.dat"
            dat.write_bytes(raw)
            w,h,t,p,e=inspect_planes(dat,row)
            self.assertEqual((w,h,list(t),list(p),list(e)),(2,1,[15999,1],[0,15999],[0,3]))
            row["old_missing_alias_occurrences"]["15999"]=1
            with self.assertRaises(ValueError):
                inspect_planes(dat,row)
            row["old_missing_alias_occurrences"]["15999"]=2
            dat.write_bytes(raw[:-1]+b"x")
            with self.assertRaises(ValueError):
                inspect_planes(dat,row)

    def test_visual_gap_request_deduplicates_aliases(self):
        got=visual_gap_request([dict(floor=1,missing_visual_aliases=[13540,14640]),
                                dict(floor=2,missing_visual_aliases=[13540]),
                                dict(floor=3,missing_visual_aliases=[])])
        self.assertEqual(got["missing_distinct_aliases"],2)
        self.assertEqual([r["floor_id"] for r in got["visual_gap_details"]],[1,2])
