from copy import deepcopy
import unittest

from tools import stoneage_quest_request_branching as lab


class BranchingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = lab.load_report()
        cls.rows = cls.report["observations"]

    def test_numbered_sections_and_control_scope(self):
        sources = self.report["sources"]
        self.assertEqual(len(sources["sites"]), 8)
        self.assertEqual(sources["missing_catalogue_grants"], [2457, 2458, 2459])
        self.assertEqual(sources["sections"]["REQUEST"], [[21, 2], [22, 2], [61, 2], [174, 1]])
        self.assertEqual(sources["sections"]["ACCEPT"], [
            [21, 1], [22, 1], [61, 0], [61, 1], [62, 0], [62, 2], [171, 0], [172, 0], [173, 0], [174, 0]])
        self.assertEqual(self.report["summary"], dict(requests=4, accepts=10, controls=48,
                                                      field30_openings=32, cross_orders=4, choices_17=3))
        self.assertFalse(any(self.report["limits"].values()))

    def test_field30_distinct_conditions_and_first_match(self):
        data = self.rows["2"]
        entries = data["matrix"]
        for field in range(16):
            left, right = entries[str(field)]
            self.assertEqual(left[0], [2, 1] if field & 2 else [2, 2] if field & 4 else [-1, -1])
            self.assertEqual(right[0], [2, 1] if field & 1 else [2, 2] if field & 8 else [-1, -1])
            self.assertTrue(left[-1] and right[-1])
        for key, rows in data["routes"].items():
            sent, returned = (2415, 2414) if key in ("1", "8") else (2414, 2415)
            self.assertEqual(rows[0]["post"], [[[5, sent]], [2], [], 1, 20])
            self.assertEqual(rows[1]["post"], [[[5, returned]], [], [2], 1, 20])
            self.assertEqual(data["clean"][key][1], [0, 12, 237])
        for key in ("1", "2"):
            self.assertEqual(data["controls"]["low_" + key]["stop"], "_rand")
            self.assertFalse(data["controls"]["full_" + key]["changes"])
            self.assertEqual(data["controls"]["active_" + key]["replies"], [8, 1])

    def test_six_empty_one_two_and_three(self):
        data = self.rows["6"]
        request, issue = data["route"]
        self.assertEqual(request["post"], [[], [6], [], 1, 20])
        self.assertEqual(issue["requested"], [2414, 2414])
        self.assertEqual(issue["selected"][0], [0, 1])
        self.assertEqual(issue["post"], data["held"]["post"])
        c = data["controls"]
        self.assertEqual(c["one"]["selected"][0], [2, 1])
        self.assertEqual(c["one"]["inserted"], [6])
        self.assertEqual(c["one"]["post"], issue["post"])
        self.assertEqual(c["occupied_13"]["inserted"], [18, 19])
        self.assertFalse(c["occupied_14"]["changes"])
        self.assertEqual(c["unnumbered"]["post"], [[[5, 2414]], [], [6], 1, 20])
        for count, ordinal in ((1, 1), (2, 0), (3, 0)):
            refusal = data["offers"][str(count)]
            self.assertEqual(refusal["section"], [ordinal, 1])
            self.assertIsNone(refusal["declined_header"])
            self.assertEqual(refusal["post"][1:3], [[6], []])
            self.assertEqual(len(refusal["post"][0]), count)

    def test_interleaving_can_consume_all_three_copies(self):
        cross = self.rows["cross"]
        self.assertEqual(cross["2-6"]["order"], [61, 62, 21, 22])
        self.assertEqual(cross["1-6"]["order"], [61, 62, 22, 21])
        rows = cross["2-6"]["rows"]
        self.assertEqual(rows[2]["post"], [[[5, 2414], [6, 2414], [7, 2414]], [2, 6], [], 1, 20])
        self.assertEqual(rows[3]["cleared"], [5, 6, 7])
        self.assertEqual(rows[3]["post"], [[[5, 2415]], [6], [2], 1, 20])
        self.assertEqual(cross["1-6"]["rows"][-1]["cleared"], [7])
        self.assertEqual(cross["1-6"]["rows"][-1]["post"][0], rows[2]["post"][0])
        self.assertEqual(cross["1-2"]["rows"][-1]["inserted"], [6])
        self.assertEqual(cross["2-2"]["rows"][-1]["inserted"], [6, 7])

    def test_seventeen_requires_both_materials_and_active_flag(self):
        data = self.rows["17"]
        self.assertEqual(data["request"]["post"], [[[5, 2505]], [17], [], 1, 20])
        self.assertEqual(data["controls"]["replace"]["post"], data["request"]["post"])
        self.assertEqual(data["active"]["changes"], [[0, [["take", 17]]]])
        for site in ("171", "172", "173"):
            self.assertEqual(data["missing"][site]["stop"], "_rand")
            self.assertFalse(data["controls"]["without_flag_" + site]["changes"])
            for code in (2457, 2458, 2459, 2505):
                missing = data["controls"][f"missing_{site}_{code}"]
                self.assertFalse(missing["changes"])
                self.assertEqual(missing["post"][1:3], [[17], []])

    def test_seventeen_choices_exclude_repeated_grants(self):
        rows = self.rows["17"]["routes"]
        for key, code in (("171", 2462), ("172", 2460), ("173", 2461)):
            request, delivery, *others = rows[key]
            self.assertEqual(request["post"][0], [[5, 2457], [6, 2458], [7, 2459], [8, 2505]])
            self.assertEqual(delivery["cleared"], [5, 6, 7, 8])
            self.assertEqual(delivery["post"], [[[5, code]], [], [17], 1, 20])
            self.assertEqual(len(others), 2)
            for repeat in others:
                self.assertEqual(repeat["post"], delivery["post"])
                self.assertFalse(repeat["changes"])

    def test_lost_grants_after_delivery_preserve_observed_completion(self):
        for fault in ("factory", "insert"):
            for key in ("1", "2"):
                values = self.rows["2"]["controls"]
                self.assertEqual(values[f"request_{key}_{fault}"]["post"], [[], [], [], 1, 20])
                self.assertEqual(values[f"delivery_{key}_{fault}"]["post"], [[], [], [2], 1, 20])
            self.assertEqual(self.rows["6"]["controls"][fault]["post"], [[], [6], [], 1, 20])
            for site in ("171", "172", "173"):
                self.assertEqual(self.rows["17"]["controls"][f"delivery_{site}_{fault}"]["post"],
                                 [[], [], [17], 1, 20])

    def test_fabricated_choices_and_service_returns_are_rejected(self):
        for field in ("alternative", "offer", "cross", "reward", "scope"):
            data = deepcopy(self.report)
            rows = data["observations"]
            if field == "alternative":
                rows["2"]["matrix"]["4"][0][0] = [2, 1]
            elif field == "offer":
                rows["6"]["offers"]["2"]["post"][2] = [6]
            elif field == "cross":
                rows["cross"]["2-6"]["rows"][-1]["cleared"] = [7]
            elif field == "reward":
                rows["17"]["routes"]["171"][1]["post"][0][0][1] = 2460
            else:
                data["limits"]["clean_confirmed"] = True
            with self.subTest(field=field), self.assertRaises(ValueError):
                lab.verify(data)


if __name__ == "__main__":
    unittest.main()
