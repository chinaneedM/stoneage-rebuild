import unittest
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image
from tools.stoneage_map_world_viewport import SourceMapViewport,placements
from tools.stoneage_recovered25_region_payload import (
    EngineNeutralMapRegion, CLIENT_DAT_THREE_PLANE, EVENT_PLANE_PRESENT,
)
from tools.stoneage_local_runtime_core import WorldRegionRequest,MaterializedWorldRegion
from tools.stoneage_singleplayer_domain import MapPosition


class ViewportTest(unittest.TestCase):
    def region(self,digest="a"*64):
        p=EngineNeutralMapRegion(floor_id=1,map_width=4,map_height=4,x1=1,y1=2,x2=2,y2=3,
            tile_ids=(101,2,102,0),object_ids=(0,103,0,101),event_ids=(9,0,0,0),
            source_kind=CLIENT_DAT_THREE_PLANE,event_plane_status=EVENT_PLANE_PRESENT,payload_sha256=digest)
        return MaterializedWorldRegion(WorldRegionRequest(1,1,2,2,3,"test"),p,{"payload_sha256":digest})

    def test_projection_retains_absolute_coordinates_and_layers(self):
        rows=placements(self.region().payload)
        self.assertEqual([(r["layer"],r["xy"],r["image_key"]) for r in rows],
            [("tile",[1,3],102),("tile",[1,2],101),("parts",[2,3],101),("parts",[2,2],103)])
        self.assertEqual(rows[0]["anchor"],[128,48])

    def test_admitted_pixels_and_fail_closed_before_read(self):
        v=SourceMapViewport.__new__(SourceMapViewport)
        v.tiles="fixture";v.pins={"1.dat":(104,"a"*64)};v.ready={"1.dat":{}}
        v.images={};v.records={}
        images={i:Image.new("RGBA",(16,16),"red") for i in (101,102,103)}
        records={i:dict(xoff=0,yoff=0,width=16,height=16) for i in images}
        with patch("tools.stoneage_map_world_viewport.source_images",return_value=(images,records,{})) as load:
            with self.assertRaises(ValueError):v.frame(self.region("b"*64),MapPosition(1,1,2))
            with self.assertRaises(ValueError):v.frame(self.region(),MapPosition(2,1,2))
            load.assert_not_called()
            frame,receipt=v.frame(self.region(),MapPosition(1,1,2),size=(160,120))
            self.assertEqual(frame.size,(160,120))
            self.assertEqual(receipt["drawn_positions"],4)
            self.assertEqual(receipt["low_nonzero_not_drawn"],1)
            self.assertFalse(receipt["original_renderer_verified"])
            self.assertTrue(receipt["player_marker_only"])
            v.frame(self.region(),MapPosition(1,2,2),size=(160,120))
            self.assertEqual(load.call_count,1)
            self.assertEqual(frame.getpixel((80,60)),(255,255,255,255))

if __name__=="__main__":unittest.main()
