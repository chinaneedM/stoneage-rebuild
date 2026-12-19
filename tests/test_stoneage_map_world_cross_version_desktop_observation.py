from unittest import TestCase
from tools.stoneage_map_world_cross_version_desktop_observation import Observer
from tools.stoneage_map_world_cross_version_region_observation import CrossVersionObservationProvider

class DesktopObserverTests(TestCase):
    def test_camera_and_profile(self):
        p=CrossVersionObservationProvider({1214:(2,1,[(0,0),(0,0),(0,1)],set(),set())},{},
            pins={1214:("fixture",[2,1])})
        o=Observer(p,{},{})
        o.pan(-20,-20)
        self.assertEqual((o.x,o.y),(0,0))
        self.assertFalse(o.probe(1,0))
        self.assertEqual((o.x,o.y),(0,0))
        o.pan(20,20)
        self.assertEqual((o.x,o.y),(1,0))
        self.assertFalse(o.probe(1,0))
        self.assertEqual(o.frame()[0].size,(640,480))
        with self.assertRaises(ValueError):o.select(1000)
