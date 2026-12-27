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
            units = self.doc["records"][str(row["number"])][row["case"]]["units"]
            for phase in ("initial", "decision", "final"):
                self.assertEqual(row[phase], units)
            self.assertEqual(row["stop"], team.checks.TRANSFER)
            self.assertNotIn("post", row)

    def test_match_target_is_not_the_initial_team(self):
        for n in (15, 16, 35):
            with self.subTest(number=n):
                fifth = self.by_case[n, "fifth"]
                target = team.CASES[n][3][0]
                self.assertEqual(len(fifth["initial"]), 5)
                self.assertNotEqual(fifth["initial"][0], target)
                self.assertEqual(fifth["initial"][4], target)
                self.assertEqual(fifth["inspected"], list(range(5)))
        reversed_pair = self.by_case[35, "order_1"]
        self.assertEqual(reversed_pair["initial"], [[222, 0, 25], [221, 0, 25]])
        self.assertEqual(reversed_pair["results"], [0, 1])

    def test_mutating_a_report_phase_cannot_rewrite_another_phase_or_the_input(self):
        data = deepcopy(self.doc)
        row = next(r for r in team._verify(data) if r["number"] == 15 and r["case"] == "both")
        self.assertEqual(row["initial"], [[74, 1, 15], [74, 0, 14], [74, 0, 15]])
        row["decision"][0][1] = 99
        self.assertEqual(row["initial"][0][1], 1)
        self.assertEqual(row["final"][0][1], 1)
        row["initial"][-1][2] = 99
        self.assertEqual(row["final"][-1][2], 15)
        self.assertEqual(data, self.doc)

    def test_equal_numeric_checks_cannot_change_the_owner(self):
        a, b = [self.by_case[i, "order_0"] for i in (15, 35)]
        self.assertEqual(a["trace_sha256"], b["trace_sha256"])
        self.assertNotEqual(a["section"], b["section"])
        self.assertNotEqual(a["before"], b["before"])
        rows = deepcopy(self.doc["records"])
        rows["15"]["order_0"] = rows["35"]["order_0"]
        with self.assertRaises(ValueError):
            team._bind(rows)

    def test_reused_final_checks_do_not_import_the_switch_controls_initial_team(self):
        origins = {(path, i, 1): n for n, (path, i, _, _) in team.CASES.items()}
        old = {}
        for row in team.checks.report()["entries"]:
            owner = row["script"], row["ordinal"], row["group"]
            if owner in origins:
                old[origins[owner], row["case"]] = row
        self.assertEqual(old.keys(), self.by_case.keys())
        for key, current in self.by_case.items():
            previous = old[key]
            for field in ("section", "before", "final", "inspected", "results", "trace_sha256"):
                self.assertEqual(current[field], previous[field])
            self.assertEqual(previous["initial"], previous["decision"])
            self.assertEqual(current["initial"] == previous["initial"], key[1] == "order_0")
        self.assertEqual(len({row["trace_sha256"] for row in old.values()}), 11)

    def test_only_four_independent_declines_have_the_same_ordered_input(self):
        def key(path, selection, actor, units):
            return team.serialize([path, selection, actor, units])

        independent = {}
        paired, regional = team.base.pets, team.base.regional
        offers = paired.load_report()["observations"]
        for n, _, _, code, bound in paired.CASES:
            for tag, row in offers[str(n)]["offers"].items():
                if row["header"] == team.base.OFFER:
                    units = paired._rosters(code, bound)[tag]
                    independent[key(paired.MAIN, row["section"], row["post"], units)] = tag
        for code, offers in regional.load_report()["observations"]["offers35"].items():
            for tag, row in offers.items():
                if row["header"] == team.base.OFFER:
                    units = regional._rosters(int(code))[tag]
                    independent[key(regional.PET, row["selected"], row["post"], units)] = tag
        self.assertEqual(len(independent), 8)
        matched = {}
        for case, row in self.by_case.items():
            identity = key(row["script"], row["selected"], row["before"], row["initial"])
            if identity in independent:
                matched[case] = independent[identity]
        self.assertEqual(matched, {(15, "order_0"): "above", (16, "order_0"): "above",
                                   (35, "order_0"): "both", (35, "order_1"): "reverse"})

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
