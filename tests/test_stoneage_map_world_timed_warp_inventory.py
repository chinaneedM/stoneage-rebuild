import unittest
from tools.stoneage_map_world_timed_warp_inventory import (
    timed_matches, graph_context, geometry_rows, PINS,
)


class TimedInventoryTest(unittest.TestCase):
    def test_geometry_scope(self):
        self.assertEqual(len(PINS),14)
        self.assertEqual(len({t[0] for _,t in PINS}),11)
        with self.assertRaisesRegex(ValueError,"row count"):
            geometry_rows("")

    def test_rectangle_and_raw_token(self):
        block=[(b"floorid",b"400"),(b"borncorner",b"96,119,98,119"),
               (b"enemy",b"npcgen_warp|41|11|8|N")]
        rows=timed_matches(block,{b"npcgen_warp":b"warp"},PINS)
        self.assertEqual({r["source"] for r in rows},{(400,96,119),(400,97,119),(400,98,119)})
        self.assertEqual({r["token"] for r in rows},{"N"})
        self.assertEqual(timed_matches(block,{b"npcgen_warp":b"warpman"},PINS),[])
        self.assertEqual(timed_matches(block[:-1]+[(b"enemy",b"npcgen_warp|41|11|8")],
                                      {b"npcgen_warp":b"warp"},PINS),[])

    def test_graph_does_not_use_timed_edges(self):
        def edge(a,b,t):return dict(source=(a,0,0),target=(b,0,0),timed=t)
        rows=[edge(1006,6000,True),edge(6000,400,False),edge(400,41,True),edge(41,400,False)]
        r=graph_context(rows,400)
        self.assertFalse(r["raw_geometry_birth_reachable"])
        self.assertEqual(r["raw_ordinary_ancestor_floors"],[41,400,6000])
        self.assertEqual(r["raw_ordinary_birth_intersection"],[])


if __name__=="__main__":
    unittest.main()
