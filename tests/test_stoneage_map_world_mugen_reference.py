import unittest
from dataclasses import dataclass,replace
from types import SimpleNamespace
from tools.stoneage_map_world_mugen_reference import PINS,qualified_400_receipt,adjacent_goals,ordinary_return_reentry
from tools.stoneage_singleplayer_domain import MapPosition

class MugenReferenceTest(unittest.TestCase):
    def report(self):
        return dict(reference_seed=True,native_transport_execution=False,desktop_enabled=False,
                    newly_verified_floor_ids=[400],attempts=[dict(target_floor=400,status="REACHED",
                    actual_commands=18,origin_save="airplane-reference-4000-6000",origin=[6000,44,84],
                    destination=[400,34,99],destination_save="priority-frontier-1-400",
                    independent_replay_verified=True,independent_disk_reopen_verified=True,payload_verified=True)])
    def test_seed_receipt(self):
        r=self.report()
        self.assertEqual(qualified_400_receipt(r)["destination"],[400,34,99])
        r["attempts"][0]["payload_verified"]=False
        with self.assertRaises(ValueError):qualified_400_receipt(r)
    def test_missing_and_drift(self):
        r=self.report();r["attempts"]=[]
        with self.assertRaises(ValueError):qualified_400_receipt(r)
        r["newly_verified_floor_ids"]=[]
        self.assertIsNone(qualified_400_receipt(r))
    def test_scope_and_adjacent(self):
        self.assertEqual(len(PINS),5)
        self.assertEqual({t[0] for _,t,*_ in PINS},{41,42})
        topology=SimpleNamespace(is_valid_position=lambda p:True,active_warp_at=lambda p:None)
        self.assertEqual(adjacent_goals(topology,MapPosition(400,97,119)),[MapPosition(400,97,118)])

@dataclass(frozen=True)
class Session:
    player_position: MapPosition
    player_state: str="unchanged"
    world_flags: tuple=()

class ReentryTest(unittest.TestCase):
    def facade(self,*,blocked=False,wrong=False):
        source=MapPosition(41,11,8);back=MapPosition(400,97,120)
        edge=SimpleNamespace(active=True,time_token=None,destination=back)
        topology=SimpleNamespace(is_valid_position=lambda p:True,
                                 active_warp_at=lambda p:edge if p==source else None)
        def move(state,*,destination):
            if blocked or destination==MapPosition(41,12,8):
                return SimpleNamespace(session=state,resolution=SimpleNamespace(moved=False))
            warp=destination==source
            end=MapPosition(400,0,0) if warp and wrong else back if warp else destination
            return SimpleNamespace(session=replace(state,player_position=end),
                resolution=SimpleNamespace(moved=True,warp_triggered=warp,encounter_suppressed=warp))
        return SimpleNamespace(coordinator=SimpleNamespace(topology=topology),move_one_cell=move),Session(source),back
    def test_real_leave_reenter_and_negative(self):
        f,s,b=self.facade()
        got,cmd,n,status,attempts=ordinary_return_reentry(f,s,b)
        self.assertEqual((got.player_position,status,len(cmd)),(b,"REACHED",2))
        self.assertEqual(cmd[-1],s.player_position)
        self.assertEqual(n,2)
        self.assertFalse(attempts[0]["leave_moved"])
        f,s,b=self.facade(blocked=True)
        self.assertEqual(ordinary_return_reentry(f,s,b)[3],"REENTRY_NOT_REACHED")
        self.assertEqual(ordinary_return_reentry(f,s,MapPosition(400,0,0))[3],"NO_EXACT_ACTIVE_RETURN")
        f,s,b=self.facade(wrong=True)
        with self.assertRaises(ValueError):ordinary_return_reentry(f,s,b)
