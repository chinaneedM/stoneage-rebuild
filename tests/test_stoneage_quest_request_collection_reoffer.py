from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_collection_reoffer as offers


class CollectionReofferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples = offers._expand()

    def test_full_and_failed_offers_do_not_write_a_new_image(self):
        store = offers.disk.LocalFilesystemPersistenceStore
        with patch.object(store, "save", autospec=True, side_effect=store.save) as save:
            totals = offers._verify(self.samples)["counts"]
        self.assertEqual(totals["failed"], 180)
        self.assertEqual(totals["full"], 32)
        self.assertEqual(save.call_count, 62 + 150)
        self.assertEqual(totals["issued"], 90)

    def test_field_change_and_old_item_persist_across_failed_and_successful_reoffers(self):
        for n, holes, rows in self.samples:
            with self.subTest(n=n, holes=holes):
                if not holes:
                    self.assertEqual(len(rows), 1)
                    self.assertEqual(rows[0]["changes"], [])
                    continue
                create, insert, accepted, abandoned, *again = rows
                self.assertEqual(create["post"], insert["post"])
                self.assertEqual(accepted["inserted"], holes[:1])
                self.assertEqual(accepted["post"][0], abandoned["post"][0])
                self.assertEqual(accepted["post"][1], [n])
                self.assertEqual(abandoned["post"][1:3], [[], []])
                self.assertEqual(abandoned["post"][-1], 19)
                self.assertEqual([r["post"] for r in again[:-1]], [abandoned["post"]] * (len(again)-1))
                final = again[-1]["post"]
                self.assertEqual(final[-1], 19)
                self.assertEqual(final[1], [n] if len(holes) == 2 else [])
                given = 2431 if n == 13 else 2764
                self.assertEqual([k for k, v in final[0] if v == given], holes)

    def test_circular_pair_is_recorded_by_physical_slot_order(self):
        for task in (13, 45):
            rows, = [rows for n, holes, rows in self.samples if task == n and holes == [5, 19]]
            self.assertEqual(rows[2]["inserted"], [5])
            self.assertEqual(rows[-1]["inserted"], [19])
            self.assertEqual(rows[-1]["replies"], [4, 1] if task == 13 else [32, 4, 1])

    def test_modified_preserved_item_is_rejected_even_with_its_own_hash(self):
        changed = deepcopy(self.samples)
        changed[-1][-1][3]["post"][0].pop()
        with patch.object(offers, "TRACE", offers.digest(changed)), self.assertRaises(ValueError):
            offers._verify(changed)
