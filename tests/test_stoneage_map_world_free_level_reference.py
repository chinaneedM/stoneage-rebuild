import unittest
from tools.stoneage_map_world_free_level_reference import FreeLevelReference,plain_fields
from tools.stoneage_singleplayer_domain import MapPosition
from types import SimpleNamespace as N
from dataclasses import dataclass

@dataclass(frozen=True)
class Session:
    world_profile:str
    player_position:MapPosition
    player_state:object
    world_flags:frozenset=frozenset()

class Facade:
    def read_viewport(self,session,*,radius):return session.player_position

class FreeLevelReferenceTests(unittest.TestCase):
    def test_source_fields_do_not_split_dialogue_pipe(self):
        raw=b"WARP:10601,28,49\nFREE:LV>0\nMONEY:-1\nFreeMsg:a|b\nPartyMsg:c"
        self.assertIn("FreeMsg",plain_fields(raw,(10601,28,49)))
        for extra in (b"\nDelItem:1",b"\nFREE:LV>1",b"\nUnknown:1"):
            with self.assertRaises(ValueError):plain_fields(raw+extra,(10601,28,49))
        with self.assertRaises(ValueError):plain_fields(raw.replace(b"LV>0",b"LV>1"),(10601,28,49))
    def test_strict_reference_preserves_state(self):
        ref=FreeLevelReference((100,10918,1400,20710))
        st=N(character=N(fields={"level":1,"gold":50}))
        s=Session("recovered25",MapPosition(100,411,339),st)
        f=Facade()
        arrived,reason=ref.dispatch(f,s,100,facing=(1,0),confirmed=True)
        self.assertEqual(reason,"REFERENCE_COMPLETE")
        self.assertEqual(arrived.player_position,MapPosition(10601,28,49))
        self.assertIs(arrived.player_state,st)
        for source,face,yes in ((100,(1,0),False),(100,(-1,0),True),(999,(1,0),True)):
            self.assertIsNone(ref.dispatch(f,s,source,facing=face,confirmed=yes)[0])
        self.assertIsNone(ref.dispatch(f,Session("recovered25",MapPosition(100,410,340),st),100,facing=(1,0),confirmed=True)[0])
        self.assertIsNone(ref.dispatch(f,Session("recovered25",s.player_position,N(character=N(fields={"level":0}))),100,facing=(1,0),confirmed=True)[0])
if __name__=="__main__":unittest.main()
