import unittest
from types import SimpleNamespace
from tools.stoneage_map_world_mugen_reference import PINS,qualified_400_receipt,adjacent_goals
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
