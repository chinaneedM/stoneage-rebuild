from types import SimpleNamespace
from unittest import TestCase
from PIL import Image
from tools.stoneage_map_world_residual_observation import Observer,load_index

class FakeBridge:
    layouts={"DAT/1":{"geometry":[4,3],"source_kind":"DAT","event_plane_absent":False},
             "LS2MAP/2":{"geometry":[2,2],"source_kind":"LS2MAP","event_plane_absent":True}}
    def has_floor(self,f):return f in (1,2)
    def layout_key(self,f):return "DAT/1" if f==1 else "LS2MAP/2"
    def original_region(self,key,*rect):
        self.rect=rect
        return SimpleNamespace(floor_id=1 if key=="DAT/1" else 2,
                               tile_ids=(100,),object_ids=(0,),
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


    def test_mixed_visual_collision_sources(self):
        o=Observer(FakeBridge(),{1:{"source_kind":"RECOVERED25_SERVER_COLLISION"}})
        o.select(1)
        _,meta=o.frame()
        self.assertEqual(meta["visual_source"],"DAT")
        self.assertEqual(meta["collision_source"],"RECOVERED25_SERVER_COLLISION")
        self.assertFalse(meta["event_plane_absent"])

    def test_event_plane_mismatch_rejected(self):
        bridge=FakeBridge()
        bridge.layouts=dict(bridge.layouts, **{"DAT/1":{"geometry":[4,3],
                            "source_kind":"DAT","event_plane_absent":True}})
        o=Observer(bridge,{1:{"source_kind":"RECOVERED25_SERVER_COLLISION"}})
        o.select(1)
        with self.assertRaises(ValueError):o.frame()


    def test_empty_center_uses_nearest_original_graphic(self):
        from tools.stoneage_map_world_residual_observation import initial_camera
        class BlankCenter:
            def original_region(self,key,*rect):
                return SimpleNamespace(tile_ids=(0,),object_ids=(0,))
            def original(self,key):
                t=[0]*400
                t[0]=120
                t[19*20+10]=101
                return 20,20,t,[0]*400,None
        self.assertEqual(initial_camera(BlankCenter(),"DAT/1",20,20),(10,19))

    def test_original_name_scope_and_exact_layout(self):
        from tools.stoneage_map_world_residual_observation import load_names,observation_labels
        names=load_names()
        self.assertEqual(sum(bool(r["name"]) for r in names.values()),56)
        self.assertEqual(names[104]["name"],"元神宮|0")
        self.assertIsNone(names[600]["name"])
        chosen={f:names[f] for f in (104,600)}
        bridge=SimpleNamespace(layout_key=lambda f:chosen[f]["layout"],
            layouts={r["layout"]:{"source_sha256":r["payload_sha256"]} for r in chosen.values()})
        self.assertEqual(observation_labels(bridge,chosen,chosen),{104:"104 · 元神宮|0",600:"600"})
        bridge.layouts[chosen[104]["layout"]]["source_sha256"]="wrong"
        with self.assertRaises(ValueError):observation_labels(bridge,chosen,chosen)
