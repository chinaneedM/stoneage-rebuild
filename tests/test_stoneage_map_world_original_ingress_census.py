import unittest
from tools.stoneage_map_world_original_ingress_census import scan_file

class IngressCensusControls(unittest.TestCase):
    def test_literal_boundaries_and_bounds(self):
        raw=b"WARP:817,146,19|ITEM:1817,2,3|WARP:30022,99,1\nNPCPOINT:148, 1, 2"
        hits,rows=scan_file(raw,{817:(200,200),30022:(50,50),148:(10,10)})
        self.assertEqual(dict(hits),{817:1,30022:1,148:1})
        self.assertEqual([r["point"] for r in rows],[[817,146,19],[30022,99,1],[148,1,2]])
        self.assertEqual([r["in_qualified_dat"] for r in rows],[True,False,True])
        self.assertEqual([r["key"] for r in rows],["WARP","WARP","NPCPOINT"])
