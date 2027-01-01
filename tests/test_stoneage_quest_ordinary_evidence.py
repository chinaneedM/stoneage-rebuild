from copy import deepcopy
import json
import unittest

from tools import stoneage_quest_ordinary_evidence as audit


class OrdinaryEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.view = audit.report()
        cls.rows = {r["index"]:r for r in cls.view["entries"]}

    def test_no_payment_or_service_assumption(self):
        d = self.view["summary"]
        self.assertEqual((d["inputs"], d["choices"], d["notices"]), (124, 121, 3))
        self.assertEqual(d["status"], dict(returned=120, notice=3, charge_preview=1))
        self.assertEqual(d["comparison_count"], 56)
        self.assertFalse(any(self.view["limits"].values()))
        self.assertFalse(set(audit.inputs.EXCLUDED).intersection(self.rows))

    def test_notices_are_not_confirmations(self):
        a, b = self.rows[208], self.rows[211]
        self.assertEqual(a["before"], b["before"])
        self.assertNotEqual(a["script"], b["script"])
        self.assertEqual(len(a["responses"]), 2)
        self.assertEqual(a["responses"][0][2], [4, 1])
        self.assertFalse(a["effects"]["requested"])
        for i in (210, 211, 212):
            row = self.rows[i]
            self.assertEqual(len(row["responses"]), 1)
            self.assertEqual(row["responses"][0][2], [1])
            self.assertFalse(row["effects"]["changed"])

    def test_three_partial_grants(self):
        self.assertEqual(self.view["summary"]["partial"], [348, 358, 368])
        for i in (348, 358, 368):
            row = self.rows[i]
            self.assertEqual(len(row["before"][0]), 14)
            effects = row["effects"]
            self.assertEqual(len(effects["requested"]), 2)
            self.assertEqual(effects["added"], [[19, effects["requested"][0]]])
            self.assertEqual(effects["unfilled"], effects["requested"][1:])

    def test_separate_charge_line_has_no_post(self):
        row = self.rows[321]
        preview, decline = row["responses"]
        self.assertEqual((preview["source_line"], preview["declared"], preview["initial"]), (13, 50, 99))
        self.assertNotIn("post", preview)
        self.assertIsNone(row["effects"])
        self.assertEqual(decline[7], row["before"])

    def test_original_flags_and_observation_flags(self):
        self.assertEqual(self.rows[220]["before"][2], [20, 21, 160])
        self.assertNotIn(221, self.rows)
        row = self.rows[277]
        self.assertEqual(row["before"][1:3], [[71], [4, 69, 70]])
        self.assertEqual(row["responses"][0][7][2], [4, 69, 70, 122, 123])
        self.assertEqual(row["responses"][1][7], row["before"])

    def test_reject_mutated_selection_and_decline(self):
        row = self.rows[208]
        ref = dict(row, physical_selected=[row["ordinal"], row["group"]])
        yes, no = deepcopy(row["responses"])
        yes[0][-1] = [1, 2]
        with self.assertRaisesRegex(ValueError, "final selection"):
            audit._check_flow(ref, yes, 4)
        no[7][3] += 1
        with self.assertRaisesRegex(ValueError, "changed actor"):
            audit._check_flow(ref, no, 8)

    def test_no_extra_slot_after_partial_insertion(self):
        row = self.rows[348]
        bad = deepcopy(row["responses"][0])
        bad[6].append(20)
        with self.assertRaisesRegex(ValueError, "insertion slot"):
            audit._effects(row["before"], bad)
        bad[6].clear()
        with self.assertRaisesRegex(ValueError, "unfilled request"):
            audit._effects(row["before"], bad)

    def test_wrong_position_and_wrong_fingerprint(self):
        doc = json.loads(audit.PATH.read_bytes())
        targets, _ = audit.inputs.targets()
        for records in (doc["records"][:-1], doc["records"][::-1], doc["records"]+doc["records"][:1]):
            with self.assertRaisesRegex(ValueError, "unordered"):
                audit._entries(records, targets, {})
        doc["records"][0][1] = doc["records"][1][1]
        with self.assertRaisesRegex(ValueError, "wrong original scan"):
            audit._entries(doc["records"], targets, {})

    def test_named_scope_separates_different_scans(self):
        a, b = self.rows[208], self.rows[211]
        self.assertEqual(a["earlier"], b["earlier"])
        self.assertEqual(a["status"], "returned")
        self.assertEqual(b["status"], "notice")
        self.assertNotEqual(a["section"], b["section"])
        self.assertFalse(a["effects"]["changed"])
        self.assertFalse(b["effects"]["changed"])

    def test_no_false_positive_on_identical_choice_numbers(self):
        row = self.rows[69]
        yes, no = deepcopy(row["responses"])
        ref = dict(row, physical_selected=[row["ordinal"], row["group"]])
        self.assertIn(32, yes[2])
        yes[2][0] = 4
        with self.assertRaisesRegex(ValueError, "offered reply"):
            audit._check_flow(ref, yes, 4)
        no[2][-1] = 4
        with self.assertRaisesRegex(ValueError, "offered reply"):
            audit._check_flow(ref, no, 8)

    def test_equal_post_does_not_imply_same_input(self):
        from tools import stoneage_quest_accept_evidence as paired
        matches = audit.compare_final_actors(self.view["entries"], paired.report()["entries"])
        self.assertEqual(matches, [
            dict(scan=162, paired_opening=15, differs=["now"], same_section=False),
            dict(scan=177, paired_opening=31, differs=["slots"], same_section=False)])

    def test_numerical_totals_and_explicit_coverage(self):
        d = self.view["summary"]
        self.assertEqual(d["prior"], dict(comparison_only=61, opening_only=52, returned=11))
        self.assertEqual(d["totals"], dict(removed=116, requested=129, added=126, unfilled=3))
        self.assertEqual(d["changed"], 107)
        self.assertEqual(self.rows[277]["effects"]["removed"],
                         [[5, 19637], [6, 19638], [7, 19639], [8, 19640], [9, 19645]])
        self.assertEqual(self.rows[277]["effects"]["added"], [[5, 1292]])
