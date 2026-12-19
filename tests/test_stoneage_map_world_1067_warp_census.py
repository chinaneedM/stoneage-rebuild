from types import SimpleNamespace
from unittest import TestCase
from tools.stoneage_map_world_1067_warp_census import classify

def row(a,rect,b,dest,timed=False,i=0):
    return SimpleNamespace(source_floor=a,source_rect=rect,destination_floor=b,
        destination_x=dest[0],destination_y=dest[1],conditional_time=timed,placement_id=i)

class WarpCensusTests(TestCase):
    def test_holds_and_ordinary(self):
        rows=[row(1,(1,1,1,1),2,(0,0)),row(1,(2,2,2,2),2,(0,0),True),
              row(1,(3,3,4,4),2,(0,0)),row(1,(5,5,5,5),130,(0,0)),
              row(1,(6,6,6,6),2,(0,0)),row(1,(6,6,6,6),2,(1,1)),
              row(1,(7,7,7,7),2,(0,0)),row(2,(0,0,0,0),3,(0,0))]
        sizes={1:(10,10),2:(10,10),130:(10,10)}
        result=classify(rows,sizes,{1},{(1,7,7)})
        self.assertEqual([r["status"] for r in result],[
            "ORDINARY_GEOMETRY_CANDIDATE","TIMED_WARP_HELD","RECTANGLE_WARP_HELD",
            "UNRESOLVED_SERVER_VARIANT","COMPETING_SOURCE_HELD","COMPETING_SOURCE_HELD",
            "EXISTING_ACTIVE_SOURCE_HELD","ENDPOINT_OUTSIDE_1067"])
