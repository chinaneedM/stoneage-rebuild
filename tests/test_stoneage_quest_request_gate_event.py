from copy import deepcopy
import tempfile
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_event as event


class GateEventTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.history = event.chart.report()
        cls.observed = event._expected(cls.history)
        cls.doc = event.report()

    def test_all_classes_in_all_four_phases(self):
        self.assertEqual(self.doc["classes"], list(range(9)))
        self.assertEqual(self.doc["phases"], [2, 2, 3, 3, 0, 0, 1, 1, 2, 2])
        self.assertEqual(len(self.observed), 40)
        self.assertEqual([self.doc[k] for k in ("cases", "stopped_before_handler", "returned_zero")],
                         [360, 40, 320])
        self.assertTrue(all(c["by_phase"] == [2, 2, 4, 2] for c in self.doc["cells"]))

    def test_the_clock_marker_is_not_the_event_class(self):
        facts = [(r["ref"], r["helper_code"], r["map_class"], r["first_call_class"]) for r in self.doc["cells"]]
        self.assertEqual(facts, [(4267, 1, 6, 6), (4270, 2, 7, 7), (4306, 1, 6, 6), (4309, 2, 7, 7)])
        for _, _, _, label, code, outcomes in self.observed:
            self.assertEqual((outcomes[label], outcomes[code], sum(outcomes)), (0, 1, 1))

    def test_no_service_or_write(self):
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual((self.doc["actor_fields_read"], self.doc["dispatch_clock_reads"]), ([4], 0))
        self.assertFalse(event._Dispatch.native_functions & {"_MAPPOINT_MapWarpHandle", "_NPC_TimeWarpCheck",
                                                              "__CHAR_warpToSpecificPoint"})
        self.assertTrue(self.history["limits"]["event_executed"] is False)

    def test_reject_changed_phase_class_or_partial_evidence(self):
        for column, value in ((0, 4309), (1, 1), (2, 1), (3, 2), (4, 7), (5, [0]*9), (5, [1]*9)):
            changed = deepcopy(self.observed)
            changed[0][column] = value
            with self.subTest(column=column), self.assertRaisesRegex(ValueError, "dispatch"):
                event._collect(changed, self.history)
        with self.assertRaises(ValueError):
            event._collect(self.observed[:-1], self.history)
        with patch.object(event, "CLASSES", tuple(range(8))), self.assertRaises(ValueError):
            event._collect(self.observed, self.history)

    def test_missing_sources_are_not_silently_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "missing"):
                event.report(tmp)
            with self.assertRaisesRegex(ValueError, "missing"):
                event.report(client_root=tmp)
        history = deepcopy(self.history)
        history["profiles"][0]["conditional"].reverse()
        with self.assertRaisesRegex(ValueError, "changed clock"):
            event._expected(history)
