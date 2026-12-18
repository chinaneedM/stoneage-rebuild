import unittest
from tools.stoneage_map_world_airplane_reference import AirplaneEndpointReference,WAIT
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_singleplayer_domain import MapPosition,PersistentPlayerState,PlayerState,InventorySlot,InventoryItem,ItemTemplateId

class Facade:
    def read_viewport(self,state,*,radius):return state.player_position

def session(gold,position=MapPosition(2000,104,86),item=None):
    state=PersistentPlayerState(character=PlayerState({"level":1,"gold":gold}))
    if item is not None:
        slot=InventorySlot(0)
        state.inventory[slot]=InventoryItem(slot,ItemTemplateId(item),{})
    return LocalRuntimeSessionState("test","recovered25",1,position,state)

class AirplaneEndpointTests(unittest.TestCase):
    def test_exact_paid_endpoint_and_fail_closed(self):
        f=Facade();r=AirplaneEndpointReference(((2000,(403,)),(4000,(403,))))
        s=session(1000)
        out,reason,fee=r.dispatch(f,s,2000,confirmed=True,elapsed_fixture=WAIT)
        self.assertEqual((reason,fee,out.player_position),("REFERENCE_ENDPOINT",1000,MapPosition(6000,46,84)))
        self.assertEqual(out.player_state.character.fields["gold"],0)
        self.assertEqual(s.player_state.character.fields["gold"],1000)
        for bad,source,confirmed,elapsed,why in (
            (s,2000,False,WAIT,"CONFIRMATION_REQUIRED"),(s,2000,True,179,"WAIT_FIXTURE_REQUIRED"),
            (session(999),2000,True,WAIT,"INSUFFICIENT_OR_UNKNOWN_STONE"),
            (session(1000,MapPosition(2000,100,100)),2000,True,WAIT,"ADJACENT_SOURCE_REQUIRED"),
            (session(1000,item=403),2000,True,WAIT,"DENIED_ITEM"),(s,5100,True,WAIT,"UNQUALIFIED_SOURCE")):
            self.assertEqual(r.dispatch(f,bad,source,confirmed=confirmed,elapsed_fixture=elapsed),(bad,why,0))
        allowed=session(1000,item=2403)
        self.assertEqual(r.dispatch(f,allowed,2000,confirmed=True,elapsed_fixture=WAIT)[1],"REFERENCE_ENDPOINT")

if __name__=="__main__":unittest.main()
