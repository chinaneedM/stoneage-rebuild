from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_courier_roundtrip as lab
from tools.stoneage_singleplayer_domain import (
    EnemyVariantId, InventoryItem, InventorySlot, ItemTemplateId, PetActor, PetSlot,
    PetTemplateId, RuntimeObjectId,
)

grant, runtime = lab.grant, lab.runtime


class CourierRoundtripTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack = lab.bind_fixture()
        cls.pairs = lab.routes(cls.pack)

    def test_reopen_after_success_and_failed_file_replacement(self):
        result = lab.report()
        self.assertEqual((result["completed_reissue_refusals"], result["save_replacements_refused"]), (4, 12))
        self.assertEqual([(r["sender"], r["item"], r["receiver"]) for r in result["routes"]],
                         [(1011, 2622, 2011), (2011, 2623, 1011), (3011, 2624, 4011), (4011, 2625, 3011)])
        for row in result["routes"]:
            self.assertEqual(row["gold"], 1000000)
            self.assertEqual(set(row["remaining"]), grant.IDS - {row["item"]})

    def test_all_four_in_one_save_in_non_numeric_order(self):
        with TemporaryDirectory() as folder:
            first = lab.start(self.pairs[3][0], 4, 9, 100)
            last = first
            settled = set()
            for index in (3, 1, 2, 0):
                issuer, receiver = self.pairs[index]
                last = lab.trip(self.pack, (issuer, receiver), lab.near(last, issuer), Path(folder))
                settled.add(issuer["item"])
                for row, _ in self.pairs:
                    offer = lab.offer(self.pack, row, lab.near(last, row))
                    self.assertEqual(offer.status, "completed" if row["item"] in settled else "available")
            self.assertEqual(last.player_state.character.fields["gold"], 4100)
            self.assertEqual(last.player_state.inventory, first.player_state.inventory)
            self.assertEqual(len(last.world_flags - first.world_flags), 8)

    def test_accept_before_issue_and_restore_missing_item(self):
        for issuer, dest in self.pairs:
            state = lab.near(lab.start(issuer, 1, 1, 0), dest)
            entry = lab.offer(self.pack, dest, state)
            pending = lab.attempt(runtime.accept, self.pack, state, entry, "accepted")
            missing = lab.offer(self.pack, dest, pending)
            lab.attempt(runtime.submit, self.pack, pending, missing, "missing_requirement")
            start = lab.near(lab.decode(lab.encode(pending)), issuer)
            held = lab.attempt(grant.receive, self.pack, start, lab.offer(self.pack, issuer, start), "received")
            ready = lab.near(held, dest)
            self.assertEqual(lab.offer(self.pack, dest, ready).status, "ready")
            lab.attempt(runtime.submit, self.pack, ready, missing, "stale_or_unavailable")

    def test_corrupt_pair_and_unrelated_stage_are_not_interchangeable(self):
        for issuer, dest in self.pairs:
            fresh = lab.start(issuer, 1, 1, 0)
            original = lab.offer(self.pack, issuer, fresh)
            flag = lab.offer(self.pack, dest, lab.near(fresh, dest)).flag
            corrupt = replace(fresh, world_flags=frozenset([flag + ":completed"]))
            lab.attempt(grant.receive, self.pack, corrupt, original, "stale_or_unavailable")
            blocked = lab.offer(self.pack, issuer, corrupt)
            self.assertIn("异常", grant.describe(self.pack, blocked))
            lab.attempt(grant.receive, self.pack, corrupt, blocked, "invalid_flags")
            self.assertEqual(lab.offer(self.pack, dest, lab.near(corrupt, dest)).status, "invalid_flags")
            for stage in (5, 6):
                other = flag.rsplit(":", 1)[0] + ":" + str(stage)
                separate = replace(fresh, world_flags=frozenset([other + ":accepted", other + ":completed"]))
                self.assertEqual(lab.offer(self.pack, issuer, separate).status, "available")

    def test_resolve_unique_bound_receiver_again_on_confirmation(self):
        for issuer, dest in self.pairs:
            start = lab.start(issuer, 1, 9, 10)
            q = lab.offer(self.pack, issuer, start)
            for replacements in ({}, {dest["key"]: dest, ("duplicate", 1): dest},
                                 {dest["key"]: dict(dest, stages=dest["stages"][1:])}):
                with patch.dict(self.pack.quest_references, replacements, clear=True):
                    self.assertIsNone(lab.offer(self.pack, issuer, start))
                    lab.attempt(grant.receive, self.pack, start, q, "stale_or_unavailable")
            with patch.dict(dest, script_sha256="0"*64):
                self.assertNotEqual(q.recipient_flag, lab.offer(self.pack, issuer, start).recipient_flag)
                lab.attempt(grant.receive, self.pack, start, q, "stale_or_unavailable")

    def test_bind_source_receipts_by_item_not_hint_or_floor_order(self):
        from tools import stoneage_quest_request_courier_receipt as receipt
        from tools import stoneage_quest_request_courier_effects as effects
        from tools import stoneage_quest_request_courier_issue as issue
        sources = issue.report()
        self.assertFalse(sources["stage_two_add_field"])
        checks = {p["single"][0]: p for p in receipt.report()["profiles"]}
        actions = {p["script_sha256"]: p for p in effects.report()["profiles"]}
        for issuer, dest in self.pairs:
            item, _, _, second = next(r for r in sources["scripts"] if r[1] == issuer["floor"])
            profile = checks[dest["floor"]]
            self.assertEqual(profile["script_sha256"], dest["script_sha256"])
            action = actions[profile["script_sha256"]]
            self.assertEqual(profile["section_4_5_items"], [item, second])
            self.assertEqual(action["section_4_5_items"], [item, second])
            self.assertEqual(action["section_6_field53"], profile["section_6_field53"])
            self.assertEqual(action["gold_literals"], [1000, 2000, 5000])

    def test_wallet_warning_uses_amounts_only_without_importing_a_service_save(self):
        from tools import stoneage_quest_request_gate_guard as gate
        from tools import stoneage_quest_request_ticket_guard as ticket
        self.assertEqual(len({gate.SLOT, ticket.SLOT, lab.KEY}), 3)
        amounts = {r["gold"] for r in ticket.joint._expected() if r["status"] == 1}
        self.assertEqual(amounts, {999600, 999800})
        self.assertEqual(gate.GOLD, 1000000)
        for issuer, dest in self.pairs:
            for gold in (99, 999000, *sorted(amounts), gate.GOLD):
                s = lab.start(issuer, 1, 1, gold)
                q = lab.offer(self.pack, issuer, s)
                missing = max(0, gold-999000)
                self.assertEqual(q.wallet_shortfall, missing)
                self.assertEqual("腾出" in grant.describe(self.pack, q), bool(missing))
                if missing:
                    self.assertIn(str(missing), grant.describe(self.pack, q))
                held = lab.attempt(grant.receive, self.pack, s, q, "received")
                arrived = lab.near(held, dest)
                accepted = lab.attempt(runtime.accept, self.pack, arrived, lab.offer(self.pack, dest, arrived), "accepted")
                self.assertEqual(lab.offer(self.pack, dest, accepted).status, "wallet_cap" if missing else "ready")
                self.assertEqual(accepted.player_state.character.fields["gold"], gold)

    def test_receiver_coordinates_survive_reload_and_another_issuer(self):
        destinations = {2622:(2011,16,16), 2623:(1011,14,20), 2624:(4011,19,16), 2625:(3011,16,16)}
        for issuer, dest in self.pairs:
            fresh = lab.start(issuer, 1, 1, 999600)
            q = lab.offer(self.pack, issuer, fresh)
            where = destinations[issuer["item"]]
            self.assertEqual(q.destination, where)
            message = f"地图 {where[0]}（{where[1]}, {where[2]}）"
            self.assertIn(message, grant.describe(self.pack, q))
            with patch.dict(dest, x=dest["x"] + 1):
                self.assertIn(message, grant.describe(self.pack, q))
                lab.attempt(grant.receive, self.pack, fresh, q, "stale_or_unavailable")
            held = lab.decode(lab.encode(lab.attempt(grant.receive, self.pack, fresh, q, "received")))
            for other, _ in self.pairs:
                moved = lab.near(held, other)
                refusal = lab.offer(self.pack, other, moved)
                self.assertEqual(refusal.status, "already_holds_item")
                self.assertEqual(refusal.held_item, issuer["item"])
                text = grant.describe(self.pack, refusal)
                self.assertIn(message, text)
                self.assertIn("600 石币", text)
                self.assertNotIn("999600", text)
            item = held.player_state.inventory[InventorySlot(0)]
            held.player_state.inventory[InventorySlot(2)] = replace(item, slot=InventorySlot(2))
            self.assertNotIn("地图", grant.describe(self.pack, lab.offer(self.pack, issuer, held)))
            del held.player_state.inventory[InventorySlot(2)]
            held.player_state.inventory[InventorySlot(0)] = replace(item, view=dict(item.view, quantity=2))
            self.assertNotIn("地图", grant.describe(self.pack, lab.offer(self.pack, issuer, held)))

    def test_over_limit_has_specific_read_only_message(self):
        for issuer, dest in self.pairs:
            s = lab.start(issuer, 1, 1, 1000001)
            before = lab.encode(s)
            q = lab.offer(self.pack, issuer, s)
            self.assertTrue(q.wallet_above_cap)
            self.assertIn("超过委托上限", grant.describe(self.pack, q))
            arrived = lab.near(s, dest)
            self.assertIsNone(lab.offer(self.pack, dest, arrived))
            text = runtime.actor_refusal(arrived)
            self.assertIn("石币", text)
            self.assertNotIn("1000001", text)
            self.assertNotIn("级", text)
            self.assertEqual(before, lab.encode(s))
            for changes, reason in (({"gold":None}, "核实石币"), ({"level":30}, "级"),
                                    ({"transmigrations":1}, "转生"), ({"dead":True}, "存活"),
                                    ({"battle_mode":1}, "战斗")):
                character = arrived.player_state.character
                altered = replace(character, fields={**character.fields, **changes})
                test = replace(arrived, player_state=replace(arrived.player_state, character=altered))
                self.assertIn(reason, runtime.actor_refusal(test))
                self.assertIsNone(lab.offer(self.pack, dest, test))

    def test_over_cap_and_old_extra_parcel_stay_intact(self):
        for issuer, dest in self.pairs:
            for gold in (999001, 999999, 1000000):
                s = lab.start(issuer, 1, 9, gold)
                issued = lab.attempt(grant.receive, self.pack, s, lab.offer(self.pack, issuer, s), "received")
                arrived = lab.near(issued, dest)
                q = lab.offer(self.pack, dest, arrived)
                pending = lab.attempt(runtime.accept, self.pack, arrived, q, "accepted")
                lab.attempt(runtime.submit, self.pack, pending, lab.offer(self.pack, dest, pending), "wallet_cap")
                self.assertEqual(pending.player_state, issued.player_state)
                self.assertNotIn(q.flag + ":completed", pending.world_flags)
                old = replace(pending, world_flags=pending.world_flags | {q.flag + ":completed"})
                loaded = lab.decode(lab.encode(old))
                lab.attempt(runtime.submit, self.pack, loaded, lab.offer(self.pack, dest, loaded), "completed")
                for other, _ in self.pairs:
                    front = lab.near(loaded, other)
                    lab.attempt(grant.receive, self.pack, front, lab.offer(self.pack, other, front), "already_holds_item")
                self.assertEqual(lab.encode(old), lab.encode(loaded))

    def test_single_player_consumes_only_one_and_does_not_reward_again(self):
        for _, dest in self.pairs:
            for stage, level in ((4, 9), (5, 10)):
                s = lab.start(dest, 1, level, 100)
                entry = lab.offer(self.pack, dest, s)
                self.assertEqual(entry.stage, stage)
                item = entry.required_item
                view = lab.parcel_fixture(item) if stage == 4 else dict(source_row_sha256=runtime.LATER_ITEM_ROWS[item])
                for i in (14, 2):
                    slot = InventorySlot(i)
                    s.player_state.inventory[slot] = InventoryItem(slot, ItemTemplateId(item), dict(view))
                accepted = lab.attempt(runtime.accept, self.pack, s, lab.offer(self.pack, dest, s), "accepted")
                done = lab.attempt(runtime.submit, self.pack, accepted, lab.offer(self.pack, dest, accepted), "completed")
                self.assertEqual({k.value for k in done.player_state.inventory}, {1, 14})
                self.assertEqual(done.player_state.character.fields["gold"], 1100 if stage == 4 else 2100)
                lab.attempt(runtime.submit, self.pack, done, lab.offer(self.pack, dest, done), "completed")

    def test_pet_number_then_level_in_slot_order_and_keep_both(self):
        for _, dest in self.pairs:
            s = lab.start(dest, 1, 20, 100)
            entry = lab.offer(self.pack, dest, s)
            first, last = PetSlot(0), PetSlot(4)
            target = entry.required_pet
            for number, level, bound, chosen in (
                (target, 2, None, None), (target, 1, RuntimeObjectId(7), None),
                (target, 1, None, 0), (292 if target == 13 else 13, 2, None, 4),
            ):
                # Insert slot 4 first to distinguish slot order from dict order.
                pets = {
                    last: PetActor(last, EnemyVariantId(1), PetTemplateId(target), None, {"level": 1}, ()),
                    first: PetActor(first, EnemyVariantId(2), PetTemplateId(number), bound, {"level": level}, ()),
                }
                trial = replace(s, player_state=replace(s.player_state, pets=pets, default_pet_slot=last))
                pending = lab.attempt(runtime.accept, self.pack, trial, lab.offer(self.pack, dest, trial), "accepted")
                offer = lab.offer(self.pack, dest, pending)
                self.assertEqual(offer.pet_slot, chosen)
                if chosen is None:
                    lab.attempt(runtime.submit, self.pack, pending, offer, "missing_requirement")
                    continue
                done = lab.attempt(runtime.submit, self.pack, pending, offer, "completed")
                self.assertEqual(done.player_state.pets, pets)
                self.assertEqual(done.player_state.default_pet_slot, last)
                self.assertEqual(done.player_state.character.fields["gold"], 5100)
                restored = lab.decode(lab.encode(done))
                lab.attempt(runtime.submit, self.pack, restored, lab.offer(self.pack, dest, restored), "completed")


if __name__ == "__main__":
    unittest.main()
