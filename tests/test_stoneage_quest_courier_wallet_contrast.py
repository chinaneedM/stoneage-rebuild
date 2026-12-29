from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_courier_wallet_contrast as wallet


class CourierWalletContrastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folders = []

        def temporary(**kwargs):
            directory = TemporaryDirectory(**kwargs)
            cls.folders.append(Path(directory.name))
            return directory

        with patch.object(wallet, "TemporaryDirectory", side_effect=temporary):
            cls.result = wallet.report()
        cls.rows = {(r["source"], r["birth"], r["basket"]): r for r in cls.result["cases"]}

    def test_independent_balances_and_purchases_for_each_birth(self):
        baskets = {"control": ([], 0), "short": ([110], 200), "exact": ([110, 620], 1000),
                   "surplus": ([20], 1040), "four_routes": ([20, 220, 20, 220], 4000)}
        self.assertEqual(len(self.result["cases"]), 40)
        self.assertEqual(len(self.rows), 40)
        for source, initial in (("map_setup", 10_000_000), ("creation_draft", 1_000_000)):
            for birth in range(1, 5):
                for name, (items, cost) in baskets.items():
                    row = self.rows[source, birth, name]
                    self.assertEqual((row["initial"], row["purchases"], row["spent"], row["after_purchase"]),
                                     (initial, items, cost, initial - cost))

    def test_setup_actor_keeps_parcel_without_acceptance(self):
        for (source, _, _), row in self.rows.items():
            if source == "map_setup":
                self.assertEqual((row["outcome"], row["delivered"], row["parcels_retained"], row["pending"]),
                                 ("above_cap", [], 1, 0))
                self.assertEqual(row["final_gold"], 10_000_000 - row["spent"])
        self.assertEqual(self.result["evidence"]["courier_cap"], 1_000_000)
        self.assertEqual(self.result["first_delivery_max_balance"], 999_000)
        upper = self.result["empty_bag_single_counter_no_reuse_max_spend"]
        self.assertEqual(upper, 14 * 6500)
        self.assertLess(upper, 10_000_000 - self.result["first_delivery_max_balance"])

    def test_insufficient_room_preserves_both_pending_flag_and_parcel(self):
        for birth in range(1, 5):
            for name, remaining in (("control", 1_000_000), ("short", 999_800)):
                row = self.rows["creation_draft", birth, name]
                self.assertEqual((row["outcome"], row["delivered"], row["parcels_retained"], row["pending"]),
                                 ("wallet_cap", [], 1, 1))
                self.assertEqual(row["final_gold"], remaining)

    def test_exact_surplus_and_four_consecutive_deliveries(self):
        items = [2622, 2623, 2624, 2625]
        for birth in range(1, 5):
            order = items[birth-1:] + items[:birth-1]
            for name, expected, gold in (("exact", order[:1], 1_000_000), ("surplus", order[:1], 999_960),
                                         ("four_routes", order, 1_000_000)):
                row = self.rows["creation_draft", birth, name]
                self.assertEqual((row["outcome"], row["delivered"], row["final_gold"]),
                                 ("completed", expected, gold))
                self.assertEqual((row["parcels_retained"], row["pending"]), (0, 0))
        self.assertEqual(sum(len(r["delivered"]) for r in self.rows.values()), 24)

    def test_no_persistent_files_or_live_claims(self):
        self.assertEqual(len(set(self.folders)), 40)
        self.assertFalse(any(p.exists() for p in self.folders))
        self.assertEqual((self.result["checkpoints"], self.result["failed_replacements"]), (264, 224))
        for row in self.rows.values():
            self.assertEqual(row["failed_replacements"], row["checkpoints"] - 1)
        self.assertEqual(self.result["limits"], dict(
            temporary_saves=True, synthetic_actors=True, initial_unrelated_items=1, synthetic_offers=True,
            synthetic_positions=True, npc_presence_fixture=True, ordinary_rate=1.0, travel_verified=False,
            live_shop=False, native_execution=False, character_creation=False, user_save_modified=False,
            original_assets=False))
        self.assertNotIn("fixture-", wallet.serialize(self.result))

    def test_changed_source_or_price_fails_before_any_save(self):
        draft = wallet.birth.report()
        draft["drafts"][0]["gold"] = 10_000_000
        world = wallet._load(wallet.home.BASE, wallet.home.PIN)
        world["result"]["initial_stone"] = 1_000_000
        stock = wallet.shop._numeric_rows()
        altered = [replace(r, raw_cost=799) if r.item_id == 620 else r for r in stock]
        with patch.object(wallet, "TemporaryDirectory") as temporary:
            for mutation in (patch.object(wallet.birth, "report", return_value=draft),
                             patch.object(wallet, "_load", return_value=world),
                             patch.object(wallet.shop, "_numeric_rows", return_value=altered)):
                with mutation, self.assertRaises(ValueError):
                    wallet.report()
            temporary.assert_not_called()

    def test_debit_without_item_is_detected(self):
        issuer, _ = wallet.lab.routes(wallet.lab.bind_fixture())[0]
        start = wallet.lab.start(issuer, 1, 1, 1_000_000)
        original = wallet.lab.encode(start)
        purchase = wallet.apply_normal_single_item_purchase

        def lose_item(session, offer):
            result = purchase(session, offer)
            damaged = replace(result.session.player_state, inventory=session.player_state.inventory)
            return replace(result, session=replace(result.session, player_state=damaged))

        with patch.object(wallet, "apply_normal_single_item_purchase", side_effect=lose_item):
            self.assertRaisesRegex(ValueError, "unexpected purchase", wallet._purchase, start, wallet._stock()[110])
        self.assertEqual(wallet.lab.encode(start), original)


if __name__ == "__main__":
    unittest.main()
