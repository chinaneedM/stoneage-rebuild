import unittest
from tools.stoneage_map_world_airplane_return_reference import ReverseEndpointReference,STATION,TARGET,WAIT
from tools.stoneage_singleplayer_domain import MapPosition
from tests.test_stoneage_map_world_airplane_reference import Facade,session

class ReverseReferenceTest(unittest.TestCase):
    def test_reverse_paid_and_denials(self):
        f=Facade();r=ReverseEndpointReference((403,))
        p=MapPosition(6000,43,84);s=session(1000,p)
        got,reason,fee=r.dispatch(f,s,confirmed=True,elapsed_fixture=WAIT)
        self.assertEqual((got.player_position,reason,fee),(TARGET,"REVERSE_REFERENCE_ENDPOINT",1000))
        self.assertEqual(got.player_state.character.fields["gold"],0)
        self.assertEqual(s.player_state.character.fields["gold"],1000)
        for bad,confirm,wait,reason in (
            (s,False,WAIT,"CONFIRMATION_REQUIRED"),(s,True,179,"WAIT_FIXTURE_REQUIRED"),
            (session(999,p),True,WAIT,"INSUFFICIENT_OR_UNKNOWN_STONE"),
            (session(1000,STATION),True,WAIT,"ADJACENT_REFERENCE_STATION_REQUIRED"),
            (session(1000,p,item=403),True,WAIT,"DENIED_ITEM")):
            self.assertEqual(r.dispatch(f,bad,confirmed=confirm,elapsed_fixture=wait),(bad,reason,0))
        self.assertEqual(r.dispatch(f,session(1000,p,item=2403),confirmed=True,elapsed_fixture=WAIT)[1],
                         "REVERSE_REFERENCE_ENDPOINT")
