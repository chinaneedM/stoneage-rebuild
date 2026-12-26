from copy import deepcopy
from unittest import TestCase

from tools import stoneage_quest_request_collection_encounters as audit


class CollectionEncounterTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()

    def test_distinguish_group_ids_from_variant_ids(self):
        early = self.doc["links"][:3]
        self.assertEqual([r["variant"] for r in early], [513, 514, 515])
        self.assertEqual([r["item"] for r in early], [2428, 2429, 2430])
        self.assertTrue(all(r["floor"] is r["encounter"] is r["group"] is None for r in early))
        self.assertEqual([r["npc_floor"] for r in early], [10701, 10703, 10705])
        self.assertEqual(len(self.doc["unrelated_groups"]), 7)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_final_pair_not_in_ascending_order(self):
        self.assertEqual([(r["floor"], r["group"], r["variant"], r["item"]) for r in self.doc["links"][3:]],
                         [(100, 711, 1305, 2760), (200, 712, 1306, 2761), (400, 713, 1307, 2763),
                          (300, 714, 1308, 2762)])
        self.assertEqual(self.doc["unrelated_coordinates"], [[123, 6, 713], [125, 6, 713]])
        for r in self.doc["links"][3:]:
            self.assertEqual(r["group_items"], [2764, r["item"]])
            self.assertTrue(r["additional_variants"])
        scope = deepcopy(audit.prior.report()["private_scope"])
        scope["groups"][2][3] = 2762
        with self.assertRaises(ValueError):
            audit._links(scope)

    def test_same_value_coordinate_cannot_substitute_for_a_group(self):
        rows = [[0]*33 for _ in range(660)]
        for i, col, key, index, floor, value in audit.PLACEMENTS:
            row = rows[i-1]
            row[0], row[1], row[col-1], row[col+9] = index, floor, key, value
        for i, col, v in (*audit.FOREIGN_GROUPS, (123, 6, 713), (125, 6, 713)):
            rows[i-1][col-1] = v
        def check():
            audit._encounters("\n".join(",".join(map(str, row)) for row in rows).encode())
        check()
        for i, col in ((34, 1), (34, 2), (34, 13), (34, 23), (123, 6), (352, 13)):
            value = rows[i-1][col-1]
            rows[i-1][col-1] = 0
            with self.assertRaises(ValueError):
                check()
            rows[i-1][col-1] = value
