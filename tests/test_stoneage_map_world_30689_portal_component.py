from unittest import TestCase
from tools.stoneage_map_world_30689_portal_component import local_paths,graph_routes,FLOOR

class PortalComponentTests(TestCase):
    def test_stops_at_portals_and_held(self):
        a=local_paths(5,1,(0,0),{(2,0),(4,0)},set(),lambda p,q:True)
        self.assertEqual(a,{(2,0):2})
        self.assertEqual(local_paths(5,1,(0,0),{(4,0)},{(1,0)},lambda p,q:True),{})
    def test_conditional_graph(self):
        transfers={(1,0):(FLOOR,2,0),(3,0):(30691,4,5)}
        routes,reached=graph_routes((0,0),transfers,{(0,0):{(1,0):1},(2,0):{(3,0):1}})
        self.assertEqual(set(routes),{30691})
        self.assertEqual(len(routes[30691]),2)
        self.assertEqual(reached,{(0,0),(2,0)})
