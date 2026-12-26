from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_retrigger as check


class GateRetriggerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = check.report()
        cls.rows = cls.data["rows"]

    def test_five_existing_markers_allow_separate_input_before_walking(self):
        starts = self.rows[:10:2]
        self.assertEqual([r[2] for r in starts], [4257, 4271, 4303, 4305, 4310])
        self.assertEqual([r[1] for r in starts], [[3006, 20, 20], [3014, 16, 20], [4006, 11, 20],
                                                [4006, 11, 21], [4014, 16, 20]])
        for row in starts:
            self.assertEqual(row[3:], [None, [3], [0, 1], 2, 0, 0, []])

    def test_reverse_steps_have_target_contact_without_event(self):
        for out, back in zip(self.rows[:10:2], self.rows[1:10:2], strict=True):
            self.assertEqual(back[:4], [out[1], out[0], None, out[2]])
            self.assertEqual(back[4:], [None, [1, 0], 4, 0, 0, [3]])

    def test_adjacent_markers_in_4006_are_checked_independently(self):
        a, b = self.rows[10:]
        self.assertEqual(a[:4], [[4006, 10, 20], [4006, 10, 21], 4303, 4305])
        self.assertEqual(b[:4], [a[1], a[0], 4305, 4303])
        for r in (a, b):
            self.assertEqual(r[4:], [None, [1, 1], 6, 0, 0, [3]])

    def test_scope_and_separate_dispatch_totals(self):
        data = self.data
        self.assertEqual((data["local_routines"], data["direct_event_calls"]), (7, 0))
        self.assertEqual(data["step_prefixes"], 12)
        self.assertEqual(tuple(data["event_classes"]), tuple(range(9)))
        self.assertEqual((data["explicit_cases"], data["stopped_before_handler"]), (153, 12))
        self.assertEqual((data["marker_type"], data["marker_class"], data["prewalk_slot_1_value"]), (4, 3, 0))
        self.assertFalse(any(data["limits"].values()))
        self.assertNotIn(check.handler.HANDLER, check._Contacts.native_functions)
        self.assertNotIn(check.handler.MOVE, check._Contacts.native_functions)

    def test_changed_actor_contacts_and_reentry_claims_rejected(self):
        reverse = check.handler._return_sites(check.handler.chart._sources())
        for index, value in ((2, 4310), (4, []), (5, [1, 1]), (6, 4), (7, 1), (8, 1), (9, [3])):
            rows = deepcopy(self.rows)
            rows[0][index] = value
            with self.subTest(index=index), self.assertRaises(ValueError):
                check._check(rows, reverse)

    def test_reject_missing_sources_or_altered_domain(self):
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            check.report(td)
        with patch.object(check, "NEIGHBORS", check.NEIGHBORS[:-1]), self.assertRaises(ValueError):
            check.report()
        with patch.object(check.event, "CLASSES", (3,)), self.assertRaises(ValueError):
            check.report()
