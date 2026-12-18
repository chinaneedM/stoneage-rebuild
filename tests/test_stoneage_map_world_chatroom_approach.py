import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import patch
from tools.stoneage_map_world_chatroom_approach import source_binding, verify_chatroom_approaches
from tools.stoneage_singleplayer_domain import MapPosition


class ChatroomApproachTest(unittest.TestCase):
    def test_binding_checks_exact_source_and_position(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            script="ticket"
            raw=b"synthetic"
            (root/script).write_bytes(raw)
            pin=sha256(raw).hexdigest()
            block=[(b"floorid",b"1012"),(b"borncorner",b"18,16,18,16"),
                   (b"enemy",b"changeevent|file:ticket")]
            self.assertEqual(source_binding(root,[block],0,1012,(18,16),script,pin,"changeevent")["xy"],[18,16])
            with self.assertRaisesRegex(ValueError,"binding drift"):
                source_binding(root,[block],0,1012,(18,15),script,pin,"changeevent")
            (root/script).write_bytes(b"mutated")
            with self.assertRaisesRegex(ValueError,"SHA drift"):
                source_binding(root,[block],0,1012,(18,16),script,pin,"changeevent")

    def test_only_verified_origin_then_issuer_save_and_no_activation(self):
        p=MapPosition(1012,10,10)
        player=N(character=N(fields={"level":1}))
        state=lambda pos:N(player_position=pos,player_state=player,world_flags={})
        saved={"actual":state(p)}
        class Facade:
            def continue_game(self,key):return saved[key]
        calls=[]
        def planner(f,s,*,rect,limit):
            calls.append(s.player_position)
            target=MapPosition(1012,rect[0],rect[1])
            return state(target),(target,),1,"REACHED_SOURCE_RECT",{}
        def replayer(f,g,key,commands,expected,slot):
            saved[slot]=expected
        rows=[dict(floor=1012,issuer=dict(xy=[18,16]),gate=dict(xy=[14,13])),
              dict(floor=2012,issuer=dict(xy=[18,16]),gate=dict(xy=[14,13]))]
        with patch("tools.stoneage_map_world_chatroom_approach.chatroom_source_rows",return_value=rows):
            result=verify_chatroom_approaches(Facade(),Facade(),{"actual":p},None,
                                              planner=planner,replayer=replayer)
            self.assertEqual(calls,[p,MapPosition(1012,17,15)])
            self.assertEqual(result["reached_both_count"],1)
            self.assertEqual(result["rows"][1]["status"],"NO_VERIFIED_FLOOR_SAVE")
            self.assertFalse(result["dialogue_dispatched"])
            self.assertFalse(result["ticket_issued"])
            self.assertEqual(result["new_verified_floor_ids"],[])
            with self.assertRaisesRegex(ValueError,"origin drift"):
                verify_chatroom_approaches(Facade(),Facade(),{"actual":MapPosition(1012,11,10)},None,
                                           planner=planner,replayer=replayer)

if __name__=="__main__":unittest.main()
