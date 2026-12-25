from dataclasses import replace
import json
import unittest

from tools import stoneage_quest_exchange_pending_sources as src


class PendingSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = src.source_report()
        cls.records = {src._key(row): row for row in cls.report["sections"]}

    def test_scope_excludes_neighbours_and_counterfactual_controls(self):
        r = self.report
        self.assertEqual(json.loads(json.dumps(r)), r)
        self.assertFalse(any(r["limits"].values()))
        self.assertEqual(list(self.records), [(src.B, 7), (src.C, 6), (src.C, 7), (src.C, 8),
                                              (src.BOY, 0), (src.MARY, 0), (src.MARY, 1)])
        self.assertEqual([src._key(s) for s in r["neighbors"]], [(src.B, 6), (src.B, 8)])
        self.assertEqual(r["summary"]["decisions"], {"ack_only": 3, "no_accept": 1, "centre_only": 3})
        counts = r["summary"]
        self.assertEqual((counts["scripts"], counts["type_sections"], counts["sections"]), (4, 23, 7))
        self.assertEqual((counts["ranch_target_windows"], counts["ranch_neighbor_windows"],
                          counts["delimiter_controls"], counts["replay_inputs"]), (143, 117, 143, 0))
        for row in self.records.values():
            for key in ("script_sha256", "condition_sha256", "section_sha256"):
                self.assertRegex(row[key], "^[0-9a-f]{64}$")

    def test_ranch_masks_and_minimal_order(self):
        for path, ordinal, ids, count in (
                (src.B, 7, [2591, 2590, 2590], 13), (src.C, 6, [2591, 2591], 105),
                (src.C, 7, [2591, 2590, 2590], 13), (src.C, 8, [2590] * 4, 12)):
            row = self.records[path, ordinal]
            self.assertEqual((row["ids"], row["initial"], row["unparsed_lines"]), (ids, count, 2))
            self.assertEqual(row["GetItem"], [[2592, 1]])
            self.assertEqual(row["outcome"], "no_accept" if path == src.B else "ack_only")
            self.assertEqual(row["masks"], [12, 1] if path == src.B else [1])
            self.assertEqual(row["replies"], [4, 1] if path == src.B else [1])
            site, = row["sites"]
            self.assertIsNone(row["center_only"])
            self.assertEqual((site["floor"], site["x"], site["y"], site["time"]),
                             (201, 19, 14 if path == src.B else 15, 0))
        self.assertEqual(self.records[src.B, 7]["DelItem"], [[2590, 2], [2591, 1]])
        self.assertEqual([r["prior_grant_zero"] for r in self.report["neighbors"]], [14, 1])

    def test_overlaps_and_changed_reply_controls(self):
        b, c = self.report["ranch"]
        self.assertEqual([r["declines"] for r in (b, c)], [130, 0])
        for row in (b, c):
            self.assertEqual((row["original_windows"], row["selector_only"]), (130, 6))
            self.assertEqual({tuple(x["ordinals"]): x["inputs"] for x in row["overlaps"]},
                             {(6, 7): 23, (6, 7, 8): 55, (7, 8): 11})
        self.assertEqual(b["changes"]["pair-first"]["choices"], [[6, 1], [7, 1], [7, 1]])
        self.assertEqual(b["changes"]["pair-last"]["choices"], [[6, 1], [6, 1], [7, 1]])
        self.assertEqual(c["changes"]["pair-first"]["choices"], [[6, 1], None, None])
        self.assertEqual([r["earlier_pet_ordinals"] for r in self.report["context"]], [list(range(6))] * 2)
        self.assertEqual([r["message_ordinal"] for r in self.report["context"]], [9, 9])

    def test_priority_cannot_be_inferred_from_a_matching_later_predicate(self):
        observations = src.load_outcomes()
        key = src.B, (2591, 2591, 2590, 2590)
        self.assertEqual(observations[key].ordinal, 6)
        observations[key] = replace(observations[key], ordinal=7)
        with self.assertRaisesRegex(ValueError, "earlier section priority"):
            src._inventory_scan(src.B, observations)

    def test_poru_centres_remain_nonfixed(self):
        records = self.records
        first, second = self.report["generation"]
        self.assertEqual(first["key"], ["poru/poru01.create", 24])
        self.assertEqual(second["key"], ["poru/poru02.create", 15])
        self.assertEqual(second["raw_brace_ordinal"], 16)
        for ref, location in ((first, (500, 172, 358)), (second, (5541, 44, 7))):
            floor, x, y = location
            self.assertEqual(ref["floor"], floor)
            self.assertEqual(ref["borncenter"], [x, y, 1, 1])
            self.assertEqual(ref["projected_birth_rect"], [x, y, x, y])
            self.assertEqual(ref["time_status"], "MISSING")
            self.assertIsNone(ref["time"])
            self.assertEqual(ref["issues"], ["RESPAWN_UNRESOLVED_OR_DISABLED"])
        for key in ((src.BOY, 0), (src.MARY, 0), (src.MARY, 1)):
            self.assertFalse(records[key]["sites"])
            self.assertIsNotNone(records[key]["center_only"])
        self.assertEqual(records[src.MARY, 0]["center_only"], records[src.MARY, 1]["center_only"])
        with self.assertRaisesRegex(ValueError, "centre generation projection"):
            src._centre(dict(second, time=0), src._load(src.GENERATION)["result"])

    def test_poru_success_changes_and_failures_are_distinct(self):
        records = [self.records[k] for k in ((src.BOY, 0), (src.MARY, 0), (src.MARY, 1))]
        self.assertEqual([r["initial"] for r in records], [11, 7, 3])
        self.assertEqual([r["inserted_same_selection"] for r in records], [9, 4, 2])
        self.assertEqual([r["GetItem"] for r in records], [[[2414, None]], [[18558, 2]], [[18558, 1]]])
        values = self.report["poru"]
        self.assertEqual([sum(r[k] for r in values) for k in
                          ("inputs", "initial", "declines", "changed", "inserted", "failed_insertions",
                           "capacity_stops")], [23, 21, 21, 2, 17, 3, 1])

    def test_unchanged_denominator_does_not_allow_neighbor_swap(self):
        matrix = src.remaining.catalogue()
        rows = {src._key(r): r for r in matrix["rows"]}
        rows[src.B, 7]["decision"], rows[src.B, 6]["decision"] = "debit_conflict", "no_accept"
        with self.assertRaisesRegex(ValueError, "held section identities"):
            src._select(matrix)


if __name__ == "__main__":
    unittest.main()
