import unittest
from tools.stoneage_map_world_dojo_paid_reference import DojoPaidReference,source_fields
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_singleplayer_domain import MapPosition,PersistentPlayerState,PlayerState

class Facade:
    def read_viewport(self,session,*,radius):return session.player_position

def session(level,gold):
    return LocalRuntimeSessionState("test","recovered25",1,MapPosition(1020,17,12),
                                    PersistentPlayerState(character=PlayerState({"level":level,"gold":gold})))

class PaidDojoTests(unittest.TestCase):
    def test_exact_empty_free_and_fee(self):
        raw=b"WARP:1021,400,130\nFREE:\nMONEY:LV*5\nFreeMsg:a\nPayMsg:%4d %8d\nPartyMsg:a\nMoneyMsg:a"
        self.assertEqual(source_fields(raw,1021)[b"FREE"],b"")
        for mutated in (raw.replace(b"LV*5",b"LV*6"),raw.replace(b"FREE:",b"FREE:LV>0"),raw+b"\nDelItem:1"):
            with self.assertRaises(ValueError):source_fields(mutated,1021)
    def test_atomic_fee_and_confirmation(self):
        f=Facade();r=DojoPaidReference((1020,3020));s=session(3,20)
        got,reason,fee=r.dispatch(f,s,1020,facing=(1,0),confirmed=True)
        self.assertEqual((reason,fee),("REFERENCE_COMPLETE",15))
        self.assertEqual(got.player_position,MapPosition(1021,400,130))
        self.assertEqual(got.player_state.character.fields["gold"],5)
        self.assertEqual(s.player_state.character.fields["gold"],20)
        self.assertEqual(r.dispatch(f,s,1020,facing=(1,0),confirmed=False),(s,"CONFIRMATION_REQUIRED",0))
        poor=session(3,14)
        self.assertEqual(r.dispatch(f,poor,1020,facing=(1,0),confirmed=True),(poor,"INSUFFICIENT_STONE",0))
if __name__=="__main__":unittest.main()
