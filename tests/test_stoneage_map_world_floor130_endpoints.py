from unittest import TestCase
from tools.stoneage_map_world_floor130_endpoints import components,layout_summary

class Floor130EndpointTests(TestCase):
    def test_cardinal_mask_no_diagonal_or_event_inference(self):
        walk=lambda x,y:(x,y) in {(0,0),(1,0),(2,1)}
        groups,sizes=components(3,2,walk)
        self.assertEqual(sorted(sizes),[1,2])
        self.assertNotEqual(groups[1,0],groups[2,1])
        points={(1,0):{"classic_source"},(1,1):{"dialogue_landing"}}
        server=layout_summary(3,2,walk,points)
        client=layout_summary(3,2,walk,points,[0,3,0,0,0,0])
        self.assertFalse(server["event_plane_present"])
        self.assertIsNone(server["endpoint_rows"][0]["event_low"])
        self.assertEqual(client["endpoint_rows"][0]["event_low"],3)
        self.assertEqual(server["endpoint_rows"][1]["adjacent_walkable"],2)


    def test_directed_search_stops_at_other_held_sources(self):
        from tools.stoneage_map_world_floor130_endpoints import held_distances
        allowed = lambda a,b: b[0] > a[0]
        self.assertEqual(held_distances(4,1,(0,0),allowed,{(1,0)}),{(0,0):0,(1,0):1})
        self.assertEqual(held_distances(4,1,(1,0),allowed,{(1,0)}),{(1,0):0,(2,0):1,(3,0):2})
        self.assertEqual(held_distances(4,1,(3,0),allowed,set()),{(3,0):0})

    def test_local_reference_does_not_dispatch(self):
        from tools.stoneage_map_world_floor130_endpoints import route_reference
        origins = (1000,2000,3000,4000,110)
        classic = [{"source":[141,0,0,0,0],"destination":[130,1,1]},
                   {"source":[141,1,0,1,0],"destination":[130,2,1]}]
        dialogue = [{"source_floor":f,"target":[130,3,i+1]} for i,f in enumerate(origins)]
        dialogue += [{"source_floor":130,"source_rect":[5,i+1,5,i+1],"target":[f,1,1]}
                     for i,f in enumerate(origins)]
        points = {(5,i+1):{"dialogue_source"} for i in range(5)}
        points[(4,0)] = {"classic_source"}
        result = route_reference(points,classic,dialogue,lambda a,b:True)
        self.assertEqual(len(result["rows"]),7)
        self.assertEqual(len(result["rows"][0]["dialogue_adjacent_approaches"]),5)
        self.assertFalse(result["interaction_verified"])
        self.assertEqual(result["actual_arrivals"],[])
        self.assertEqual(result["new_active_edges"],0)
