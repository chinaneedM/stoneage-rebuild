from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_clock as gate


class GateClockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sites = gate._sources()
        cls.rows = gate._expected(cls.sites)
        cls.doc = gate.report()

    def test_two_village_censuses_and_conditional_pairs(self):
        a, b = self.doc["profiles"]
        self.assertEqual((a["floor"], a["cells"], a["class_counts"]), (3000, 25, {"3": 23, "6": 1, "7": 1}))
        self.assertEqual((b["floor"], b["cells"], b["class_counts"]), (4000, 21, {"3": 19, "6": 1, "7": 1}))
        for row, ref, target in ((a, 4270, 3014), (b, 4309, 4014)):
            morning, conditional = row["conditional"]
            self.assertEqual((morning["ref"], morning["map_class"], morning["helper_code"]), (ref-3, 6, 1))
            self.assertEqual((conditional["ref"], conditional["destination"]), (ref, [target, 16, 21]))
            self.assertEqual((conditional["marker"], conditional["map_class"], conditional["helper_code"]),
                             ("A", 7, 2))

    def test_class_does_not_change_at_phase_edges(self):
        self.assertEqual(self.doc["offsets"], [0, 1068, 1069, 1596, 1597, 3705, 3706, 4918, 4919, 5399])
        self.assertEqual(self.doc["phases"], [2, 2, 3, 3, 0, 0, 1, 1, 2, 2])
        self.assertEqual((self.doc["event_reads"], self.doc["blank_controls"], self.doc["marker_decodes"]),
                         (460, 2, 460))
        for ref, events, _, pairs in self.rows:
            self.assertEqual(len(set(events)), 1)
            self.assertEqual([v[0] for v in pairs], self.doc["phases"])
            if ref in (4270, 4309):
                self.assertEqual(events, [7]*10)
                self.assertEqual([v[1] for v in pairs], [2]*10)

    def test_map_registration_and_npc_initializer_are_independent(self):
        self.assertEqual([self.doc[k] for k in ("map_registrations", "simple_init_zero",
                                                "array_negative_inactive")], [46]*3)
        self.assertEqual(self.doc["direct_clock_helper_references"], 0)
        self.assertEqual(self.doc["map_and_initialization_clock_reads"], 0)
        self.assertTrue(self.doc["static_event_type_comparison"])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_class_phase_and_initializer_drift_rejected(self):
        for column, index, value in ((1, 3, 2), (1, 8, 6), (2, 0, 1), (2, 2, 1), (3, 0, [2, 7])):
            changed = deepcopy(self.rows)
            row, = [r for r in changed if r[0] == 4309]
            row[column][index] = value
            with self.subTest(column=column, index=index), self.assertRaises(ValueError):
                gate._collect(self.sites, changed)
        with self.assertRaises(ValueError):
            gate._collect(self.sites, self.rows[:-1])

    def test_missing_or_swapped_private_data_does_not_fall_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            with self.assertRaisesRegex(ValueError, "missing"):
                gate.report(base)
            with self.assertRaisesRegex(ValueError, "missing"):
                gate.report(client_root=base)
            (base / "map").mkdir()
            (base / "map/3000.dat").write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "identity"):
                gate.report(client_root=base)
        with patch.dict(gate.prior.CODES, {"A": 2}), self.assertRaisesRegex(ValueError, "evidence"):
            gate._sources()

    def test_extra_or_missing_event_cell_is_rejected(self):
        for index, mark in ((66*150+106, 0), (66*150+106, 6), (0, 7)):
            plane = [0]*(150*150)
            for e, key, *_ in self.sites:
                f, x, y = e.source
                if f == 3000:
                    plane[y*150+x] = gate.prior.CODES[key]
            plane[index] = mark
            with self.subTest(mark=mark), patch.object(gate, "checked"), patch.object(
                    gate, "parse_dat", return_value=(150, 150, (), (), plane)), self.assertRaisesRegex(
                    ValueError, "event plane"):
                gate._client(Path("."), self.sites)
