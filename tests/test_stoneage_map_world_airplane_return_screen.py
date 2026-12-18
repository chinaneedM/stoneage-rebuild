import unittest
from tools.stoneage_map_world_airplane_return_screen import screen_disassembly,binary_screen,qualified_seeds
from tools.stoneage_singleplayer_domain import MapPosition

SAMPLE="""00401000 <_NPC_AirLoop>:
  401000: push 0x600000
  401005: call 401100 <_CHAR_DischargeParty>
  40100a: ret
00401100 <_CHAR_DischargeParty>:
  401100: ret
00401200 <_CHAR_JoinParty>:
  401200: call 401300 <_NPC_BusCheckJoinParty>
  401205: ret
00401300 <_NPC_BusCheckJoinParty>:
  401300: ret
"""
class ReturnScreenTest(unittest.TestCase):
    def test_static_call_and_literal(self):
        r=screen_disassembly(SAMPLE,{"oneway":[{"va":0x600000}]})
        self.assertEqual(r["literal_references"]["oneway"]["count"],1)
        self.assertIn("NPC_AirInit",r["missing_core"])
        self.assertEqual(r["core_direct_caller_count"],2)
        self.assertFalse(r["original_return_semantics_verified"])
        self.assertEqual(r["newly_verified_floor_ids"],[])
    def test_hash_and_seed_fail_closed(self):
        with self.assertRaises(ValueError):binary_screen(b"fake",SAMPLE)
        report=dict(reference_arrival_floor_ids=[6000],native_transport_execution=False,desktop_enabled=False,
            rows=[dict(status="REFERENCE_ENDPOINT",arrival_save="airplane-reference-4000-6000",arrival=[6000,44,84],
                       fee=1000,independent_replay_verified=True,independent_disk_reopen_verified=True,
                       payload_verified=True,only_gold_changed=True)])
        seeds={"airplane-reference-4000-6000":MapPosition(6000,44,84)}
        self.assertEqual(qualified_seeds(report,seeds),list(seeds))
        report["rows"][0]["payload_verified"]=False
        with self.assertRaises(ValueError):qualified_seeds(report,seeds)
