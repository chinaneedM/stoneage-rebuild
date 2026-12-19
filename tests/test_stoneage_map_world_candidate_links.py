from copy import deepcopy
from hashlib import sha256
import json
from unittest import TestCase

from tools.stoneage_map_world_candidate_links import (
    ROOT, WARP, audit, char_index, ci_result, conditional_routes, pinned_json, static_routes,
)


class CandidateLinkTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = audit()

    def test_only_one_candidate_on_optimistic_paths(self):
        r = self.result
        self.assertEqual(r["local_create_counts"], {40: 5, 30607: 2, 30689: 33})
        self.assertEqual(r["no_local_create_count"], 118)
        self.assertEqual(r["external_incoming_ids"], [40, 30689])
        self.assertEqual(r["no_incoming_record_count"], 119)
        self.assertEqual(r["candidate_ids_on_optimistic_paths"], [40])
        self.assertEqual(r["previous_distinct_including_fixtures"], 321)
        self.assertEqual(r["indexed_prior_closure"], 521)
        self.assertEqual(r["additional_base_floor_ids_on_optimistic_paths"], [*range(30611, 30629), 30691])
        self.assertFalse(r["new_active_edges"] or r["new_verified_arrivals"]
                         or r["gate_conditions_evaluated"] or r["native_arrival_behavior_verified"])

    def test_reverse_warp_event_does_not_prove_terrain_blockage(self):
        landings = {v["origin"]: v for v in self.result["floor40_landings"]}
        self.assertEqual(set(landings), {6000, 31301, 31401, 31501})
        reverse = landings.pop(6000)
        self.assertEqual(reverse["landing"], [6, 3])
        self.assertTrue(reverse["exact_reverse_record"])
        self.assertIsNone(reverse["source_event"])
        self.assertEqual(reverse["event"], "WARP")
        self.assertFalse(reverse["plain_screen_to_gate_neighbor"])
        for v in landings.values():
            self.assertTrue(v["observed_floor"] and v["plain_screen_to_gate_neighbor"])
            self.assertEqual((v["source_event"], v["event"]), ("WARP", "NONE"))
            self.assertFalse(v["exact_reverse_record"])

    def test_preserve_direction_repetition_and_same_floor(self):
        d = self.result["directed_records"]
        self.assertIn(["classic", 30607, 30604, 1], d)
        self.assertNotIn(["classic", 30604, 30607, 1], d)
        self.assertIn(["classic", 30689, 30689, 25], d)
        self.assertIn(["conditional", 30695, 30689, 1], d)
        self.assertIn(["conditional", 40, 30621, 2], d)
        self.assertEqual((len(d), sum(v[-1] for v in d)), (15, 45))

    def test_reject_wrong_origin_and_mismatched_revision(self):
        char = char_index()
        warp = pinned_json(WARP)
        row = next(r for r in warp["source_create_references"]
                   if r["original_source_script_path"] == "king/event69_26")
        row["source_create_brace_ordinal"] -= 1
        with self.assertRaisesRegex(ValueError, "conditional placement"):
            list(conditional_routes(char, warp, {30689}))

        dungeon = json.loads((ROOT / "STONEAGE-INTEGRATION80-DUNGEON03-NPC-WARP-DAT-SOURCE-R1.json").read_bytes())
        king = json.loads((ROOT / "STONEAGE-INTEGRATION109-KINGWARP-ORIGINAL-STATIC-ROUTES-R1.json").read_bytes())
        self.assertEqual(len(list(static_routes(char, dungeon, king))), 322)
        wrong = deepcopy(dungeon)
        wrong["static_warp_creates"][11]["original_create_block_byte_interval_halfopen"][1] += 1
        with self.assertRaisesRegex(ValueError, "dungeon placement"):
            list(static_routes(char, wrong, king))
        king["original_create_rows"][5][3] = "0"*64
        with self.assertRaisesRegex(ValueError, "king block"):
            list(static_routes(char, dungeon, king))

    def test_full_replay_job_155818861401_is_lossless_delta(self):
        # The run attached to #1034 emits exactly the old result plus these checks.
        data = ci_result("947-STACK")
        data.update(exact_static_pairs_replayed=2, region_evidence_bindings_verified=121,
                    same_source_hit_grids_replayed=18)
        raw = json.dumps(data, sort_keys=True).encode()
        self.assertEqual(len(raw), 34409)
        self.assertEqual(sha256(raw).hexdigest(),
                         "63b26f21b0ae0d27b6b93fe354277679b95d5d91fffe306c8dece9d7ed867ad0")
