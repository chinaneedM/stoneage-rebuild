import unittest
from tools.stoneage_map_world_residual_physical import relation, match_reference

class ResidualPhysicalTest(unittest.TestCase):
    def test_duplicate_equivalence_not_selector(self):
        a=dict(status="strict",width=2,height=3,xoff=-1,yoff=0,indices_sha256="a",nonstorage_record_sha256="b")
        self.assertEqual(relation([]),"ABSENT_FROM_THIS_SOURCE")
        self.assertEqual(relation([a,a]),"PIXELS_AND_NONSTORAGE_FIELDS_EQUIVALENT")
        self.assertEqual(relation([a,{**a,"nonstorage_record_sha256":"c"}]),"PIXELS_EQUIVALENT_ATTRIBUTES_DIFFER")
        self.assertEqual(relation([a,{**a,"xoff":0}]),"DISTINCT_VISUAL_CANDIDATES")
        self.assertEqual(relation([a,{**a,"status":"not_decoded"}]),"DECODER_OR_EXTENT_UNRESOLVED")
    def test_exact_rd_geometry(self):
        a=dict(rd_sha256="r",width=2,height=3,xoff=-1,yoff=0)
        b=dict(rd_block_sha256="r",width=2,height=3,xoff=-1,yoff=0)
        self.assertTrue(match_reference(a,b))
        self.assertFalse(match_reference({**a,"yoff":1},b))
        self.assertFalse(match_reference({**a,"rd_sha256":"q"},b))
if __name__=="__main__":unittest.main()
