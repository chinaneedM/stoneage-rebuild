from copy import deepcopy
import unittest

from tools import stoneage_quest_request_poru as poru


class PoruTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = poru.load_report()
        cls.rows = cls.report["observations"]

    def test_centers_include_auxiliary_without_any_time(self):
        source = self.report["sources"]
        self.assertEqual(len(source["centers"]), 6)
        self.assertTrue(all(c[-1] is None for c in source["centers"]))
        self.assertEqual(source["request_closed"], [True, True, False])
        self.assertFalse(any(self.report["limits"].values()))

    def test_active_flags_and_unclosed_65_request(self):
        for n, active, section, count in ((63, [63], 3, 8), (64, [64], 5, 11), (65, [64, 65], 7, 12)):
            row = self.rows[str(n)]
            self.assertEqual(len(row["controls"]), count)
            for request in (row["request"], row["controls"]["full_request"]):
                self.assertEqual(request["selected"][0], [section, 1])
                self.assertTrue(request["decline"])
                self.assertEqual(request["changes"], [[1, [["take", n]]]])
                self.assertEqual(request["post"][1], active)
                self.assertEqual(request["post"][3:], [1, 20])
            self.assertEqual(row["request"]["post"], row["active"]["post"])
        self.assertEqual(self.rows["64"]["request"]["replies"], [4, 32, 32, 1])
        self.assertEqual(self.rows["64"]["missing"]["post"], self.report["inputs"]["65"])
        self.assertEqual(self.rows["65"]["active"]["changes"], [[0, [["take", 65]]]])

    def test_end63_is_separate_and_18544_needs_two_spaces(self):
        row = self.rows["63"]
        self.assertEqual(row["controls"]["zero"]["stop"], "_rand")
        self.assertEqual(row["offer"]["post"], row["request"]["post"])
        self.assertNotEqual(row["offer"]["post"], self.report["inputs"]["64"])
        refill = row["controls"]["refill"]
        self.assertEqual(refill["post"][0], [[5, 18544], [6, 18544]])
        self.assertEqual(refill["changes"][0][0], 0)
        self.assertFalse(row["controls"]["last_slot"]["requested"])
        self.assertFalse(row["controls"]["held"]["changes"])

    def test_independent_four_item_offer_and_refusals(self):
        row = self.rows["64"]
        controls = row["controls"]
        for key in ("without_63", "now63", "without_64"):
            self.assertFalse(controls[key]["changes"])
        self.assertEqual(controls["zero"]["post"][1], [64])
        for i in (18556, 18557, 18558, 18559):
            missing = controls[f"missing_{i}"]
            self.assertEqual(missing["selected"][0], [2 if i == 18558 else 3, 1])
            self.assertFalse(missing["changes"])
        self.assertEqual(row["preloaded"]["post"], row["ready"]["post"])
        for n, index, origin in (("63", 1, "active"), ("64", 0, "ready")):
            offer = self.rows[n]["offer"]
            self.assertEqual(offer["post"], self.rows[n][origin]["post"])
            self.assertEqual(offer["section"], [index, 1])
            self.assertEqual(offer["header"], [0, 12, 235])
            self.assertIsNone(offer["declined_header"])
            self.assertNotIn(int(n), offer["post"][2])

    def test_service_stops_do_not_supply_next_input(self):
        row = self.rows["65"]
        self.assertEqual(row["active"]["post"], self.report["service_inputs"]["first"])
        self.assertEqual(self.report["service_inputs"]["second"][0], [[5, 18551]])
        for index, name in enumerate(("first", "second")):
            stop = row["service_stops"][name]
            self.assertNotIn("post", stop)
            self.assertEqual(stop["stop"], poru.SERVICE)
            self.assertEqual(stop["requested"], [18551 + index])
            self.assertEqual(stop["inserted"], [5 + index])
            self.assertEqual(row["controls"][name]["selected"][0], [4 + index, 1])
            self.assertEqual(row["controls"][name]["changes"], [[0, [["take", 65]]]])

    def test_65_controlled_delivery_and_lost_reward(self):
        row = self.rows["65"]
        self.assertEqual(row["preloaded"]["post"][0], [[5, 18551], [6, 18552]])
        self.assertEqual(row["independent"]["cleared"], [5, 6])
        self.assertEqual(row["independent"]["post"], [[[5, 18553]], [64], [63, 65], 1, 20])
        self.assertEqual(row["independent"]["post"], row["repeat"]["post"])
        controls = row["controls"]
        self.assertEqual(controls["only_now65"]["post"][1:3], [[], [65]])
        self.assertEqual(controls["only_now64"]["post"][1:3], [[64, 65], []])
        self.assertEqual(controls["end64"]["selected"][0], [0, 1])
        self.assertFalse(controls["end64"]["changes"])
        self.assertEqual(controls["full_delivery"]["inserted"], [18])
        self.assertEqual(controls["refill"]["post"], row["independent"]["post"])
        for key in ("factory", "insert"):
            self.assertEqual(controls[key]["post"], [[], [64], [63, 65], 1, 20])
            self.assertEqual(controls[key]["cleared"], [5, 6])

    def test_reject_substitutions(self):
        for label in ("clock", "service", "flag", "refusal", "preload"):
            data = deepcopy(self.report)
            rows = data["observations"]
            if label == "clock":
                data["sources"]["centers"][0][-1] = 0
            elif label == "service":
                rows["65"]["service_stops"]["first"]["post"] = data["service_inputs"]["second"]
            elif label == "flag":
                rows["65"]["independent"]["post"][1] = []
            elif label == "refusal":
                rows["63"]["offer"]["post"][2].append(63)
            else:
                rows["64"]["preloaded"] = rows["64"]["request"]
            with self.subTest(label=label), self.assertRaises(ValueError):
                poru.verify(data)


if __name__ == "__main__":
    unittest.main()
