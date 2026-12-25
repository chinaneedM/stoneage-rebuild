from copy import deepcopy
import unittest

from tools import stoneage_quest_request_collections as samples


class CollectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = samples.load_report()
        cls.rows = cls.data["observations"]

    def test_fixed_references_and_unknown_materials(self):
        self.assertEqual([r[:4] for r in self.data["sources"]["sites"]], [[13, 1112, 16, 15], [45, 6000, 58, 44]])
        self.assertEqual(self.data["sources"]["absent_in_catalogue_grants"], [2428, 2429, 2430, 2760, 2761, 2762, 2763])
        self.assertFalse(any(self.data["limits"].values()))
        for pair in ((13, True), (45, 32), (13, -1), (13.0, 1)):
            with self.assertRaises(ValueError):
                samples.subset(*pair)

    def test_request_and_capacity_contrasts(self):
        for n, level, item in ((13, 16, 2431), (45, 60, 2764)):
            sample = self.rows[str(n)]
            self.assertEqual(sample["request"]["post"], [[[5, item]], [n], [], level, 20])
            controls = sample["controls"]
            self.assertEqual(len(controls), 15)
            for tag in ("low", "full", "request_factory", "request_insert"):
                self.assertFalse(controls[tag]["inserted"] or controls[tag]["post"][1])
            self.assertEqual(controls["last"]["inserted"], [19])
            self.assertEqual(controls["abandon"]["post"], [[[5, item]], [], [], level, 19])
            self.assertEqual(controls["held"]["post"][0], [[5, item], [6, item]])

    def test_incomplete_13_masks_and_message_grant_timing(self):
        rows = self.rows["13"]["matrix"]
        self.assertEqual(len(rows), 16)
        for mask in range(14):
            row = rows[str(mask)]
            before = samples.subset(13, mask)
            self.assertEqual(row["post"][1:], [[13], [], 16, 20])
            if mask & 1:
                self.assertEqual(row["replies"][0], 8)
                self.assertEqual(row["post"], samples._post(before))
            else:
                self.assertEqual(row["changes"][0][0], 0)
                self.assertEqual(row["post"][0][-1], [5 + len(before.ids), 2431])

    def test_three_required_items_may_be_supplied_without_request_item(self):
        rows = self.rows["13"]["matrix"]
        self.assertEqual(rows["14"]["post"], rows["15"]["post"])
        self.assertEqual(rows["15"]["post"], [[[5, 2450]], [], [13], 16, 20])
        self.assertEqual(rows["14"]["cleared"], [5, 6, 7])
        self.assertEqual(rows["15"]["cleared"], [6, 7, 8, 5])
        controls = self.rows["13"]["controls"]
        self.assertEqual(controls["without_flag"]["inserted"], [9])
        self.assertEqual(controls["low_delivery"]["post"][0], [[5, 2450]])
        self.assertEqual(controls["duplicate"]["cleared"], [6, 9, 7, 8, 5])
        for key in ("delivery_factory", "delivery_insert"):
            self.assertEqual(controls[key]["post"], [[], [], [13], 16, 20])

    def test_45_requires_all_five_before_the_unresolved_service(self):
        rows = self.rows["45"]["matrix"]
        self.assertEqual(len(rows), 32)
        for mask in range(31):
            row = rows[str(mask)]
            self.assertEqual((row["headers"][0], row["replies"][0]), ([12, 232], 8))
            self.assertEqual(row["post"], samples._post(samples.subset(45, mask)))
        self.assertEqual(rows["31"]["cleared"], [5, 6, 7, 8, 9])
        self.assertEqual(rows["31"]["inserted"], [5])

    def test_45_service_entry_is_not_a_saved_success(self):
        sample = self.rows["45"]
        c = sample["controls"]
        self.assertEqual(c["without_flag"], sample["matrix"]["31"])
        self.assertFalse(c["low_delivery"]["changes"])
        self.assertEqual(c["full_delivery"]["inserted"], [15])
        self.assertEqual(c["duplicate"]["cleared"], [5, 6, 10, 7, 8, 9])
        for key in ("delivery_factory", "delivery_insert", "without_flag", "duplicate", "full_delivery"):
            row = c[key]
            self.assertNotIn("post", row)
            self.assertEqual(row["stop"], "_NPC_EventWarpNpc")
            self.assertEqual(row["calls"][-2:], [["clear", 45], ["finish", 45]])
            if key.startswith("delivery_"):
                self.assertFalse(row["inserted"])

    def test_rejects_missing_mask_source_or_fabricated_poststate(self):
        for key in ("mask", "source", "post", "scope"):
            data = deepcopy(self.data)
            if key == "mask":
                del data["observations"]["13"]["matrix"]["14"]
            elif key == "source":
                data["sources"]["absent_in_catalogue_grants"].pop()
            elif key == "post":
                data["observations"]["45"]["matrix"]["31"]["post"] = []
            else:
                data["limits"]["full_journey"] = True
            with self.assertRaises(ValueError):
                samples.verify(data)


if __name__ == "__main__":
    unittest.main()
