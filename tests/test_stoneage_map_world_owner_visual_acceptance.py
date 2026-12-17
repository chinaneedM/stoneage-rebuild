import unittest
from types import SimpleNamespace as N
from PIL import Image
from tools.stoneage_map_world_owner_visual_acceptance import sample_positions,sweep
from tools.stoneage_recovered25_region_payload import CLIENT_DAT_THREE_PLANE

class OwnerVisualAcceptanceTest(unittest.TestCase):
    def test_samples_cover_late_aliases_and_center(self):
        keys,points,late=sample_positions(3,2,[101,0,10651,0,0,0],[0,0,0,15402,0,0])
        self.assertEqual(keys,[101,10651,15402])
        self.assertEqual(late,{10651:(2,0),15402:(0,1)})
        self.assertIn((1,1),points)
        self.assertIn((0,0),points)
        with self.assertRaisesRegex(ValueError,"extent"):sample_positions(3,2,[1],[2])

    def test_actual_loader_called_once_per_unique_key_and_failed_floor_retained(self):
        d="a"*64
        definition=N(width=2,height=2,provenance=N(payload_sha256=d))
        topology=N(maps={1:definition,2:definition,3:definition})
        def full(floor):
            return (2,2,(101,0,0,0),(0,0,0,999 if floor==3 else 102),(0,)*4,d,CLIENT_DAT_THREE_PLANE,"EVENT")
        provider=N(_full_payload=full,materialize_region=lambda q:N(request=q))
        calls=[]
        def load(batch):
            calls.append(batch)
            return ({k:object() for k in batch},{k:{} for k in batch},None)
        def frame(region,p,*,size):
            q=region.request
            return Image.new("RGB",size),dict(floor=q.floor_id,payload_sha256=d,
                rectangle=(q.x1,q.y1,q.x2,q.y2),exact_runtime_DAT_planes_verified=True,
                exact_runtime_LS2MAP_planes_verified=False,drawn_positions=2)
        viewport=N(map09=N(qualified_image_keys=lambda:{101,102},load=load),frame=frame,images={},records={})
        result=sweep(provider,topology,viewport,"fixture")
        self.assertEqual(calls,[{101,102}])
        self.assertEqual(result["passed_floor_count"],2)
        self.assertEqual(result["failed_floor_count"],1)
        self.assertEqual(result["failed"][0]["floor_id"],3)
        self.assertFalse(result["all_canonical_floors_sampled"])
        self.assertFalse(result["full_world_rendered"])
        self.assertFalse(result["player_state_or_saves_modified"])
        self.assertTrue(sweep(provider,topology,viewport,"fixture",floors=[1])["passed_floor_count"]==1)
    def test_portable_verify_dispatch_and_default_report_path(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from tools.stoneage_map_world_portable_entry import verify_maps
        with tempfile.TemporaryDirectory() as d:
            bundle=Path(d)
            with patch("tools.stoneage_map_world_owner_visual_acceptance.run",return_value=2) as run:
                self.assertEqual(verify_maps(["--bundle",d,"--floor","100"]),2)
                root,output,floors=run.call_args.args
                self.assertEqual(root,bundle.resolve())
                self.assertEqual(output.parent,bundle.resolve()/"reports")
                self.assertEqual(output.suffix,".json")
                self.assertEqual(floors,[100])
                self.assertTrue(output.parent.is_dir())
                self.assertFalse(output.exists())
if __name__=="__main__":unittest.main()
