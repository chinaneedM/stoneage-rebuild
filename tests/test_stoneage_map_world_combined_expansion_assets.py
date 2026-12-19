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

    def test_expansion_save_root_separate(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import patch
        from tools.stoneage_map_world_start import configure_expansion
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=root/"local";p.touch()
            with patch("tools.stoneage_map_world_start.default_saves",return_value=root/"regular"):
                a=SimpleNamespace(expansion_1067=True,expansion_carrier=p,expansion_first=p,
                    expansion_residual=p,saves=None,priority_ingress=None)
                self.assertTrue(configure_expansion(a))
                self.assertEqual(a.saves,root/"map-expansion-1067-r2")
                self.assertFalse(a.priority_ingress)
                a.saves=root/"regular"
                with self.assertRaisesRegex(ValueError,"固定独立存档"):
                    configure_expansion(a)
                normal=SimpleNamespace(expansion_1067=False,expansion_carrier=None,
                    expansion_first=None,expansion_residual=None,saves=None,priority_ingress=None)
                self.assertFalse(configure_expansion(normal))
                self.assertEqual(normal.saves,root/"regular")
                self.assertTrue(normal.priority_ingress)

    def test_owner_direct_rejects_partial_stack(self):
        from tools.stoneage_map_world_947_stack_candidate import run
        with self.assertRaisesRegex(ValueError,"owner direct mode requires"):
            run(*([None]*7),owner_direct=True)

    def test_owner_direct_casefold_and_exact_pin(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from hashlib import sha256
        from tools.stoneage_map_world_947_stack_candidate import owner_dat_paths,read_owner_dat
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            upper=root/"40.DAT"
            raw=b"original bytes"
            upper.write_bytes(raw)
            pin=(len(raw),sha256(raw).hexdigest())
            paths=owner_dat_paths(root)
            self.assertEqual(paths["40.dat"],upper)
            self.assertEqual(read_owner_dat(paths,{"40.dat":pin}),{"40.dat":raw})
            with self.assertRaisesRegex(ValueError,"owner DAT source identity"):
                read_owner_dat(paths,{"40.dat":(len(raw),"0"*64)})
            with self.assertRaisesRegex(ValueError,"owner DAT missing"):
                read_owner_dat(paths,{"41.dat":pin})

    def test_runtime_metadata_trace_excludes_owner_files(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from tools.stoneage_map_world_runtime_expansion_viewport import trace_runtime_metadata,metadata_rows
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            file=root/"research/recovered/derived.json"
            file.parent.mkdir(parents=True)
            file.write_bytes(b"{}")
            owner=root/"runtime.dat"
            owner.write_bytes(b"private")
            with trace_runtime_metadata(root) as paths:
                file.read_bytes()
                owner.read_bytes()
            rows=metadata_rows(root,paths)
            self.assertEqual(set(rows),{"research/recovered/derived.json"})
            self.assertEqual(rows["research/recovered/derived.json"]["bytes"],2)

    def test_explicit_1067_desktop_admits_regional_route(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from tools.stoneage_map_world_start import make_facade
        a=SimpleNamespace(expansion_1067=True,expansion_carrier=None,client_dat_dir=None,
            npc_dir=None,server_map_root=None,setup=None,mapset=None,client_adrn=None)
        sentinel=object()
        with patch("tools.stoneage_map_world_947_stack_candidate.run",return_value={"runtime_viewport":sentinel}) as run:
            self.assertIs(make_facade(a),sentinel)
            self.assertTrue(run.call_args.kwargs["floor40_ingress"])
            self.assertTrue(run.call_args.kwargs["regional_floor40_ingress"])
            self.assertTrue(run.call_args.kwargs["floor40_pair"])
            self.assertTrue(run.call_args.kwargs["include_residual_client"])
