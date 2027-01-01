from copy import deepcopy
import unittest

from tools import stoneage_quest_accept_evidence as evidence


class AcceptReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.view = evidence.report()
        cls.rows = {r["index"]: r for r in cls.view["entries"]}
        cls.old = evidence.outcomes.report()["entries"]

    def test_preserve_initial_sources_and_denominators(self):
        d = self.view["summary"]
        self.assertEqual((d["new_inputs"], d["new_groups"], d["improved_groups"]), (72, 27, 23))
        self.assertEqual((d["station_inputs"], d["returned"]), (45, 165))
        self.assertEqual(d["complete_groups"], dict(returned=119, service_stop=12, observer_stop=1))
        self.assertEqual(sum(d["complete_results"].values()), 178)
        self.assertEqual(d["unchanged_refusals"], 72)
        self.assertFalse(any(self.view["limits"].values()))
        self.assertEqual(list(self.rows), [r["index"] for r in self.old if r["status"] == "opening_only"])
        self.assertEqual(self.old[162]["status"], "declined")
        self.assertNotIn(162, self.rows)
        self.assertEqual([r["index"] for r in self.old if r["status"] == "service_stop"],
                         [0, 1, 2, 3, 4, 5, 6, 19, 20, 43, 44, 46])

    def test_restore_station_order_only_where_missing(self):
        self.assertIn(65, self.rows)
        self.assertNotIn(66, self.rows)
        self.assertEqual(self.rows[65]["before"][0], [[5, 2507], [6, 2508]])
        self.assertEqual(self.old[66]["before"][0], [[5, 2508], [6, 2507]])
        for i in range(70, 176, 5):
            a, b = self.rows[i], self.rows[i+1]
            self.assertEqual((a["script"], a["ordinal"], a["group"]), (b["script"], b["ordinal"], b["group"]))
            self.assertEqual([x[1] for x in a["before"][0]], [x[1] for x in reversed(b["before"][0])])
            for r in (a, b):
                self.assertEqual(r["confirm"][7][0][:2], r["before"][0])
                self.assertEqual(r["confirm"][6], [7])

    def test_paired_groups_are_distinct(self):
        a, b = self.rows[39], self.rows[40]
        self.assertEqual(a["section"], b["section"])
        self.assertEqual((a["group"], b["group"]), (1, 2))
        self.assertNotEqual(a["before"], b["before"])
        self.assertEqual(self.rows[47]["field30"], 2)
        for i in (59, 60):
            self.assertFalse(self.rows[i]["before"][1])
            self.assertEqual(self.rows[i]["header"], [0, 32, 235])

    def test_decline_rejects_writes_and_swapped_choice(self):
        for i in (11, 39, 40, 47, 59, 60, 65, 176):
            row = self.rows[i]
            trial = deepcopy(row["decline"])
            trial[7][4] += 1
            with self.subTest(i=i), self.assertRaisesRegex(ValueError, "decline"):
                evidence._verify_pages(row, trial, False)
            trial = deepcopy(row["confirm"])
            trial[2][trial[2].index(4)] = 8
            with self.subTest(i=i), self.assertRaisesRegex(ValueError, "choice"):
                evidence._verify_pages(row, trial, True)

    def test_refuse_wrong_group_early_effect_and_foreign_slot(self):
        row = self.rows[65]
        trial = deepcopy(row["confirm"])
        trial[0][0][1] = 2
        with self.assertRaisesRegex(ValueError, "choice"):
            evidence._verify_pages(row, trial, True)
        trial = deepcopy(row["confirm"])
        trial[3][0][0] -= 1
        with self.assertRaisesRegex(ValueError, "early"):
            evidence._verify_pages(row, trial, True)
        trial = deepcopy(row["confirm"])
        trial[6][0] = 6
        with self.assertRaisesRegex(ValueError, "insert"):
            evidence._check_effects(row, trial)

    def test_incorrect_identity_missing_or_repeated_address(self):
        import json
        records = json.loads(evidence.ARCHIVE.read_bytes())["records"]
        targets = evidence.source.targets()[0]
        for rows in (records[::-1], records[1:], records+records[:1]):
            with self.assertRaisesRegex(ValueError, "incomplete"):
                evidence._rows(rows, targets)
        records[0][1] = records[1][1]
        with self.assertRaisesRegex(ValueError, "wrong input"):
            evidence._rows(records, targets)

    def test_final_flags_are_explained_by_calls(self):
        for i in (11, 32, 52, 53, 54, 176):
            row = self.rows[i]
            trial = deepcopy(row["confirm"])
            trial[7][2].append(999)
            with self.subTest(i=i), self.assertRaisesRegex(ValueError, "final actor"):
                evidence._check_effects(row, trial)

    def test_missing_materials_are_not_reconstructed(self):
        self.assertEqual({i:r["absent_debit_ids"] for i,r in self.rows.items() if r["absent_debit_ids"]},
                         {12:[2536], 14:[2463], 40:[2767, 2768], 57:[2431]})
        for r in self.rows.values():
            self.assertFalse(set(r["absent_debit_ids"]) & {item for _, item in r["removed_items"]})
        self.assertEqual(self.rows[40]["before"][0], [])
        self.assertFalse(self.rows[40]["removed_items"])

    def test_observed_slot_changes(self):
        d = self.view["summary"]
        self.assertEqual(d["new_results"], dict(inserted=67, changed=4, unchanged=1))
        self.assertEqual([i for i, r in self.rows.items() if r["result"] == "changed"], [8, 10, 24, 31])
        self.assertEqual(self.rows[37]["result"], "unchanged")
        self.assertEqual((d["cleared"], d["inserted"], d["reused"]), (25, 68, 17))
        self.assertEqual(d["field17_changed"], [38, 41, 54, 55, 58])
        self.assertEqual(self.rows[24]["confirm"][4], [7, 6])

    def test_same_end_with_different_debits(self):
        a, b = self.rows[39], self.rows[40]
        self.assertEqual(a["confirm"][7], b["confirm"][7])
        self.assertEqual(a["removed_items"], [[5, 2767], [6, 2768]])
        self.assertEqual(b["removed_items"], [])
        self.assertEqual(a["confirm"][5], [2769])
        self.assertEqual(b["confirm"][5], [2769])
        self.assertEqual(self.rows[12]["confirm"][7][0], [[5, 2534], [6, 2535]])

    def test_two_end_markers_survive_projection(self):
        for pos, number in ((52, 10), (54, 11)):
            row = self.rows[pos]
            calls = row["confirm"][3][0][1]
            self.assertEqual([op[1] for op in calls if op[0] == "finish"], [number, 12])
            self.assertEqual(row["confirm"][7][2], [10, 11, 12])

    def test_observed_debits_for_incomplete_materials(self):
        for i, removed, issued in ((12, [], 2535), (14, [5, 6], 2465),
                                   (40, [], 2769), (57, [5, 6, 7], 2450)):
            with self.subTest(i=i):
                row = self.rows[i]
                self.assertEqual(row["confirm"][4], removed)
                self.assertEqual(row["confirm"][5], [issued])

    def test_empty_offer_keeps_stop_separate_from_neighboring_controls(self):
        controls = self.view["station_controls"]
        self.assertEqual([r["index"] for r in controls], [162, 163, 164, 165, 166])
        self.assertEqual([r["ordinal"] for r in controls], [2, 0, 1, 0, 0])
        empty = controls[0]
        self.assertEqual(empty["earlier"], "declined")
        self.assertEqual(empty["confirm"]["stop"], "nonnumeric_operand")
        self.assertNotIn("post", empty["confirm"])
        self.assertEqual(empty["decline"][7], empty["before"])
        for r in controls[1:]:
            self.assertEqual(r["confirm"][5], [2516])
            self.assertEqual(r["confirm"][6], [5+len(r["before"][0])])
        for r in controls[-2:]:
            self.assertEqual(r["confirm"], self.rows[r["index"]]["confirm"])

    def test_duplicate_station_evidence_and_inserted_post_rejected(self):
        import json
        doc = json.loads(evidence.ARCHIVE.read_bytes())
        extra = doc["empty"]
        extra["records"][0][2]["post"] = extra["records"][1][2][7]
        extra["sha256"] = evidence.digest(extra["records"])
        with self.assertRaisesRegex(ValueError, "empty boundary"):
            evidence._station_checks(doc, self.old)
        del extra["records"][0][2]["post"]
        extra["records"][3][2] = extra["records"][4][2]
        extra["sha256"] = evidence.digest(extra["records"])
        with self.assertRaisesRegex(ValueError, "ordered bags"):
            evidence._station_checks(doc, self.old)

    def test_debit_declarations_cannot_be_counted_as_removed(self):
        self.assertEqual(self.view["summary"]["held_listed_ids"], 45)
        self.assertEqual({i:r["present_unremoved_ids"] for i, r in self.rows.items()
                          if r["number"] != 28 and r["present_unremoved_ids"]}, {12:[2534], 15:[2465]})
        station = [r for r in self.rows.values() if r["number"] == 28]
        self.assertEqual([r["index"] for r in station if not r["declared_debit_ids"]], [175, 176])
        self.assertTrue(all(not r["removed_items"] for r in station))
        self.assertEqual(self.rows[15]["confirm"][7][0], [[5, 2465], [6, 2467], [7, 2484]])

    def test_quantities_and_absences_are_counted_by_operand(self):
        self.assertEqual(self.view["summary"]["debit_terms"],
                         dict(omitted_removed=25, omitted_absent=5, one_retained=45))
        self.assertEqual(self.rows[12]["debit_comparison"]["observations"],
                         [[2534, 1, 5, "retained"], [2536, None, None, "absent"]])
        self.assertIsNone(self.rows[175]["debit_comparison"])
        self.assertIsNone(self.rows[176]["debit_comparison"])

    def test_reversed_debit_line_rejected_even_if_bag_matches(self):
        from tools import stoneage_quest_request_debit_operands as debits
        row = deepcopy(self.rows[24])
        key = row["script"], row["ordinal"]
        owner = deepcopy(debits.by_section()[key])
        owner["terms"].reverse()
        with self.assertRaisesRegex(ValueError, "debit order"):
            evidence._debits([row], {key:owner})
