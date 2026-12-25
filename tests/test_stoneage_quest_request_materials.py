"""Check positive versus negative item requirements and the relaxed closure."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_materials as materials


class MaterialsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        owners, blocks = materials.income._catalogue()
        floors = materials.income.floor_sets()[155]
        cls.blocks = [b for b in blocks if owners[b["script_path"]] & floors]

    def test_natural_and_supplied_input(self):
        data = materials.report()
        self.assertEqual([data[k] for k in ("sections", "scripts", "grant_sections", "grant_choices",
                                             "grants_2708", "payment_choices")], [327, 7, 39, 66, 6, 10])
        self.assertEqual(data["initial"], [2414])
        self.assertEqual(data["introduced"], [])
        self.assertEqual(data["with_artificial_2708"], list(range(2708, 2719)))
        self.assertFalse(any(data["limits"].values()))

    def test_positive_and_negative_item_comparisons(self):
        first = next(r for r in self.blocks if r["script_path"] == materials.credit.probe.SINK
                     and r["script_block_ordinal"] == 1)
        _, clauses = materials._expression(first)
        self.assertEqual(clauses, (((2708,), tuple(range(2709, 2719))),))
        rules, payments = materials._rules(self.blocks)
        self.assertEqual(payments, [(2708, i) for i in range(2709, 2719)])
        self.assertTrue(all(min(len(yes) for yes in alternatives) >= 1 for alternatives, _ in rules))

    def test_changed_expression_or_missing_credit_invalidates_report(self):
        targets = [b for b in self.blocks if b["script_path"] == materials.credit.probe.SINK]
        forged = deepcopy(targets[1])
        forged["condition_expression_decoded_cp950_UTF8_sha256"] = targets[0]["condition_expression_decoded_cp950_UTF8_sha256"]
        with self.assertRaisesRegex(ValueError, "comparisons"):
            materials._expression(forged)
        with self.assertRaisesRegex(ValueError, "coverage"):
            materials._rules([b for b in self.blocks if b is not targets[0]])

    def test_disconnected_cycle_and_first_source(self):
        rules = [(((2708,),), 2709), (((2709,),), 2708)]
        self.assertEqual(materials._closure(rules, [2414]), [])
        self.assertEqual(materials._closure(rules + [(((2414,),), 2708)], [2414]), [2708, 2709])

    def test_every_conversion_retains_a_family_prerequisite(self):
        rules, _ = materials._rules(self.blocks)
        for prerequisites, item in rules:
            self.assertIn(item, materials.FAMILY)
            self.assertTrue(all(set(needs) & materials.FAMILY for needs in prerequisites))
        self.assertEqual(materials._closure(list(reversed(rules)), [2414]), [])
