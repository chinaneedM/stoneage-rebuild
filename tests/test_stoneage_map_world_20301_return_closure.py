import unittest
from types import SimpleNamespace
from tools.stoneage_map_world_20301_return_closure import find_exit
from tools.stoneage_singleplayer_domain import MapPosition

class ReturnClosureControls(unittest.TestCase):
    def test_directed_same_floor_reset_and_timed_rejection(self):
        a,b,c,d=(MapPosition(20301,x,1) for x in (1,2,3,4))
        target=MapPosition(200,1,1)
        class Graph:
            def is_valid_position(self,p):
                return p in (a,b,c,d,target)
            def active_warp_at(self,p):
                if p==b:return SimpleNamespace(active=True,time_token=None,destination=c)
                if p==d:return SimpleNamespace(active=True,time_token=None,destination=target)
        path,landing,_,status=find_exit(Graph(),a,lambda p,q:True)
        self.assertEqual((path,landing,status),((b,d),target,"REACHED"))
        path,landing,_,status=find_exit(Graph(),a,lambda p,q:q!=d)
        self.assertEqual((path,landing,status),((),None,"EXHAUSTED"))
