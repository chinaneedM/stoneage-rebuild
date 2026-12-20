from unittest import TestCase
from tools.stoneage_map_world_three_blocked_components import component,GROUPS

class BlockedComponentsTests(TestCase):
    def test_portal_mask_stops_continuation(self):
        self.assertEqual(component(4,1,(0,0),lambda p,q:True,{(1,0)}),{(0,0):0,(1,0):1})
        self.assertEqual(len(component(4,1,(0,0),lambda p,q:True,set())),4)
    def test_exact_missing_scope(self):
        self.assertEqual(len({v for _,ids in GROUPS.values() for v in ids}),30)
