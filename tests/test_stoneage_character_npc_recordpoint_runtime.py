import unittest
from tools.stoneage_character_npc_recordpoint_runtime import parse_config,record_quote,register,IDS,LAST
from tools.stoneage_singleplayer_domain import MapPosition,InventorySlot,InventoryItem,ItemTemplateId,PlayerState,PersistentPlayerState
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState

class RecordPointTests(unittest.TestCase):
    def test_source_limits(self):
        cfg,why=parse_config(b"ID:5\nBorn:1000,2,3\nGetItem:42*2,43*1&44*1")
        self.assertEqual(why,"source_config")
        self.assertEqual(cfg["options"],(((42,2),),((43,1),(44,1))))
        for raw in (b"ID:31\nBorn:1000,2,3\nGetItem:42*1",b"ID:5\nBorn:1000,2,3",b"ID:5\nBorn:1000,2,3\nGetItem:42",
                    b"ID:5\nBorn:1000,2,3\nGetItem:"+b"42*1,"*30+b"43*1"):
            self.assertIsNone(parse_config(raw)[0])
    def test_atomic_register(self):
        cfg,_=parse_config(b"ID:5\nBorn:1000,2,3\nGetItem:42*2")
        v=dict(name="fixture",ordinary_reference_only=True)
        row=dict(record_config=cfg,record_disposition="qualified",record_options=cfg["options"],record_items={42:v})
        slots={InventorySlot(i):InventoryItem(InventorySlot(i),ItemTemplateId(42),v) for i in range(2)}
        s=LocalRuntimeSessionState("fixture","recovered25",1,MapPosition(1000,3,3),
            PersistentPlayerState(character=PlayerState(dict(gold=100)),inventory=slots))
        self.assertEqual(record_quote(s,row),("available",(0,1)))
        self.assertIs(register(s,row,confirmed=False,expected_slots=(0,1))[0],s)
        self.assertIs(register(s,row,confirmed=True,expected_slots=(0,))[0],s)
        t,why=register(s,row,confirmed=True,expected_slots=(0,1))
        self.assertEqual(why,"registered")
        self.assertEqual(t.player_state.character.fields[IDS],[5])
        self.assertEqual(t.player_state.character.fields[LAST],[5,1000,2,3])
        self.assertEqual(t.player_state.character.fields["gold"],100)
        self.assertEqual(t.player_position,s.player_position)
        self.assertFalse(t.player_state.inventory)
        self.assertEqual(len(s.player_state.inventory),2)
        self.assertEqual(register(t,row,confirmed=True,expected_slots=()),(t,"already_registered"))
if __name__=="__main__":unittest.main()
