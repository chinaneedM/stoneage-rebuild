import json
from copy import deepcopy
from unittest import TestCase

from tools.stoneage_map_world_inventory_audit import (
    audit, check_stack, ci_result, dat_inventory, physical_aliases, unique,
)


class WorldInventoryTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dat, cls.recovered, cls.gaps, cls.cells = dat_inventory()
        cls.stack = ci_result("947-STACK")

    def test_independent_recovery_and_duplicate_payloads(self):
        self.assertEqual((len(self.dat), len(self.recovered), self.cells), (995, 40, 8354525))
        self.assertEqual(len(self.gaps & self.recovered), 8)
        shared = {self.dat[i][1] for i in (8015, 8027, 8028, 8029)}
        self.assertEqual(len(shared), 1)
        self.assertEqual(len(unique([(1, "same"), (2, "same")])), 2)
        with self.assertRaisesRegex(ValueError, "duplicate identity"):
            unique([(1, "same"), (1, "same")])

    def test_client_server_reconciliation(self):
        r = audit()
        self.assertEqual((r["default"], r["default_with_dat"]), (826, 819))
        self.assertEqual((r["candidate"], r["candidate_with_dat"]), (947, 940))
        self.assertEqual(r["server_backed_without_dat"], [20002, 20003, 20004, 20006, 20007, 20008, 20009])
        self.assertEqual((len(r["recovered_default"]), len(r["recovered_outside"])), (21, 19))
        self.assertEqual((r["distinct_dat_hashes"], r["client_server_union_count_only"],
                          r["server_only_outside_candidate_count"]), (966, 1068, 66))
        groups = r["prior_index_groups"]
        self.assertEqual(groups["recovered_needing_screen"],
                         [703, 704, 705, 707, 708, 999, 7402, 7450, 7455, 60054, 60067])
        self.assertEqual(groups["late_visual_only"], [7011, 7120, 7308])
        self.assertEqual(groups["divergent_server"], [130])
        self.assertEqual(len(groups["original_adrn_gap"]), 40)
        self.assertEqual(sum(map(len, groups.values())), 55)
        self.assertEqual(r["previous_distinct_including_fixtures"], 321)
        self.assertFalse(r["new_arrivals"] or r["active_edges_added"] or r["original_runtime_verified"])

    def test_correct_full_receipt_cannot_be_replaced_by_text_sample(self):
        r = audit()
        self.assertFalse(r["prior_sample_is_complete"])
        c = r["source_census"]
        self.assertEqual(len(c["server_only_outside"]), 66)
        self.assertEqual(c["multiple_server_copies"], [147])
        self.assertEqual(c["server_only_with_local_create"], [830, 5107, *range(10301, 10309)])
        self.assertEqual(c["client_also_has_server_copy"], [130, 999])
        self.assertEqual(c["client_collision_candidates"], [130, 703, 707, 999, 7450])
        self.assertEqual(c["client_conflicting_attributes"], [])
        self.assertEqual(len(c["client_missing_attributes"]), 50)
        self.assertEqual(c["distinct_absent_aliases"], 2069)
        self.assertEqual(len(set(c["client_missing_attributes"]) - self.gaps), 10)
        self.assertTrue(self.gaps <= set(c["client_missing_attributes"]))

    def test_physical_presence_does_not_promote_aliases(self):
        all_ids, absent = physical_aliases()
        self.assertEqual((len(all_ids - absent), len(absent)), (144, 11))
        scan = ci_result("CN50-155-ORIGINAL")
        self.assertEqual((scan["full_ADRN_records"], scan["admitted_new_aliases"]), (303197, 0))
        self.assertFalse(scan["native_palette_verified"] or scan["cross_version_equivalence_verified"])

    def test_stack_rejects_misleading_counts_and_source_substitution(self):
        for field, bad in (("actual_arrivals", [40]), ("production_bootstrap_changed", True),
                           ("cross_version_native25_proof", True), ("exact_prior_hit_grids_replayed", 100)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                check_stack(self.dat, dict(self.stack, **{field: bad}))
        for field, bad in (("source_kind", "UNKNOWN"), ("evidence_class", "ORIGINAL"),
                           ("hit_sha256", "a"*64), ("full_DAT_planes", False), ("blocked", 99)):
            changed = deepcopy(self.stack)
            next(r for r in changed["rows"] if r["floor"] == 815)[field] = bad
            with self.subTest(field=field), self.assertRaises(ValueError):
                check_stack(self.dat, changed)

    def test_repeated_row_cannot_disappear_in_dictionary(self):
        rows = self.stack["rows"]
        with self.assertRaisesRegex(ValueError, "duplicate identity"):
            check_stack(self.dat, dict(self.stack, rows=[*rows, rows[0]]))

    def test_server_only_group_checks_both_directions_and_coordinates(self):
        from tools.stoneage_map_world_gate_sources import char_index
        from tools.stoneage_map_world_missing_floor_audit import closure, pinned
        from tools.stoneage_map_world_inventory_audit import ROOT

        servers = unique((r["floor"], r["copies"]) for r in ci_result("SOURCE-CENSUS")["outside_server_only"])
        self.assertEqual(sorted(x["geometry"] for x in servers[147]), [[30, 30], [180, 180]])
        self.assertTrue(all(c["missing_mapset_entries"] == 0 for copies in servers.values() for c in copies))
        info = json.loads(pinned(ROOT / "STONEAGE-INTEGRATION95-DUNGEON00-147-ORIGINAL-WARP-AND-PRIOR-DAT-R1.json",
                                 "285857ec36ffe7cdadec5f6093a861ed0e5be05a"))
        source = info["original_private_source"]
        char = char_index()
        path = source["member"].removeprefix("npc/")
        self.assertEqual(source["original_file_SHA256"], {r[0]: r[2] for r in char["source_files"]}[path])
        placements = [r for r in char["create_rows"] if r[0] == path]
        records = info["original_warp_raw_source_rows_numeric_only"]
        self.assertEqual(len(records), 147)
        group = set(range(10301, 10309))
        graph = {f: set() for f in group}
        internal = 0
        for c, r in zip(placements, records, strict=True):
            self.assertEqual((c[1], c[2:4], c[4], c[5], c[7]), (r["ordinal"], r["source_byte_window"],
                             r["original_block_SHA256"], r["source_floor"], r["source_xy"]*2))
            a, b = r["source_floor"], r["target_floor"]
            self.assertEqual(a in group, b in group)
            if a not in group:
                continue
            for f, (x, y) in ((a, r["source_xy"]), (b, r["target_xy"])):
                copy, = servers[f]
                w, h = copy["geometry"]
                self.assertTrue(0 <= x < w and 0 <= y < h)
            back = records[r["strict_reciprocal_source_ordinal"]]
            self.assertEqual((back["source_floor"], back["source_xy"], back["target_floor"], back["target_xy"]),
                             (b, r["target_xy"], a, r["source_xy"]))
            graph[a].add(b)
            internal += 1
        self.assertEqual((internal, sum(map(len, graph.values()))), (34, 14))
        self.assertTrue(all(closure(graph, {f}) == group for f in group))


    def test_original_client_gaps_have_explicit_payload_scope(self):
        scope = audit()["graphic_scope"]
        self.assertEqual(scope["dat_ids_with_original_graphic_gaps"], 156)
        self.assertEqual(scope["default_uses_client_dat"], [])
        self.assertEqual(scope["default_uses_server_layers"], [100, 1000, 2000, 3000, 4000])
        self.assertEqual(scope["candidate_addition_count"], 101)
        self.assertEqual(scope["outside_candidate_count"], 50)
