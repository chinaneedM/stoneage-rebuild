from unittest import TestCase
from tools.stoneage_map_world_classic_frontier_source_bindings import row_key,RECEIPT,BLOB
from tools.stoneage_map_world_missing_floor_audit import pinned
import json
from collections import Counter

class ClassicSourceBindingTests(TestCase):
    def test_exact_numeric_scope(self):
        q=json.loads(pinned(RECEIPT,BLOB))["result"]
        self.assertEqual(len(q["rows"]),78)
        rows=[r for r in q["rows"] if r["source"][0] in {5107,30607,30689} and r["status"]=="ORDINARY_GEOMETRY_CANDIDATE"]
        self.assertEqual(len(rows),10)
        self.assertEqual(Counter(r["source"][0] for r in rows),{5107:2,30607:1,30689:7})
        self.assertEqual(len(set(map(row_key,rows))),10)
