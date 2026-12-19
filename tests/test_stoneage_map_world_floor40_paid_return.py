from unittest import TestCase
from tools.stoneage_map_world_floor40_paid_return import PaidReturnReference,RETURN_SITES
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_singleplayer_domain import MapPosition,PersistentPlayerState,PlayerState

class Facade:
    def read_viewport(self,session,*,radius):
        return session.player_position

def state(gold):
    return LocalRuntimeSessionState("test","recovered25",1,MapPosition(40,1,9),
        PersistentPlayerState(character=PlayerState({"level":1,"gold":gold})))

class Floor40PaidReturnTests(TestCase):
    def test_exact_fee_and_rejection(self):
        r=PaidReturnReference(RETURN_SITES);f=Facade();s=state(300)
        out,status,fee=r.dispatch(f,s,(1,8),facing=(0,-1),confirmed=True)
        self.assertEqual((status,fee),("REFERENCE_COMPLETE",300))
        self.assertEqual(out.player_position,MapPosition(31401,92,27))
        self.assertEqual(out.player_state.character.fields["gold"],0)
        self.assertEqual(s.player_state.character.fields["gold"],300)
        poor=state(299)
        self.assertEqual(r.dispatch(f,poor,(1,8),facing=(0,-1),confirmed=True),
                         (poor,"INSUFFICIENT_STONE",0))
        self.assertEqual(r.dispatch(f,s,(1,8),facing=(0,-1),confirmed=False),
                         (s,"CONFIRMATION_REQUIRED",0))
        self.assertEqual(r.dispatch(f,s,(1,8),facing=(0,1),confirmed=True),
                         (s,"POSITION_OR_FACING_REQUIRED",0))
        self.assertEqual(r.dispatch(f,state(None),(1,8),facing=(0,-1),confirmed=True)[1],"UNKNOWN_STONE")
