"""Cross-stage regression tests for both entry receipts and the supplied fee."""
import unittest

from tools import stoneage_quest_request_affordability as audit


class AffordabilityTests(unittest.TestCase):
    def test_join_both_entries(self):
        report = audit.report()
        self.assertEqual(report["saves"]["arrival_steps"], [[23, 1822, 1670], [23, 1824, 1668],
                                                            [24, 1822, 1613], [24, 1824, 1611]])
        self.assertEqual(report["saves"]["held"], 8)
        self.assertEqual(report["saves"]["paid"], 8)
        self.assertNotEqual(report["saves"]["primary_sha256"], report["saves"]["alternate_sha256"])
        self.assertEqual([(s["sections"], s["producers_2708"]) for s in report["scopes"]],
                         [(219, 0), (327, 6)])
        self.assertFalse(any(report["limits"].values()))

    def test_no_carryover_between_trial_families(self):
        scopes = [audit.income.income_report(v) for _, v in sorted(audit.income.floor_sets().items())]
        scopes[1]["credit"]["control"]["level"] = 31
        with self.assertRaisesRegex(ValueError, "income source"):
            audit._join(scopes, audit.credit.load_report())

    def test_do_not_splice_a_primary_leg_into_the_other_profile(self):
        plans = audit.journey.verify(audit.journey.load_report())
        first = audit.lab.lab_report()
        other = audit.lab.alternate_report()
        other["cases"][2] = first["cases"][2]
        with self.assertRaisesRegex(ValueError, "final save"):
            audit._compare(plans, first, other)
