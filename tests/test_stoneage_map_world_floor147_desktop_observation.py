from unittest import TestCase
from types import SimpleNamespace
from tools.stoneage_map_world_floor147_desktop_observation import VariantObserver

class VariantObserverTests(TestCase):
    def test_explicit_scope_and_camera(self):
        items={"extra/147":SimpleNamespace(width=30,height=30),
               "family/147":SimpleNamespace(width=180,height=180)}
        o=VariantObserver(items,None,{}, {})
        self.assertIsNone(o.key)
        with self.assertRaises(ValueError):o.current()
        with self.assertRaises(ValueError):o.select("147")
        o.select("extra/147");o.pan(500,500)
        self.assertEqual((o.x,o.y),(29,29))
        o.select("family/147")
        self.assertEqual((o.x,o.y),(90,90))
        o.pan(-500,-500)
        self.assertEqual((o.x,o.y),(0,0))
