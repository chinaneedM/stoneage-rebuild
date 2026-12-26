from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_carried_stops as checks
from tools import stoneage_quest_request_handoff_recovery as lab


class CarriedStops(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = checks._verify(checks._load(checks.NAME, checks.BLOB))
        cls.rows = cls.doc["trials"]

    def test_no_supported_return_or_savable_route(self):
        with patch.object(checks, "sources", side_effect=AssertionError("private path used")):
            result = checks.summary()
        self.assertEqual((result["profiles"], result["contacts"], result["confirmed_service_returns"]),
                         (5, 12, 0))
        self.assertFalse(any(result["limits"].values()))
        for name, row in self.rows.items():
            boundary = row["boundary"]
            self.assertEqual(boundary["before"], row["contacts"][-1]["post"])
            self.assertEqual(boundary["headers"][-1], [0, 1, 430])
            self.assertEqual(boundary["replies"][-1], 1)
            self.assertNotIn("post", boundary)
            with self.assertRaises(ValueError):
                lab._plan(name)

    def test_two_last_slot_positions_and_extra_confirmations(self):
        for occupied in (0, 14):
            row = self.rows[f"44-{occupied}"]
            self.assertEqual(row["contacts"][0]["inserted"], [5+occupied])
            self.assertEqual(row["boundary"]["stop"], checks.service.PET)
        self.assertEqual(self.rows["63"]["boundary"]["replies"], [4, 32, 32, 32, 1])
        self.assertEqual(self.rows["64"]["boundary"]["before"][1:3], [[64], [63]])
        for name in ("63", "64"):
            first, revisit = self.rows[name]["contacts"]
            self.assertEqual(first["post"], revisit["post"])

    def test_45_issues_the_fifth_stone_then_stops_after_all_removals(self):
        pickup, = self.rows["45"]["contacts"]
        mark = self.rows["45"]["boundary"]
        self.assertEqual(pickup["inserted"], [9])
        self.assertEqual(mark["cleared"], [9, 5, 6, 7, 8])
        self.assertEqual(mark["calls"][-2:], [["clear", 45], ["finish", 45]])
        self.assertEqual(mark["inserted"], [5])
        self.assertEqual(mark["stop"], checks.stones.SERVICE)

    def test_no_inferred_post_or_replaced_session(self):
        for key in self.rows:
            for field, value in (("post", []), ("stop", "return"), ("declined", False),
                                 ("before", []), ("selected", []), ("headers", []), ("replies", [1])):
                data = deepcopy(self.doc)
                data["trials"][key]["boundary"][field] = value
                with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                    checks._verify(data)
        data = deepcopy(self.doc)
        data["trials"]["44-0"]["contacts"] = data["trials"]["44-14"]["contacts"]
        with self.assertRaises(ValueError):
            checks._verify(data)
