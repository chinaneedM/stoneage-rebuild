from types import SimpleNamespace
from unittest import TestCase
from PIL import Image
from tools.stoneage_map_world_residual_observation import Observer,load_index

class FakeBridge:
    layouts={"DAT/1":{"geometry":[4,3]},"LS2MAP/2":{"geometry":[2,2]}}
    def has_floor(self,f):return f in (1,2)
    def layout_key(self,f):return "DAT/1" if f==1 else "LS2MAP/2"
    def original_region(self,key,*rect):
        self.rect=rect
        return SimpleNamespace(floor_id=1 if key=="DAT/1" else 2,
                               event_ids=() if key=="DAT/1" else None)
    def render_region(self,p,x,y,*,size,explicit_layout):
        return Image.new("RGBA",size),{"payload_sha256":"fixture","drawn_positions":0}

class ResidualObservationTests(TestCase):
    def test_index_scope(self):
        self.assertEqual(len(load_index()),226)
    def test_camera_is_not_player(self):
        bridge=FakeBridge()
        o=Observer(bridge,{1:{"source_kind":"RECOVERED25_CLIENT_HITMAP_RECONSTRUCTION"},
                           2:{"source_kind":"RECOVERED25_SERVER_COLLISION"}})
        self.assertIsNone(o.floor)
        with self.assertRaises(ValueError):o.select(3)
        o.select(1)
        o.pan(100,100)
        self.assertEqual((o.x,o.y),(3,2))
        self.assertEqual(o.frame()[0].size,(640,480))
        self.assertEqual(bridge.rect,(0,0,3,2))
        o.select(2)
        o.pan(-100,-100)
        self.assertEqual((o.x,o.y),(0,0))
        self.assertEqual(o.frame()[0].size,(640,480))
