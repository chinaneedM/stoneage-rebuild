import struct
from unittest import TestCase
from tools.stoneage_map_world_cross_version_ten_resource_screen import map_planes,alias_scope,selected_tokens,sample_frames,sample_centers

class TenResourceScreenTests(TestCase):
    def test_ordinal_alias_scope(self):
        w,h,p=map_planes(struct.pack("<II6H",2,1,60,101,0,102,999,0))
        self.assertEqual((w,h),(2,1))
        self.assertEqual(alias_scope(p),({101,102},{60,101,102}))
        with self.assertRaises(ValueError):map_planes(b"")

    def test_scopes_and_scene(self):
        from PIL import Image
        self.assertEqual(len(selected_tokens("tw85")),7)
        self.assertEqual(len(selected_tokens("dec2003")),3)
        self.assertFalse(selected_tokens("tw85")&selected_tokens("dec2003"))
        _,_,p=map_planes(struct.pack("<II3H",1,1,101,0,0))
        self.assertEqual(sample_frames(1,1,p,{}, {})[0]["status"],"HELD_MISSING_VISUAL_ALIAS")
        samples=sample_frames(1,1,p,{101:Image.new("RGBA",(8,8),(10,20,30,255))},{101:(0,0)})
        self.assertEqual(samples[0]["status"],"REFERENCE_FRAME_RENDERED")

    def test_nonempty_anchor(self):
        w=h=20
        p=[[0]*(w*h) for _ in range(3)]
        p[0][3*w+4]=101
        p[1][15*w+13]=102
        self.assertIn((4,3),sample_centers(w,h,p))
        self.assertIn((13,15),sample_centers(w,h,p))
