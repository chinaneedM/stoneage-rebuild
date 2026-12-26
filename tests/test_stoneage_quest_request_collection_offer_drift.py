import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_collection_offer_drift as offers


class OfferDriftTests(unittest.TestCase):
    def test_changes_before_decision_and_during_receipt_preserve_different_images(self):
        data = offers.report(details=True)
        self.assertEqual(data["guarded"], dict(accepted=14, rejected=64, receipt_preserved=48))
        receipts = [r for r in data["entries"] if r[2] == len(r[-1]["replies"]) and "post" in r[-1]]
        self.assertEqual(len(receipts), 54)
        for n, kind, _, _, items, row in receipts:
            self.assertEqual(row["post"][0], [list(p) for p in enumerate(items, 5)])
            self.assertEqual(row["post"][1], [n] if kind != "abandon" else [])
            self.assertEqual(row["post"][-1], 20 if kind == "accept" else 19)
            self.assertEqual(row["changes"][0][0], len(row["replies"])-1)

    def test_pending_45_service_keeps_only_the_observed_prefix(self):
        cases = [r for r in offers._expand() if "post" not in r[-1]]
        self.assertEqual(len(cases), 8)
        for n, kind, at, tag, items, row in cases:
            self.assertEqual((n, row["stop"]), (45, "_NPC_EventWarpNpc"))
            self.assertIn(kind, ("accept", "reoffer"))
            self.assertIn(at, (1, 2))
            self.assertIn(tag, ("all", "reverse"))
            self.assertEqual(row["replies"], [32, 4])
            self.assertEqual([items[k-5] for k in row["cleared"]], [2764, 2760, 2761, 2762, 2763])
            self.assertEqual(row["calls"][-3:], [["take", 45], ["clear", 45], ["finish", 45]])

    def test_abandonment_can_lose_its_original_section(self):
        for n, kind, at, tag, _, row in offers._expand():
            if kind == "abandon" and at == 1 and tag in ("all", "reverse", "empty"):
                retained = tag != "empty" or n == 13
                self.assertEqual(row["post"][1], [n] if retained else [])
                self.assertEqual(row["post"][-1], 20 if retained else 19)
                self.assertEqual(row["requested"], [])

    def test_reoffer_resumes_after_abandonment_without_resetting_field_17(self):
        for n, kind, at, tag, ids, row in offers._expand():
            if kind == "reoffer" and "post" in row:
                self.assertEqual(row["post"][-1], 19)
                if tag == "same":
                    item = offers.events.ITEMS[n][0]
                    self.assertEqual(row["post"][0][-2:], [[18, item], [19, item]])
                    self.assertEqual(row["inserted"], [19])

    def test_invented_acknowledgment_write_rejected_even_after_rehash(self):
        rows = offers._expand()
        rows[-1][-1]["changes"].append([2, [["take", 45]]])
        with patch.object(offers, "TRACE", offers.digest(rows)), self.assertRaises(ValueError):
            offers._verify(rows)
