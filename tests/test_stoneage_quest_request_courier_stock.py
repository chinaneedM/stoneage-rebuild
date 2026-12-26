import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_courier_stock as stock


class CourierStockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = stock.report()
        cls.lists = {v["argument_index"]: v for v in cls.doc["lists"]}
        cls.rows = {i: [(v["item"], v["position"], v["display_price"])
                        for v in cls.doc["rows"] if v["argument_index"] == i] for i in cls.lists}

    def test_all_fifteen_ranges_match_including_non_material_positions(self):
        self.assertEqual(self.doc["argument_index_base"], 0)
        self.assertEqual(self.doc["position_base"], 1)
        self.assertEqual(self.doc["buy_list_rate"], 1.0)
        self.assertEqual(self.doc["positions"], 287)
        self.assertEqual(self.doc["distinct_items"], 134)
        self.assertEqual(self.doc["material_count"], 8)
        self.assertEqual(self.doc["material_positions"], 21)
        self.assertEqual(len(self.lists), 15)
        self.assertEqual([v["listed_count"] for v in self.lists.values()],
                         [4, 32, 32, 4, 16, 24, 29, 4, 16, 24, 30, 4, 4, 32, 32])
        for v in self.lists.values():
            self.assertTrue(v["same_order"])
            self.assertEqual(v["listed_count"], v["candidate_count"])

    def test_seven_lists_share_one_position_for_2346(self):
        for i in (62, 123, 126, 147, 151, 162, 191):
            self.assertEqual(self.rows[i], [(2346, 3, 30)])

    def test_paired_materials_follow_list_order(self):
        for i in (67, 195):
            self.assertEqual(self.rows[i], [(11800, 1, 26), (11810, 9, 22)])
        for i in (70, 198):
            self.assertEqual(self.rows[i], [(12020, 9, 1), (12040, 25, 1)])
        for i in (130, 155):
            self.assertEqual(self.rows[i], [(12156, 6, 15), (12172, 18, 15)])

    def test_position_29_is_only_the_end_of_one_list(self):
        for i, length in ((131, 29), (156, 30)):
            self.assertEqual(self.rows[i], [(12212, 29, 20)])
            self.assertEqual(self.lists[i]["listed_count"], length)

    def test_drift_in_a_non_material_position_or_price_is_rejected(self):
        bindings = stock._sources()
        ids = bindings[62][2]
        ids[0], ids[1] = ids[1], ids[0]
        with self.assertRaisesRegex(ValueError, "stock order"):
            stock._summary(bindings, None)
        with patch.dict(stock.PRICES, {2346: 31}), self.assertRaisesRegex(ValueError, "stock receipt"):
            stock.report()

    def test_private_verification_does_not_fall_back_to_public_receipt(self):
        with self.assertRaisesRegex(ValueError, "missing or external"):
            stock.report(stock.SOURCE)
        with patch.object(stock, "_measure", return_value=[]), self.assertRaisesRegex(ValueError, "stock trace"):
            stock.report(stock.SOURCE.parent)
        with patch.object(stock, "SOURCE_SHA", "0"*64), self.assertRaisesRegex(ValueError, "shop index"):
            stock.report()

    def test_no_sale_or_ui_callbacks(self):
        self.assertEqual(stock._Stock.native_functions, {"_NPC_GetItemList", "_NPC_ItemStrStr",
                         "_NPC_Util_GetStrFromStrWithDelim", "_getStringFromIndexWithDelim_body", "_strcpysafe"})
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertNotIn("genout/", stock.serialize(self.doc))


if __name__ == "__main__":
    unittest.main()
