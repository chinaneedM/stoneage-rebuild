from unittest import TestCase
from tools.stoneage_map_world_combined_expansion_assets import join_records,select_layout

class CombinedExpansionAssetsTests(TestCase):
    def test_exact_common_records_only(self):
        a={1:{"sha":"same","late":False},2:{"sha":"x"}}
        b={1:{"sha":"same","late":False},3:{"sha":"y"}}
        result,shared=join_records(a,b)
        self.assertEqual(set(result),{1,2,3})
        self.assertEqual(shared,{1})
        with self.assertRaisesRegex(ValueError,"cross-pack image identity conflict"):
            join_records(a,{1:{"sha":"same","late":True}})

    def test_147_requires_explicit_variant(self):
        floors={147:["extra","family"],40:["DAT/40"]}
        layouts={"extra":{"floor":147},"family":{"floor":147},"DAT/40":{"floor":40}}
        self.assertEqual(select_layout(floors,layouts,40),"DAT/40")
        self.assertEqual(select_layout(floors,layouts,147,"family"),"family")
        with self.assertRaisesRegex(ValueError,"no default layout"):
            select_layout(floors,layouts,147)
        with self.assertRaisesRegex(ValueError,"explicit layout outside"):
            select_layout(floors,layouts,40,"extra")

    def test_observer_cannot_run_on_partial_stack(self):
        from tools.stoneage_map_world_947_stack_candidate import run
        with self.assertRaisesRegex(ValueError,"observer requires full 1067"):
            run(*([None]*7),inspect_stack=lambda stack:None)

    def test_runtime_binding_rejects_wrong_provenance_before_render(self):
        from types import SimpleNamespace
        from tools.stoneage_map_world_combined_expansion_assets import ExpansionAssetBridge
        from tools.stoneage_map_world_twenty_visual_candidate import region
        p=region(40,1,1,(100,),(0,),(0,),"a"*64,0,0)
        request=SimpleNamespace(floor_id=40,x1=0,y1=0,x2=0,y2=0,world_profile="recovered25")
        v=SimpleNamespace(payload=p,request=request,provenance={"payload_sha256":"b"*64})
        pos=SimpleNamespace(floor_id=40,x=0,y=0)
        with self.assertRaisesRegex(ValueError,"runtime region provenance mismatch"):
            ExpansionAssetBridge.render_runtime_frame(None,v,pos)
        request.x2=1
        with self.assertRaisesRegex(ValueError,"runtime rectangle mismatch"):
            ExpansionAssetBridge.render_runtime_frame(None,v,pos)
