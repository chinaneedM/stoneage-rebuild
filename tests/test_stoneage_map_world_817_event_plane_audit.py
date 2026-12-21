import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_817_event_plane_audit import incidence, endpoint_kind, summary, qualified_paths


class EventPlaneAuditControls(unittest.TestCase):
    def test_duplicate_arrival_distinct_floor_and_unbound_marker(self):
        a,b,c,d=(200,1,1),(817,1,1),(300,1,1),(817,2,1)
        rows=[dict(line=1,origin=a,destination=b),dict(line=2,origin=c,destination=b)]
        inc,out=incidence(rows)
        self.assertEqual(inc[b],[1,2])
        self.assertEqual(endpoint_kind(a,inc,out),"OUT_ONLY")
        self.assertEqual(endpoint_kind(b,inc,out),"IN_ONLY")
        self.assertEqual(endpoint_kind(d,inc,out),"NO_TABLE_ENDPOINT")
        cells={a:dict(status="IN_DAT",event=49152),
               b:dict(status="IN_DAT",event=49155),
               c:dict(status="NO_QUALIFIED_DAT")}
        got=summary(rows,cells)
        self.assertEqual(got["origin"]["type_counts"],{"TYPE_0":1,"NO_QUALIFIED_DAT":1})
        self.assertEqual(got["destination"]["type_counts"],{"TYPE_3":2})

    def test_casefold_original_archive_names(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            original=root/"117.DAT"
            original.write_bytes(b"synthetic")
            self.assertEqual(qualified_paths(root)["117.dat"],original)
            (root/"117.dat").write_bytes(b"conflict")
            with self.assertRaises(ValueError):
                qualified_paths(root)
