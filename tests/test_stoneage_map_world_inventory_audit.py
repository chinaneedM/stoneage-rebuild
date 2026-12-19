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
        groups = r["outside_client_ids"]
        self.assertEqual(groups["recovered_needing_screen"],
                         [703, 704, 705, 707, 708, 999, 7402, 7450, 7455, 60054, 60067])
        self.assertEqual(groups["late_visual_only"], [7011, 7120, 7308])
        self.assertEqual(groups["divergent_server"], [130])
        self.assertEqual(len(groups["original_adrn_gap"]), 40)
        self.assertEqual(sum(map(len, groups.values())), 55)
        self.assertEqual(r["previous_distinct_including_fixtures"], 321)
        self.assertFalse(r["new_arrivals"] or r["active_edges_added"] or r["original_runtime_verified"])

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
