from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_carried_teams as team


class CarriedTeams(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = team._load(team.NAME, team.BLOB)
        cls.by_case = {(r["number"], r["case"]): r for r in team._verify(cls.doc)}

    def test_new_roster_is_present_before_request_and_stays_fixed(self):
        with patch.object(team, "sources", side_effect=AssertionError("private input")):
            report = team.report()
        self.assertEqual(report["counts"], {"15": 6, "16": 6, "35": 7})
        self.assertEqual((report["transfer_entries"], report["service_returns"]), (19, 0))
        self.assertFalse(any(report["limits"].values()))
        for row in self.by_case.values():
            start = team.CASES[row["number"]][2]
            self.assertEqual(row["before"], team._post(team.replace(start, now=(row["number"],))))
            self.assertEqual(row["decision"], row["final"])
            self.assertEqual(row["stop"], team.checks.TRANSFER)
            self.assertNotIn("post", row)

    def test_equal_numeric_checks_cannot_change_the_owner(self):
        a, b = [self.by_case[i, "order_0"] for i in (15, 35)]
        self.assertEqual(a["trace_sha256"], b["trace_sha256"])
        self.assertNotEqual(a["section"], b["section"])
        self.assertNotEqual(a["before"], b["before"])
        rows = deepcopy(self.doc["records"])
        rows["15"]["order_0"] = rows["35"]["order_0"]
        with self.assertRaises(ValueError):
            team._bind(rows)

    def test_first_match_does_not_authorize_a_transfer(self):
        for n in (15, 16, 35):
            self.assertEqual(self.by_case[n, "fifth"]["results"], [0, 0, 0, 0, 1])
            self.assertEqual(self.by_case[n, "duplicate"]["results"], [1])
            self.assertEqual(self.by_case[n, "both"]["results"], [0, 0, 1])
        self.assertEqual(self.by_case[35, "order_0"]["inspected"], [0])
        self.assertEqual(self.by_case[35, "order_1"]["inspected"], [0, 1])

    def test_each_column_and_transfer_boundary_is_bound(self):
        data = deepcopy(self.doc["records"])
        for n, rows in data.items():
            for tag, row in rows.items():
                for col in row:
                    original = row[col]
                    row[col] = None
                    with self.subTest(n=n, tag=tag, col=col), self.assertRaises(ValueError):
                        team._bind(data)
                    row[col] = original
        self.assertEqual(data, self.doc["records"])
        data["35"]["order_1"]["final"][2] = "return"
        with self.assertRaises(ValueError):
            team._bind(data)

    def test_missing_item_and_invented_material_source_are_rejected(self):
        data = deepcopy(self.doc)
        data["records"]["35"]["order_0"]["request"]["post"][0] = []
        with self.assertRaises(ValueError):
            team._bind(data["records"])
        data = deepcopy(self.doc)
        data["limits"]["materials_earned"] = True
        with self.assertRaises(ValueError):
            team._verify(data)
