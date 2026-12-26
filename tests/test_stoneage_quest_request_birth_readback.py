from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from tools import stoneage_quest_request_birth_readback as readback


class BirthReadback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = readback.report()
        cls.by = {(r["birth"], r["mode"]): r for r in cls.report["rows"]}

    def test_four_independent_actors_do_not_keep_the_sender_handles(self):
        self.assertEqual(len(self.by), 20)
        self.assertEqual(self.report["integer_fields"], 126)
        self.assertEqual(self.report["item_change"], [59, 1, 0])
        self.assertNotIn(59, self.report["item_integer_keys"])
        self.assertTrue(self.report["diagnostic_open_denied"])
        self.assertFalse(self.report["end_marker_seen"])
        self.assertFalse(any(self.report["limits"].values()))
        for i, site in enumerate((22, 21, 21, 22), 1):
            r = self.by[i, "original"]
            self.assertEqual(r["changed"], [])
            self.assertEqual(r["fields"][-5:], [1, 1000000, 60, 1 << (i-1), i-1])
            self.assertEqual(r["openings"], [[site, 1 if i <= 2 else 2]])
            self.assertEqual(r["bag"], [[j+5, j+2, n] for j, n in enumerate(readback.task.PRESENT)])
            self.assertEqual(self.by[i, "reverse_keys"], dict(r, mode="reverse_keys"))

    def test_without_hometown_key_retaining_elder_is_insufficient(self):
        for i in range(1, 5):
            r = self.by[i, "no_field30"]
            self.assertEqual(r["changed"], [30])
            self.assertEqual(r["fields"][-2:], [0, i-1])
            self.assertEqual(r["bits"], [0]*4)
            self.assertEqual(r["openings"], [])

    def test_reader_success_and_open_window_are_not_a_complete_inventory(self):
        self.assertEqual(self.report["reader_return"], 1)
        self.assertEqual(len(self.report["matching_character_and_bag_ids"]), 8)
        for i in range(1, 5):
            for control, n in (("short_array", 6), ("no_last_item", 5)):
                r = self.by[i, control]
                self.assertEqual((r["unpack"], r["registrations"], len(r["bag"])), (n, n, 5))
                self.assertEqual(r["openings"], self.by[i, "original"]["openings"])
                self.assertNotIn([i, control], self.report["matching_character_and_bag_ids"])

    def test_reject_drift_and_wrong_types(self):
        for key, val in (("birth", True), ("fields", [1]), ("mode", "other"), ("bits", [True, 0, 0, 0]),
                         ("registrations", 5), ("changed", [59]), ("bag", []), ("openings", [[21, 1]])):
            bad = deepcopy(self.report["rows"])
            bad[0][key] = val
            with self.subTest(key=key), self.assertRaises(ValueError):
                readback._check(bad)

    def test_no_private_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "setup.cf").write_bytes(b"foreign")
            with self.assertRaisesRegex(ValueError, "identity"):
                readback.report(tmp)
