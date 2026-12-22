import unittest
from types import MappingProxyType
from tools.stoneage_singleplayer_domain import MapPosition,PlayerState,PersistentPlayerState
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_character_npc_recovery_runtime import parse_window_config,quote_mp,recover_mp

def fixture(level=10,mp=17,gold=100):
    return LocalRuntimeSessionState("fixture","recovered25",1,MapPosition(1000,2,3),
        PersistentPlayerState(character=PlayerState(MappingProxyType(dict(level=level,mp=mp,max_mp=100,gold=gold,exp=7)))),
        frozenset({"existing"}))

ROW={"role":"WindowHealer","mp_recovery_config":(10,500,2000,2)}

class RecoveryTests(unittest.TestCase):
    def test_config(self):
        self.assertEqual(parse_window_config(b"10|0.5|2.0|2"),ROW["mp_recovery_config"])
        self.assertEqual(parse_window_config(b"1|40|60|1"),(1,40000,60000,1))
        for value in (b"10|.5|2|2",b"10|0|2|2",b"10|0.5|2|0",b"1|2|3|4|5"):
            self.assertIsNone(parse_window_config(value))
    def test_actual_cost_and_preservation(self):
        s=fixture()
        self.assertEqual(quote_mp(s,ROW),("available",20))
        changed,reason=recover_mp(s,ROW,confirmed=True,expected_charge=20)
        self.assertEqual(reason,"healed")
        self.assertEqual(dict(changed.player_state.character.fields),dict(level=10,mp=100,max_mp=100,gold=80,exp=7))
        self.assertEqual(s.player_state.character.fields["mp"],17)
        self.assertEqual(changed.world_flags,s.world_flags)
        self.assertEqual(changed.player_position,s.player_position)
        self.assertIs(recover_mp(s,ROW,confirmed=False,expected_charge=20)[0],s)
        self.assertIs(recover_mp(s,ROW,confirmed=True,expected_charge=19)[0],s)
        self.assertIs(recover_mp(changed,ROW,confirmed=True,expected_charge=20)[0],changed)
        self.assertEqual(quote_mp(fixture(gold=19),ROW),("not_enough_gold",20))
        self.assertEqual(quote_mp(fixture(level=9,gold=0),ROW),("available",0))
        self.assertEqual(quote_mp(fixture(mp=100),ROW),("already_full",0))
        self.assertEqual(quote_mp(s,dict(ROW,role="Healer")),("unqualified",None))
if __name__=="__main__":unittest.main()
