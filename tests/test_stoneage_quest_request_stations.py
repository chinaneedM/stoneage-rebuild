"""Event 28 inventory witness and event 31 offer boundaries."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_stations as s


class StationsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = s.load_report()
        cls.data = cls.doc["observations"]

    def test_shared_owner_and_distinct_endpoints(self):
        sites = self.doc["points"]
        self.assertEqual(len(sites), 30)
        self.assertEqual(sites[24][:4], [24, 31705, 25, 21])
        self.assertEqual([r[1:4] for r in sites[25:]], [[31706, x, 4] for x in (23, 29, 20, 26, 32)])
        self.assertEqual(len(self.doc["sections"]), 85)
        self.assertEqual([r[1:4] for r in self.doc["sections"] if r[0] == 24],
                         [[0, 28, "ACCEPT"], [1, 31, "REQUEST"], [2, 31, "REQUEST"], [3, 28, "MESSAGE"]])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_nonconsecutive_inventory_witness(self):
        self.assertEqual(self.doc["order"], [0, 5, 8, 12, 15, 19, 24, 24])
        chain = self.data["chain"]
        self.assertEqual(chain[0]["post"], [[], [28], [], 31, 20])
        self.assertTrue(all(r["decline"] for r in chain))
        for i, row in enumerate(chain[1:6]):
            self.assertEqual(row["selected"][0], [2, 1])
            self.assertEqual(row["inserted"], [5+i])
            self.assertEqual(row["requested"], [2507+2*i])
            self.assertEqual(row["post"][1:3], [[28], []])
        self.assertEqual(chain[6]["cleared"], [])
        self.assertEqual(chain[6]["post"][0], chain[5]["post"][0]+[[10, 2517]])
        self.assertEqual(chain[6]["post"][1:3], [[], [28]])
        self.assertEqual(chain[7]["selected"][0], [2, 1])
        self.assertEqual(chain[7]["post"][1:3], [[31], [28]])
        self.assertEqual(chain[6]["post"][0], chain[7]["post"][0])

    def test_all_material_sections_with_source_exceptions(self):
        matrix = {(r[0], r[1]): r[2:5] for r in self.data["matrix"]}
        self.assertEqual(set(matrix), {(i, j) for i in range(1, 24) for j in range(3)})
        self.assertEqual([k for k, (_, item, _) in matrix.items() if item is None], [(21, 2)])
        self.assertEqual(matrix[23, 0], [[2515], 2516, 6])
        self.assertEqual(matrix[5, 1], [[2508], 2507, 6])
        self.assertEqual(matrix[1, 0], [[2507], 2508, 6])
        self.assertEqual(matrix[8, 2], [[], 2509, 5])
        self.assertEqual(next(r[4] for r in self.doc["sections"] if r[:2] == [23, 0]), [])
        both = self.data["controls"]["both"]
        self.assertEqual(both["selected"][0], [0, 1])
        self.assertEqual(both["post"][0], [[5, 2508], [6, 2507], [7, 2508]])

    def test_first_missing_group_reasserts_existing_flag(self):
        for i, row in enumerate(self.data["missing"]):
            self.assertEqual(row["selected"], [3, i+1])
            self.assertEqual(row["ops"], [["take", 28]])
            self.assertEqual(row["post"][1:3], [[28], []])
            self.assertNotIn(row["missing"], [x for _, x in row["post"][0]])
            self.assertIn(row["missing"]+1, [x for _, x in row["post"][0]])

    def test_uninserted_item_and_replacement_have_distinct_flags(self):
        c = self.data["controls"]
        for name in ("finish_factory", "finish_insert", "full_finish"):
            self.assertEqual(c[name]["requested"], [2517])
            self.assertFalse(c[name]["inserted"])
            self.assertEqual(c[name]["post"][1:3], [[], [28]])
        for name in ("replace_factory", "replace_insert", "full_replace"):
            self.assertFalse(c[name]["inserted"])
            self.assertEqual(c[name]["post"][1:3], [[], [28]])
        self.assertEqual(c["replace"]["selected"][0], [1, 1])
        self.assertEqual(c["replace"]["post"], [[[5, 2517]], [31], [28], 31, 20])
        self.assertEqual(c["full_new"]["requested"], [])
        self.assertEqual(c["full_held"]["requested"], [2507])
        self.assertFalse(c["full_held"]["inserted"])

    def test_five_independent_offers_only(self):
        self.assertEqual(self.doc["offer_sites"], [25, 26, 27, 28, 29])
        self.assertEqual(len(self.data["offers"]), 5)
        for row in self.data["offers"]:
            self.assertEqual(row["headers"], [[12, 235]])
            self.assertEqual(row["replies"], [8])
            self.assertEqual(row["changes"], [])
            self.assertEqual(row["post"], self.data["chain"][-1]["post"])
        for name in ("low", "inactive", "no28", "no_end", "no_now", "no_item", "end31"):
            row = self.data["controls"][name]
            self.assertEqual(row["stop"], "_rand")
            self.assertFalse(row["changes"])

    def test_reject_assumed_grant_and_removed_slots(self):
        for key, index, field, value in (("offers", 0, "replies", [4]), ("chain", 6, "cleared", [5, 6, 7, 8, 9]),
                                         ("matrix", 62, 3, 2516), ("missing", 3, "selected", [3, 5])):
            altered = deepcopy(self.doc)
            altered["observations"][key][index][field] = value
            with self.assertRaises(ValueError):
                s.verify(altered)

    def test_reject_wrong_ownership_and_claimed_visit_order(self):
        altered = deepcopy(self.doc)
        altered["points"][24][1] = 31706
        with self.assertRaises(ValueError):
            s.verify(altered)
        altered = deepcopy(self.doc)
        altered["limits"]["required_visit_order"] = True
        with self.assertRaises(ValueError):
            s.verify(altered)
