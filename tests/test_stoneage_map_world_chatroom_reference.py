import unittest
from tools.stoneage_map_world_chatroom_reference import ChatroomReference, dispatch_reference
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_singleplayer_domain import MapPosition, PersistentPlayerState, PlayerState, InventoryItem, InventorySlot, ItemTemplateId
from dataclasses import replace

def state(pos,items=()):
    bag={InventorySlot(i):InventoryItem(InventorySlot(i),ItemTemplateId(n),{}) for i,n in enumerate(items)}
    return LocalRuntimeSessionState("test","recovered25",1,MapPosition(*pos),
                                    PersistentPlayerState(character=PlayerState({"level":1,"gold":100}),inventory=bag))

class ChatroomReferenceTest(unittest.TestCase):
    def setUp(self):self.ref=ChatroomReference((1012,2012,3012,4012))
    def run_cmd(self,s,cmd,floor=1012,facing=(1,0),confirmed=True):
        return self.ref.execute(s,cmd,floor,facing=facing,confirmed=confirmed)
    def test_source_bounded_roundtrip_and_atomicity(self):
        s=state((1012,16,16),(1,2522))
        x=self.run_cmd(s,"issue")
        self.assertTrue(x.allowed)
        self.assertEqual(x.removed_ids,(2522,))
        self.assertEqual(x.granted_id,2521)
        self.assertEqual(len(s.player_state.inventory),2)
        self.assertFalse(self.run_cmd(x.session,"issue").allowed)
        gate=replace(x.session,player_position=MapPosition(1012,14,14))
        y=self.run_cmd(gate,"outbound",facing=(0,-1))
        self.assertTrue(y.allowed)
        self.assertEqual(y.session.player_position,MapPosition(110,37,21))
        self.assertIn(2521,[i.template_id.value for i in y.session.player_state.inventory.values()])
        back=replace(y.session,player_position=MapPosition(110,36,20))
        z=self.run_cmd(back,"inbound")
        self.assertTrue(z.allowed)
        self.assertEqual(z.session.player_position,MapPosition(1012,13,13))
        self.assertEqual(z.removed_ids,(2521,))
        self.assertEqual(z.session.player_state.character.fields["gold"],100)
        self.assertEqual([i.template_id.value for i in z.session.player_state.inventory.values()],[1])
    def test_negative_cases_do_not_mutate(self):
        s=state((1012,16,16),tuple(range(1,16)))
        self.assertEqual(self.run_cmd(s,"issue").reason,"INVENTORY_FULL")
        self.assertIs(self.run_cmd(s,"issue").session,s)
        for x in (self.run_cmd(s,"issue",confirmed=False),self.run_cmd(s,"issue",facing=(0,1)),
                  self.run_cmd(s,"issue",floor=999),self.run_cmd(s,"outbound",facing=(0,-1))):
            self.assertFalse(x.allowed);self.assertIs(x.session,s)
        gate=state((1012,14,14))
        self.assertFalse(self.run_cmd(gate,"outbound",facing=(0,-1)).allowed)
    def test_all_four_exact_landing_and_return_coordinates(self):
        for floor,y,ticket in ((1012,21,2521),(2012,25,2522),(3012,29,2523),(4012,33,2524)):
            gate=state((floor,14,14),(ticket,))
            a=self.run_cmd(gate,"outbound",floor= floor,facing=(0,-1))
            self.assertEqual(a.session.player_position,MapPosition(110,37,y))
            b=self.run_cmd(replace(a.session,player_position=MapPosition(110,36,y-1)),"inbound",floor=floor)
            self.assertEqual(b.session.player_position,MapPosition(floor,13,13))
            self.assertEqual(b.removed_ids,(ticket,))
    def test_adapter_materializes_source_and_destination_without_changing_core(self):
        class Facade:
            def __init__(self):self.calls=[]
            def read_viewport(self,s,*,radius):self.calls.append((s.player_position,radius))
        f=Facade();s=state((1012,14,14),(2521,))
        denied=dispatch_reference(f,s,self.ref,"outbound",1012,facing=(0,-1),confirmed=False)
        self.assertFalse(denied.allowed)
        self.assertEqual(f.calls,[(MapPosition(1012,14,14),1)])
        f.calls.clear()
        arrived=dispatch_reference(f,s,self.ref,"outbound",1012,facing=(0,-1),confirmed=True)
        self.assertTrue(arrived.allowed)
        self.assertEqual(f.calls,[(MapPosition(1012,14,14),1),(MapPosition(110,37,21),1)])
        self.assertEqual(s.player_position,MapPosition(1012,14,14))
if __name__=="__main__":unittest.main()
