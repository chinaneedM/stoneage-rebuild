from unittest import TestCase
from tools.stoneage_map_world_exact_reciprocal_batch import classify,load

class ReciprocalBatchTests(TestCase):
    def test_pinned_scope(self):
        rows,cells=load()
        self.assertEqual(len(rows),46)
        self.assertEqual(len(cells),46)
        self.assertEqual(sum(r["line"]<r["reverse_line"] for r in rows),23)

    def test_conflicting_and_duplicate_origins_held(self):
        def row(line,a,b):
            return dict(line=line,origin=a,destination=b,flags=["NONE","NULL","NULL"],
                        both_endpoints_exact_later_layouts=True,original_same_geometry_lines=[],
                        later_reverse_geometry_present=True)
        a,b,c=(1,2,3),(2,4,5),(3,6,7)
        r,s=row(1,a,b),row(2,b,a)
        self.assertEqual(len(classify([r,s])),2)
        self.assertEqual(classify([r,s,row(3,a,c)]),[])
        self.assertEqual(classify([r,s,row(3,a,b)]),[])
