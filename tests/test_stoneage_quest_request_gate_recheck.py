import unittest
from copy import deepcopy
from unittest.mock import patch

from tools import stoneage_quest_request_gate_recheck as gate


class GateRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = gate.report()

    def test_unchanged_controls_are_separate_by_gate_and_draft(self):
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["births"], [3, 4])
        for site, y, other in zip(self.doc["gates"], (28, 32), (33, 27), strict=True):
            self.assertEqual(site["source"], [10202, 22, y])
            self.assertEqual(site["target"], [10202, 21, other])
            for row, birth in zip(site["rows"], [3, 4], strict=True):
                self.assertEqual(row["birth"], birth)
                self.assertEqual(row["position"], [10202, 21, y])
                self.assertEqual(row["requested_target"], site["target"])
                self.assertEqual((row["facing"], row["button"], row["distance"]), (2, 4, 1))
                self.assertEqual((row["pass_check"], row["slot_reads"]), (1, 8))
                self.assertEqual((row["case"], row["status"]), ("unchanged", "consistent_control"))

    def test_opening_and_independent_reopening(self):
        for site in self.doc["gates"]:
            stands = gate._stands(site["source"])
            self.assertEqual(len(stands), 7)
            self.assertEqual(stands[0][:3], stands[-1][:3])
            self.assertEqual((stands[0][3], stands[-1][3]), (2, 6))
            for windows in site["openings"]:
                self.assertEqual([name for name, buttons in zip(self.doc["stand_order"], windows, strict=True)
                                  if buttons is not None], ["straight_1", "straight_2", "diagonal_1"])
            self.assertEqual(site["independent_windows"], [[12, 1], [1, 12], [12, 1]])
        for source in ([10202, 21, 32], [10202, 22, 27], [10203, 22, 32]):
            with self.assertRaises(ValueError):
                gate._stands(source)

    def test_changed_states_never_supply_a_target(self):
        self.assertEqual(self.doc["changed_controls"], 36)
        for site in self.doc["gates"]:
            self.assertEqual(site["changed"], {"distance_stop": 4, "predicate_conflict": 4,
                                               "snapshot_changed": 10})
            self.assertTrue(all(type(v) is int for v in site["changed"].values()))
        self.assertFalse(self.doc["limits"]["changed_snapshot_accepted"])
        self.assertFalse(self.doc["limits"]["movement"])

    def test_unoffered_choices_and_second_response_are_rejected_before_replay(self):
        probe = gate._Recheck.__new__(gate._Recheck)
        for mask, button in ((12, 1), (1, 4), (12, 12), (12, 4.0), (1, True)):
            probe.opened = (None, (), mask, ())
            with self.subTest(mask=mask, button=button), self.assertRaisesRegex(ValueError, "unoffered"):
                probe.reply(None, (), button)
            self.assertIsNone(probe.opened)
            with self.assertRaisesRegex(ValueError, "no fresh dialogue"):
                probe.reply(None, (), 1)

    def test_no_private_fallback_or_unobserved_role(self):
        with patch.object(gate, "checked", side_effect=ValueError("absent")), self.assertRaisesRegex(
                ValueError, "absent"):
            gate.report(".")
        for where, key, value in (("changed", "predicate_conflict", 0), ("rows", "birth", 3),
                                  ("rows", "pass_check", True)):
            edited = deepcopy(self.doc["gates"])
            row = edited[1][where]
            if where == "rows":
                row = row[1]
            row[key] = value
            with self.subTest(key=key), patch.object(gate, "_measure", return_value=edited), \
                    self.assertRaisesRegex(ValueError, "different gate"):
                gate.report(".")


if __name__ == "__main__":
    unittest.main()
