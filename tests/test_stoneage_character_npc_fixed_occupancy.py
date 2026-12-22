import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_singleplayer_domain import MapPosition

class QualificationTests(unittest.TestCase):
    def test_no_duplicate_or_reserved_or_warp_admission(self):
        row=dict(key=("a.create",0),floor=1000,x=3,y=4,role="TownPeople")
        p=MapPosition(1000,3,4)
        top=SimpleNamespace(is_valid_position=lambda q:q.floor_id==1000 and q.x<10 and q.y<10,legacy_warps=[])
        registry=RuntimeDynamicOccupancyRegistry()
        router=SimpleNamespace(routed_step_verdict=lambda **kw:SimpleNamespace(decision=SimpleNamespace(allowed=True)))
        profile=SimpleNamespace(rule_for_functionset=lambda _:SimpleNamespace(initial_overable=True))
        status,obj=qualification(row,top,registry,router,set(),profile)
        self.assertEqual(status,"QUALIFIED_TEMPORARY_ADDITION")
        self.assertEqual(obj.position,p)
        self.assertTrue(obj.overable)
        self.assertEqual(qualification(row,top,registry,router,{p},profile)[0],"RESERVED_EXISTING_REFERENCE_OR_BIRTH")
        registry.upsert(obj)
        self.assertEqual(qualification(row,top,registry,router,set(),profile)[0],"EXISTING_OCCUPANT")
        registry.remove(obj.object_id);top.legacy_warps=[SimpleNamespace(source=p,active=True)]
        self.assertEqual(qualification(row,top,registry,router,set(),profile)[0],"ACTIVE_WARP_CELL")
        top.legacy_warps=[]
        router.routed_step_verdict=lambda **kw:SimpleNamespace(decision=SimpleNamespace(allowed=False))
        self.assertEqual(qualification(row,top,registry,router,set(),profile)[0],"NO_QUALIFIED_NEIGHBOR_ENTRY")
if __name__=="__main__":unittest.main()
