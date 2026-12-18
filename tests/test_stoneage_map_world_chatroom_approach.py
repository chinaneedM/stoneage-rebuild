import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import patch
from tools.stoneage_map_world_chatroom_approach import source_binding, verify_chatroom_approaches, front_cell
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
                   (b"enemy",b"changeevent|file:ticket"),(b"dir",b"6")]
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
        rows=[dict(floor=1012,issuer=dict(xy=[18,16],direction=6),gate=dict(xy=[14,13],direction=4)),
              dict(floor=2012,issuer=dict(xy=[18,16],direction=6),gate=dict(xy=[14,13],direction=4))]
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

    def test_counter_fallback_uses_exact_facing_endpoint_and_reopens(self):
        p=MapPosition(1012,15,21)
        player=N(character=N(fields={"level":1}))
        state=lambda pos:N(player_position=pos,player_state=player,world_flags={})
        saved={"actual":state(p)}
        class Facade:
            def continue_game(self,key):return saved[key]
        calls=[]
        def planner(f,s,*,rect,limit):
            calls.append((s.player_position,rect))
            if rect==(17,15,19,17):return None,(),44,"DIRECTED_FRONTIER_EXHAUSTED",{}
            target=MapPosition(1012,rect[0],rect[1])
            return state(target),(target,),1,"REACHED_SOURCE_RECT",{}
        def replayer(f,g,key,commands,expected,slot):saved[slot]=expected
        issuer=dict(xy=[18,16],direction=6)
        gate=dict(xy=[14,13],direction=4)
        self.assertEqual(front_cell(issuer,2),(16,16))
        self.assertEqual(front_cell(gate,1),(14,14))
        with patch("tools.stoneage_map_world_chatroom_approach.chatroom_source_rows",return_value=[dict(floor=1012,issuer=issuer,gate=gate)]):
            result=verify_chatroom_approaches(Facade(),Facade(),{"actual":p},None,planner=planner,replayer=replayer)
        self.assertEqual(calls,[(p,(17,15,19,17)),(p,(16,16,16,16)),(MapPosition(1012,16,16),(14,14,14,14))])
        self.assertEqual(result["counter_and_gate_count"],1)
        self.assertEqual(result["rows"][0]["issuer_attempts"][0]["status"],"DIRECTED_FRONTIER_EXHAUSTED")
        self.assertFalse(result["facing_state_verified"])
        self.assertFalse(result["dialogue_dispatched"])


    def test_timed_warp_original_exact_token_binding(self):
        from tools.stoneage_map_world_chatroom_approach import match_timed_block
        block=[(b"floorid",b"1000"),(b"borncorner",b"63,117,63,117"),
               (b"enemy",b"npcgen_warp|1011|10|15|M")]
        fs={b"npcgen_warp":b"warp"}
        source=(1000,63,117);target=(1011,10,15)
        self.assertTrue(match_timed_block(block,source,target,"M",fs))
        self.assertFalse(match_timed_block(block,source,target,"A",fs))
        self.assertFalse(match_timed_block(block,source,(1014,10,15),"M",fs))
        self.assertFalse(match_timed_block(block,source,target,"M",{b"npcgen_warp":b"warpman"}))
        self.assertFalse(match_timed_block(block,(1000,63,118),target,"M",fs))
        with self.assertRaises(ValueError):
            match_timed_block(block+[block[-1]],source,target,"M",fs)


    def test_exact_original_phase_and_wrong_phase_denial(self):
        from tools.stoneage_map_world_chatroom_approach import recovered25_reference_phase,timed_reference_allowed,timed_reference_step
        self.assertEqual([recovered25_reference_phase(h) for h in (0,200,201,300,301,700,701,930,931,1023)],
                         [2,2,3,3,0,0,1,1,2,2])
        self.assertEqual([sum(timed_reference_allowed(t,h) for h in range(1024)) for t in ("N","M","A")],[400,230,294])
        with self.assertRaises(ValueError):timed_reference_allowed("X",100)
        with self.assertRaises(ValueError):recovered25_reference_phase(1024)
        with self.assertRaises(ValueError):recovered25_reference_phase(True)
        s=MapPosition(1000,63,117);t=MapPosition(1011,10,15)
        state=N(player_position=MapPosition(1000,63,116),world_profile="recovered25")
        self.assertEqual(timed_reference_step(None,state,s,t,"M",100),(None,"TIME_DENIED"))
        state.player_position=MapPosition(1000,1,1)
        self.assertEqual(timed_reference_step(None,state,s,t,"M",800),(None,"SOURCE_NOT_ADJACENT"))

if __name__=="__main__":unittest.main()
