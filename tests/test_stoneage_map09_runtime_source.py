import unittest
from hashlib import sha256
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch
import struct
import tempfile
from pathlib import Path
import zipfile
from PIL import Image
from tools.stoneage_map09_runtime_source import Map09RuntimeSource,identity
from tools.stoneage_map_world_viewport import SourceMapViewport
from tools.stoneage_recovered25_region_payload import EngineNeutralMapRegion, CLIENT_DAT_THREE_PLANE, EVENT_PLANE_PRESENT
from tools.stoneage_local_runtime_core import WorldRegionRequest,MaterializedWorldRegion
from tools.stoneage_singleplayer_domain import MapPosition


class SourceTests(unittest.TestCase):
    def fixture(self):
        src=Map09RuntimeSource.__new__(Map09RuntimeSource)
        src._file=None;src._last=None
        self.addCleanup(src.close)
        raw=struct.pack("<II12H",2,2,101,2,0,101,0,0,101,0,9,0,0,0)
        src.maps={"1":dict(source_bytes=len(raw),source_sha256=identity(raw)[1],geometry=[2,2])}
        dat=BytesIO()
        with zipfile.ZipFile(dat,"w") as z:z.writestr("1.dat",raw)
        src._dat=zipfile.ZipFile(dat)
        image=Image.new("RGBA",(16,16),"red");png=BytesIO();image.save(png,format="PNG");rawpng=png.getvalue()
        src.records={"101":dict(candidate_PNG_sha256=identity(rawpng)[1],
            candidate_RGBA_sha256=sha256(image.tobytes()).hexdigest(),width=16,height=16,xoff=0,yoff=0)}
        arc=BytesIO()
        with zipfile.ZipFile(arc,"w") as z:z.writestr("tiles/101.png",rawpng)
        src._zip=zipfile.ZipFile(arc)
        return src

    def test_gap_pack_hash_inventory_and_precedence(self):
        from tools.stoneage_map_world_gap_assets import GapAssets
        im=Image.new("P",(1,1),1)
        im.putpalette([0,0,0,0,255,0]+[0]*762)
        out=BytesIO();im.save(out,format="PNG",transparency=0)
        raw=out.getvalue()
        row=dict(alias=102,status="strict",width=1,height=1,xoff=-1,yoff=2,
                 candidate_png_sha256=sha256(raw).hexdigest(),indices_sha256=sha256(b"\x01").hexdigest())
        with tempfile.TemporaryDirectory() as d, patch(
                "tools.stoneage_map_world_gap_assets.load_receipt",
                return_value={"decode":{"records":[row]}}):
            path=Path(d)/"gap.zip"
            with zipfile.ZipFile(path,"w") as z:z.writestr("tiles/102.png",raw)
            src=self.fixture();src._world_gap=GapAssets(path)
            self.assertEqual(src.qualified_image_keys(),{101,102})
            images,records,_=src.load({101,102})
            self.assertEqual(images[101].getpixel((0,0)),(255,0,0,255))
            self.assertEqual(images[102].getpixel((0,0)),(0,255,0,255))
            self.assertEqual(records[102]["xoff"],-1)
            src._world_gap.close()
            with zipfile.ZipFile(path,"w") as z:z.writestr("tiles/102.png",raw+b"x")
            src._world_gap=GapAssets(path)
            with self.assertRaisesRegex(ValueError,"gap PNG identity"):src.load({102})
            src._world_gap.close()
            with zipfile.ZipFile(path,"w") as z:z.writestr("tiles/103.png",raw)
            with self.assertRaisesRegex(ValueError,"gap image archive inventory"):GapAssets(path)

    def test_wrong_archive_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"bad.zip";path.write_bytes(b"not an admitted archive")
            with self.assertRaisesRegex(ValueError,"archive identity"):Map09RuntimeSource(path)

    def test_combined_pack_rejects_wrong_identity_and_legacy_mixture(self):
        src=self.fixture()
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"bad.zip";path.write_bytes(b"not the combined village pack")
            with self.assertRaisesRegex(ValueError,"combined village archive identity"):
                src._open_village_all(path)
            with self.assertRaisesRegex(ValueError,"choose combined village image supplement"):
                Map09RuntimeSource(path,village_exit=path,village_all=path)
        self.assertFalse(src.has_full_server_image_inventory(1000,"a"*64))

    def test_exact_planes_and_png(self):
        src=self.fixture();w,h,digest,planes=src.floor(1)
        args=dict(floor_id=1,map_width=w,map_height=h,payload_sha256=digest,
                  x1=0,y1=0,x2=1,y2=1,tile_ids=planes[0],object_ids=planes[1],event_ids=planes[2])
        src.verify_region(SimpleNamespace(**args))
        for bad in (dict(event_ids=(0,0,0,0)),dict(tile_ids=(0,0,0,0)),dict(object_ids=(0,0,0,0)),
                    dict(payload_sha256="b"*64),dict(x2=2),dict(floor_id=2)):
            with self.assertRaises(ValueError):src.verify_region(SimpleNamespace(**{**args,**bad}))
        images,records,_=src.load({101})
        self.assertEqual(images[101].getpixel((0,0)),(255,0,0,255))
        with self.assertRaises(ValueError):src.load({102})
        src.records["101"]["candidate_RGBA_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"pixel identity"):src.load({101})

    def test_partial_floor_never_claims_full_admission_and_rejects_unqualified_images(self):
        src=self.fixture()
        src.partial_maps=src.maps
        src.maps={}
        src.village_records={}
        w,h,digest,planes=src.floor(1)
        self.assertTrue(src.supports_partial_floor(1))
        self.assertEqual(src.maps,{})
        p=EngineNeutralMapRegion(floor_id=1,map_width=w,map_height=h,x1=0,y1=0,x2=1,y2=1,
            tile_ids=planes[0],object_ids=planes[1],event_ids=planes[2],
            source_kind=CLIENT_DAT_THREE_PLANE,event_plane_status=EVENT_PLANE_PRESENT,payload_sha256=digest)
        region=MaterializedWorldRegion(WorldRegionRequest(1,0,0,1,1,"test"),p,{"payload_sha256":digest})
        v=SourceMapViewport.__new__(SourceMapViewport)
        v.map09=src;v.images={};v.records={}
        v.pins={"1.dat":(32,digest)};v.ready={}
        _,receipt=v.frame(region,MapPosition(1,0,0),size=(160,120))
        self.assertTrue(receipt["partial_floor_viewport_only"])
        src.records={}
        # Even a previously cached bitmap must not bypass the partial gate.
        with self.assertRaisesRegex(ValueError,"unqualified image"):
            v.frame(region,MapPosition(1,0,0),size=(160,120))
        from dataclasses import replace
        with self.assertRaisesRegex(ValueError,"plane differs"):
            src.verify_region(replace(p,event_ids=(0,0,0,0)))

    def test_full_dat_inventory_admits_only_qualified_partial_rectangles(self):
        src=self.fixture()
        old=src.maps.pop("1")
        src._all_dat_pins={"1.dat":(old["source_bytes"],old["source_sha256"])}
        self.assertTrue(src.supports_partial_floor(1))
        self.assertFalse(src.supports_partial_floor(2))
        w,h,digest,planes=src.floor(1)
        p=EngineNeutralMapRegion(1,w,h,0,0,1,1,*planes,
            CLIENT_DAT_THREE_PLANE,EVENT_PLANE_PRESENT,digest)
        src.verify_region(p)
        src.records={}
        with self.assertRaisesRegex(ValueError,"unqualified image"):
            src.verify_region(p)
        src._last=None
        src._all_dat_pins["1.dat"]=(old["source_bytes"],"0"*64)
        with self.assertRaisesRegex(ValueError,"DAT identity"):
            src.floor(1)

    def test_lineage_DAT_supplement_exact_source_and_no_old_override(self):
        from tools.stoneage_map09_runtime_source import LineageDATSupplement
        from tools.stoneage_world_map_library import StableLaterMapCandidate
        raw=struct.pack("<II12H",2,2,101,2,0,101,0,0,101,0,9,0,0,0)
        digest=identity(raw)[1]
        row=StableLaterMapCandidate("2.dat",2,2,2,len(raw),digest,1,3)
        with tempfile.TemporaryDirectory() as d, patch(
                "tools.stoneage_map09_runtime_source.LINEAGE_SUPPLEMENT_FLOORS",frozenset({2})), patch(
                "tools.stoneage_world_map_library.parse_stable_later_map_manifest",
                return_value=SimpleNamespace(candidates=[row])):
            path=Path(d)/"2.dat";path.write_bytes(raw)
            src=self.fixture()
            src._lineage_dat=LineageDATSupplement(d,{"1.dat":(len(raw),digest)})
            self.assertEqual(src.supplemental_dat_pin(2),(len(raw),digest))
            self.assertTrue(src.supports_partial_floor(2))
            self.assertFalse(src.supports_partial_floor(3))
            w,h,got,planes=src.floor(2)
            p=EngineNeutralMapRegion(2,w,h,0,0,1,1,*planes,
                CLIENT_DAT_THREE_PLANE,EVENT_PLANE_PRESENT,got)
            region=MaterializedWorldRegion(WorldRegionRequest(2,0,0,1,1,"test"),p,{"payload_sha256":got})
            v=SourceMapViewport.__new__(SourceMapViewport)
            v.map09=src;v.images={};v.records={};v.pins={};v.ready={}
            _,receipt=v.frame(region,MapPosition(2,0,0),size=(160,120))
            self.assertTrue(receipt["partial_floor_viewport_only"])
            from dataclasses import replace
            with self.assertRaisesRegex(ValueError,"plane differs"):
                src.verify_region(replace(p,event_ids=(0,0,0,0)))
            src.records={}
            with self.assertRaisesRegex(ValueError,"unqualified image"):
                v.frame(region,MapPosition(2,0,0),size=(160,120))
            with self.assertRaisesRegex(ValueError,"overlaps old"):
                LineageDATSupplement(d,{"2.dat":(len(raw),"0"*64)})
            v.pins={"2.dat":(len(raw),"0"*64)}
            with self.assertRaisesRegex(ValueError,"exact admitted DAT"):
                v.frame(region,MapPosition(2,0,0),size=(160,120))
            path.write_bytes(raw[:-1]+b"x")
            src._last=None
            with self.assertRaisesRegex(ValueError,"lineage DAT identity"):
                src.floor(2)

    def test_pinned_duplicate_receipt_and_reject_drift(self):
        import copy,json
        from tools.stoneage_map_world_gap_assets import DUPLICATE_REPORT,equivalent_records
        receipt=json.loads(DUPLICATE_REPORT.read_bytes())
        self.assertEqual(set(equivalent_records(receipt)),{8326,8327,8328,15999})
        bad=copy.deepcopy(receipt)
        bad["audit"]["rows"][0]["candidates"][1]["indices_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"duplicate equivalence drift"):
            equivalent_records(bad)

    def test_late_visual_receipt_scope_and_exact_pixel_pin(self):
        import copy,json
        from tools.stoneage_map_world_gap_assets import LATE_REPORT,late_visual_records,LATE_IDS
        receipt=json.loads(LATE_REPORT.read_bytes())
        rows=late_visual_records(receipt)
        self.assertEqual(set(rows),LATE_IDS)
        self.assertTrue(all(r["source_kind"].startswith("LATER_PC") for r in rows.values()))
        bad=copy.deepcopy(receipt)
        bad["audit"]["rows"][0]["candidates"][0]["png_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"late visual source identity drift"):
            late_visual_records(bad)
        bad=copy.deepcopy(receipt)
        bad["audit"]["cross_version_equivalence_verified"]=True
        with self.assertRaisesRegex(ValueError,"late source receipt scope"):
            late_visual_records(bad)

    def test_viewport_checks_all_planes_before_draw(self):
        src=self.fixture();w,h,digest,planes=src.floor(1)
        v=SourceMapViewport.__new__(SourceMapViewport)
        v.map09=src;v.images={};v.records={}
        v.pins={"1.dat":(32,digest)};v.ready={"1.dat":{}}
        p=EngineNeutralMapRegion(floor_id=1,map_width=w,map_height=h,x1=0,y1=0,x2=1,y2=1,
            tile_ids=planes[0],object_ids=planes[1],event_ids=planes[2],
            source_kind=CLIENT_DAT_THREE_PLANE,event_plane_status=EVENT_PLANE_PRESENT,payload_sha256=digest)
        r=MaterializedWorldRegion(WorldRegionRequest(1,0,0,1,1,"test"),p,{"payload_sha256":digest})
        frame,receipt=v.frame(r,MapPosition(1,0,0),size=(160,120))
        self.assertEqual(frame.size,(160,120))
        self.assertTrue(receipt["exact_runtime_DAT_planes_verified"])
        self.assertFalse(receipt["original_renderer_verified"])
        from dataclasses import replace
        bad=MaterializedWorldRegion(r.request,replace(p,event_ids=(0,0,0,0)),r.provenance)
        with self.assertRaisesRegex(ValueError,"plane differs"):v.frame(bad,MapPosition(1,0,0))


if __name__=="__main__":unittest.main()
