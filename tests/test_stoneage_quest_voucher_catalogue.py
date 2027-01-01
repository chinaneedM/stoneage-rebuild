"""Source-only controls for the ordinary voucher reward lists."""
from copy import deepcopy
import unittest
from unittest.mock import patch
from tools import stoneage_quest_voucher_catalogue as audit


class VoucherCatalogue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.physical = audit.evidence.pinned(*audit.TRANSFER)
        cls.early = audit.evidence.pinned(*audit.EARLY)
        cls.catalogue = audit.evidence.pinned(*audit.evidence.PINS["catalogue"])
        cls.items = audit.index(cls.physical)

    def setUp(self):
        self.data = dict(self.physical)
        self.data["files"] = [deepcopy(r) for r in self.physical["files"] if r[0] == audit.SCRIPT]
        self.operations = self.data["files"][0][6]
        self.visits = audit.evidence.voucher_visits()

    def compare(self):
        return audit.compare(self.data,self.early,self.catalogue,self.items,self.visits)

    def test_one_gap_and_two_reordered_projections(self):
        r = self.compare()
        self.assertEqual([s["empty_positions"] for s in r["sections"]], [[2],[],[]])
        self.assertEqual([s["numeric_order_matches_early"] for s in r["sections"]],[False,False,True])
        self.assertEqual([s["distinct_graphics"] for s in r["sections"]],[10,19,14])
        self.assertEqual((r["item_ids"],r["graphics"]),(49,41))
        self.assertEqual(r["shared_graphics"]["24110"],[[11837,0,7],[11838,0,8],[11853,1,20]])
        self.assertFalse(any(r[k] for k in ("empty_slot_meaning_known","probability_inferred",
                                             "actual_reward_verified")))

    def test_empty_component_must_not_be_removed(self):
        del self.operations[0][5][1]
        with self.assertRaisesRegex(ValueError, "comma positions"):
            self.compare()

    def test_empty_component_must_not_be_zero(self):
        self.operations[0][5][1][2][0][3] = 0
        with self.assertRaisesRegex(ValueError, "literal slot"):
            self.compare()

    def test_sorted_ids_are_not_the_physical_order(self):
        self.operations[2][2] = ",".join(sorted(self.operations[2][2].split(","),key=int))
        with self.assertRaisesRegex(ValueError, "physical line"):
            self.compare()

    def test_shared_graphic_cannot_substitute_another_item(self):
        pairs = dict(self.data["item01_joins"])
        pairs[11837] = pairs[11838]
        self.data["item01_joins"] = list(pairs.items())
        with self.assertRaisesRegex(ValueError, "item identity"):
            self.compare()

    def test_both_row_hashes_must_match_even_if_graphic_matches(self):
        pairs = dict(self.data["item01_joins"])
        self.items = dict(self.items)
        self.items[2692] = pairs[2692] = list(self.items[2692])
        self.items[2692][1] = "a"*64
        self.data["item01_joins"] = list(pairs.items())
        with self.assertRaisesRegex(ValueError, "item identity"):
            self.compare()

    def test_shared_list_does_not_merge_two_different_tasks(self):
        scope = audit.service_scope(self.physical,self.catalogue)
        self.assertEqual(scope["matched_declarations"], 50)
        self.assertEqual(scope["unique_arguments"], 34)
        self.assertEqual([c["debit"] for c in scope["shared_twenty_positions"]],[2754,2603])
        self.assertEqual(scope["verified_returns"],0)
        self.assertFalse(scope["rollback_proven"])

    def test_shared_list_does_not_authorize_the_other_voucher(self):
        data = deepcopy(self.physical)
        other = next(r for r in data["files"] if r[0] == "seimu/event/event01_2")
        op = next(r for r in other[6] if r[0] == 57)
        op[2] = "2754"
        op[3] = audit.sha256(b"DelItem:2754").hexdigest()
        op[5] = [[1,"2754",[[1,"2754","BARE_ITEM_INTEGER",2754,None]]]]
        with self.assertRaisesRegex(ValueError, "wrong obligation"):
            audit.service_scope(data,self.catalogue)

    def test_physical_context_is_not_the_catalogue_ordinal(self):
        data = deepcopy(self.physical)
        other = next(r for r in data["files"] if r[0] == "seimu/event/event01_2")
        next(r for r in other[6] if r[0] == 58)[4] = 4
        with self.assertRaisesRegex(ValueError, "wrong obligation"):
            audit.service_scope(data,self.catalogue)

    def test_unverified_service_return_is_not_a_reward(self):
        real = audit.evidence.pinned
        with patch.object(audit.evidence, "pinned") as read:
            def changed(name, blob):
                doc = real(name, blob)
                if "SERVICE-VARIANTS" in name:
                    doc["limits"]["service_return"] = True
                return doc
            read.side_effect = changed
            with self.assertRaisesRegex(ValueError, "service evidence"):
                audit.service_scope(self.physical,self.catalogue)

    def test_wrong_level_contact_rejected(self):
        self.visits["rows"][0]["level"] = 50
        with self.assertRaisesRegex(ValueError, "carried contact"):
            self.compare()


if __name__ == "__main__":
    unittest.main()
