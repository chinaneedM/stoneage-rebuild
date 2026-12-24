import unittest
from types import SimpleNamespace
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_character_npc_random_region_map_gate import classify

class RegionGateTests(unittest.TestCase):
    def test_partition_and_reciprocal_requirement(self):
        p=MapPosition(100,1,1)
        topo=SimpleNamespace(is_valid_position=lambda q:0<=q.x<=2 and 0<=q.y<=2,active_warp_at=lambda q:None)
        reg=SimpleNamespace(query=lambda q:SimpleNamespace(objects=()))
        router=SimpleNamespace(routed_step_verdict=lambda **k:SimpleNamespace(decision=SimpleNamespace(allowed=True)))
        self.assertEqual(classify(p,topo,reg,router,set()),"LOCAL_RECIPROCAL_ENTRY")
        self.assertEqual(classify(p,topo,reg,router,{p}),"RESERVED")
        reg.query=lambda q:SimpleNamespace(objects=(1,) if q==p else ())
        self.assertEqual(classify(p,topo,reg,router,set()),"OCCUPIED")
        reg.query=lambda q:SimpleNamespace(objects=())
        router.routed_step_verdict=lambda **k:SimpleNamespace(decision=SimpleNamespace(allowed=k["destination"]==p))
        self.assertEqual(classify(p,topo,reg,router,set()),"NO_LOCAL_RECIPROCAL_ENTRY")
        topo.active_warp_at=lambda q:object() if q==p else None
        self.assertEqual(classify(p,topo,reg,router,set()),"ACTIVE_WARP")
        self.assertEqual(classify(MapPosition(100,3,3),topo,reg,router,set()),"OUTSIDE_TOPOLOGY")
