from unittest import TestCase
from tools.stoneage_map_world_twenty_visual_candidate import plane_slice, region


class TwentyVisualCandidateTests(TestCase):
    def test_rectangular_event_plane_preserved(self):
        self.assertEqual(plane_slice(tuple(range(12)),4,1,1,2,2),(5,6,9,10))
        p=region(40,4,3,tuple(range(12)),tuple(range(12,24)),tuple(range(24,36)),"a"*64,2,1,radius=1)
        self.assertEqual(p.event_ids,(25,26,27,29,30,31,33,34,35))
        self.assertEqual((p.x1,p.y1,p.x2,p.y2),(1,0,3,2))
