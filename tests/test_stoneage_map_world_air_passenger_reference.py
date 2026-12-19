from dataclasses import dataclass
from types import SimpleNamespace
from unittest import TestCase
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_air_passenger_reference import passenger_reference

@dataclass(frozen=True)
class Session:
    player_position: object

class FixtureFacade:
    def read_viewport(self,s,*,radius):
        return SimpleNamespace(payload=SimpleNamespace(payload_sha256=str(s.player_position.floor_id)))

class Reference:
    def dispatch(self,facade,session,source,*,confirmed,elapsed_fixture):
        if not confirmed:return session,"CONFIRMATION_REQUIRED",0
        return Session(MapPosition(6000,46,84)),"REFERENCE_ENDPOINT",1000

class PassengerTests(TestCase):
    def test_only_terminal_is_savable(self):
        s=Session(MapPosition(2000,104,87))
        route={"points":[{"point":p,"original_payload_sha256":str(p[0])}
                         for p in ([2000,105,87],[999,10,100],[6000,46,84])]}
        f=FixtureFacade()
        _,_,fee,rows=passenger_reference(f,s,Reference(),2000,route,confirmed=True,elapsed_fixture=180)
        self.assertEqual(fee,1000)
        self.assertEqual([r["save_permitted"] for r in rows],[False,False,True])
        self.assertEqual(passenger_reference(f,s,Reference(),2000,route,confirmed=False,elapsed_fixture=180),(s,"CONFIRMATION_REQUIRED",0,[]))
        route["points"][1]["original_payload_sha256"]="wrong"
        with self.assertRaises(ValueError):
            passenger_reference(f,s,Reference(),2000,route,confirmed=True,elapsed_fixture=180)
