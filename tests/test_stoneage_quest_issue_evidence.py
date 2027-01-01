from copy import deepcopy
import unittest

from tools import stoneage_quest_issue_evidence as evidence


class RequestReplyEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tools import stoneage_quest_lifecycle_frontier as archive
        cls.frontier = archive.report()
        cls.view = evidence.report(cls.frontier)
        cls.rows = {r["index"]:r for r in cls.view["entries"]}

    def test_joint_inputs_are_not_extra_groups(self):
        d = self.view["summary"]
        self.assertEqual((d["new_inputs"], d["sections"], d["joint_reply"]), (21, 17, 11))
        self.assertEqual((d["single_positive_same_input"], d["single_anonymous_reply"]), (62, 30))
        self.assertEqual(d["unclosed"], [206])
        self.assertEqual(self.rows[206]["earlier_frontier"], "source_exception")
        self.assertFalse(any(self.view["limits"].values()))
        self.assertEqual(self.frontier["summary"]["roles"]["REQUEST"]["states"]["different_input_only"], 10)

    def test_same_window_different_owner_and_field30(self):
        left, right = self.rows[216], self.rows[223]
        self.assertEqual(left["before"], right["before"])
        self.assertEqual((left["field30"], right["field30"]), (6, 9))
        self.assertEqual(left["opening"], right["opening"])
        self.assertNotEqual(left["script"], right["script"])
        for r in (left, right):
            self.assertEqual(r["group"], 0)
            self.assertEqual(r["confirm"][0][0], [2, 1])
        self.assertEqual(self.rows[20]["opening"], self.rows[272]["opening"])
        self.assertNotEqual(self.rows[20]["section"], self.rows[272]["section"])

    def test_missing_duplicate_and_relabelled_rejected(self):
        fields = ("script", "ordinal", "number", "section", "closed", "group", "before", "field30", "opening")
        refs = {i: {k: r[k] for k in fields} for i, r in self.rows.items()}
        records = [[i, evidence._digest(refs[i]), r["confirm"], r["decline"]] for i, r in self.rows.items()]
        self.assertEqual(len(evidence._check_rows(records, refs)), 21)
        for bad in (records[:-1], records + records[:1], records[::-1]):
            with self.assertRaisesRegex(ValueError, "reordered"):
                evidence._check_rows(bad, refs)
        for field, value in (("field30", 9), ("group", 1), ("section", refs[223]["section"])):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "changed input"):
                evidence._check_rows(records, {**refs, 216:dict(refs[216], **{field:value})})

    def test_reject_early_write_or_fictitious_negative_flag(self):
        row = self.rows[206]
        decline = deepcopy(row["decline"])
        decline[7][1].append(65)
        with self.assertRaisesRegex(ValueError, "refusal"):
            evidence._check_branch(row, decline, False)
        row = self.rows[284]
        bad = deepcopy(row["confirm"])
        bad[7][1].append(-1)
        with self.assertRaisesRegex(ValueError, "actor"):
            evidence._check_branch(row, bad, True)

    def test_foreign_selection_and_slot(self):
        row = self.rows[216]
        bad = deepcopy(row["confirm"])
        bad[0][bad[2].index(4)+1] = [2, 2]
        with self.assertRaisesRegex(ValueError, "selection"):
            evidence._check_branch(row, bad, True)
        bad = deepcopy(row["confirm"])
        bad[6][0] = True
        with self.assertRaisesRegex(ValueError, "insertion"):
            evidence._check_branch(row, bad, True)

    def test_unissued_does_not_inherit_adjacent_grant(self):
        for pos in (64, 97, 105, 110):
            row = self.rows[pos]
            self.assertEqual(row["status"], "no_grant")
            self.assertEqual(row["confirm"][7], row["before"])
            self.assertFalse(row["confirm"][6])
        for pos in (57, 90, 284):
            self.assertEqual(self.rows[pos]["status"], "anonymous_grant")
            self.assertTrue(self.rows[pos]["confirm"][6])

    def test_revisit_uses_only_one_issue_slot(self):
        rows = self.view["supplied_revisit"]
        self.assertEqual([r["mode"] for r in rows], ["normal", "factory", "insert"])
        self.assertEqual([r["delivery_slots"] for r in rows], [[5], [], []])
        self.assertEqual([r["first_visit_slots"] for r in rows], [[], [5], [5]])
        self.assertTrue(all(not r["second_visit_slots"] for r in rows))
        self.assertTrue(all(r["final_state"] == [[[5, 18553]], [64], [63, 65], 1, 20] for r in rows))

    def test_revisit_rejects_swapped_failures_with_equal_states(self):
        import json
        from tools import stoneage_quest_request_poru as poru
        doc = json.loads((evidence.ROOT / evidence.NAME).read_bytes())["poru"]
        factory, insert = doc["entries"][1:]
        self.assertEqual(factory["states"], insert["states"])
        self.assertNotEqual(factory["contacts"], insert["contacts"])
        insert["contacts"] = factory["contacts"]
        doc["sha256"] = evidence._digest(doc["entries"])
        with self.assertRaisesRegex(ValueError, "contact sequence"):
            evidence._revisit(doc, poru.BLOB, poru.load_report()["observations"]["65"])

    def test_different_supply_identical_state_at_31(self):
        first, other = (self.rows[i]["confirm"] for i in (20, 23))
        self.assertEqual(first[7], other[7])
        self.assertEqual((first[5], other[5]), ([2517], []))
        self.assertEqual((first[6], other[6]), ([5], []))
        pairs = self.view["accept_comparisons"]
        self.assertEqual(len(pairs), 24)
        self.assertEqual([(p["request"], p["accept"]) for p in pairs if not p["differs"]],
                         [(i, j) for i in (20, 23) for j in range(2, 7)])
        self.assertEqual(self.view["summary"]["identical_bags"], 14)

    def test_bag_alone_cannot_bridge_to_accept(self):
        by_pair = {(p["request"], p["accept"]): p["differs"] for p in self.view["accept_comparisons"]}
        for key in ((216, 48), (223, 47)):
            self.assertEqual(by_pair[key], ["field30"])
        for key in ((268, 59), (272, 60)):
            self.assertEqual(by_pair[key], ["now"])
        self.assertEqual(by_pair[206, 45], ["slots", "now"])
        self.assertFalse(any(self.rows[i]["number"] <= 0 for i, _ in by_pair))

    def test_negative_outputs_and_refusals(self):
        self.assertEqual(self.view["summary"]["new_joint"],
                         {"positive_take": 4, "anonymous_grant": 3, "no_grant": 4})
        self.assertEqual(self.view["summary"]["inserted_slots"], 15)
        for row in self.rows.values():
            self.assertEqual(row["decline"][7], row["before"])
            self.assertFalse(row["decline"][3])
        row = self.rows[20]
        bad = deepcopy(row["decline"])
        bad[0][-1] = bad[0][0]
        with self.assertRaisesRegex(ValueError, "selection"):
            evidence._check_branch(row, bad, False)
