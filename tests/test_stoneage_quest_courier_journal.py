"""Journal checks on the same synthetic actors used for the courier codec tests."""
from copy import copy
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_courier_journal as journal
from tools import stoneage_quest_courier_runtime as runtime
from tools import stoneage_quest_request_courier_roundtrip as lab
from tools.stoneage_singleplayer_domain import (
    EnemyVariantId, InventoryItem, InventorySlot, ItemTemplateId, MapPosition,
    PetActor, PetSlot, PetTemplateId, PlayerState, RuntimeObjectId,
)


def character(session, **fields):
    player = session.player_state
    updated = PlayerState({**player.character.fields, **fields})
    return replace(session, player_state=replace(player, character=updated))


class CourierJournal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack = lab.bind_fixture()
        cls.routes = lab.routes(cls.pack)
        cls.sender, cls.recipient = cls.routes[0]

    def start(self, level=1, gold=100):
        return lab.start(self.sender, 1, level, gold)

    def accept(self, session, recipient):
        session = lab.near(session, recipient)
        return lab.attempt(runtime.accept, self.pack, session,
                           lab.offer(self.pack, recipient, session), "accepted")

    def test_twelve_stages_use_the_source_join_and_stable_order(self):
        before = journal.entries(self.pack, self.start())
        self.assertIsInstance(before, tuple)
        self.assertEqual(len(before), 12)
        self.assertEqual([v.stage for v in before], [4, 5, 6] * 4)
        self.assertEqual([v.bounds for v in before], [(1, 9), (10, 19), (20, 29)] * 4)
        self.assertEqual([v.reward for v in before], [1000, 2000, 5000] * 4)
        self.assertEqual([v.sender for v in before[::3]],
                         [(1011, 14, 17), (2011, 15, 16), (3011, 14, 16), (4011, 17, 19)])
        self.assertEqual([v.recipient for v in before[::3]],
                         [(2011, 16, 16), (1011, 14, 20), (4011, 19, 16), (3011, 16, 16)])
        for i, (_, receiver) in enumerate(self.routes):
            first, second, pet = before[3*i:3*i+3]
            self.assertIsNone(second.sender)
            self.assertIsNone(pet.sender)
            self.assertEqual((second.recipient, pet.recipient), (first.recipient, first.recipient))
            for entry, stage in zip((first, second), receiver["stages"][:2], strict=True):
                self.assertIn(str(stage["source_required_ITEM"]), entry.requirement)
            self.assertIn("不消耗", pet.requirement)
            self.assertNotIn("fixture-", repr((first, second, pet)))
        for name in ("quest_grants", "quest_references"):
            source = getattr(self.pack, name)
            with patch.object(self.pack, name, dict(reversed(list(source.items())))):
                self.assertEqual(journal.entries(self.pack, self.start()), before)

    def test_no_visibility_lookup_quote_position_change_or_write(self):
        state = replace(self.start(), player_position=MapPosition(987, 0, 0))
        before = lab.encode(state)
        with TemporaryDirectory() as folder:
            lab.Store(folder).save(lab.KEY, before)
            loaded = lab.reopen(Path(folder))
            with patch.object(self.pack, "source_present", side_effect=AssertionError), \
                    patch.object(runtime, "eligible", side_effect=AssertionError), \
                    patch.object(runtime, "quote", side_effect=AssertionError), \
                    patch.object(runtime, "revision", side_effect=AssertionError), \
                    patch.object(lab.grant, "quote", side_effect=AssertionError), \
                    patch.object(lab.Store, "save", side_effect=AssertionError), \
                    patch.object(lab.Store, "load", side_effect=AssertionError):
                rows = journal.entries(self.pack, loaded)
                self.assertEqual(rows, journal.entries(self.pack, state))
                with self.assertRaises(FrozenInstanceError):
                    rows[0].reward = 7
                self.assertFalse(hasattr(rows[0], "revision"))
            self.assertEqual(lab.Store(folder).load(lab.KEY), before)
            self.assertEqual(lab.encode(loaded), before)
            self.assertEqual(lab.encode(state), before)

    def test_refuse_unbound_duplicate_drifted_or_replaced_sources(self):
        state = self.start()
        self.assertEqual(journal.entries(None, state), ())
        self.assertEqual(journal.entries(self.pack, None), ())
        self.assertEqual(journal.entries(copy(self.pack), state), ())
        self.assertEqual(journal.entries(self.pack, replace(state, world_profile="other")), ())
        for field, value in (("quest_runtime_enabled", False), ("live_gate", object()),
                             ("quest_grants", {}), ("quest_references", {}), ("_courier_binding", None)):
            with patch.object(self.pack, field, value):
                self.assertEqual(journal.entries(self.pack, state), ())
        for name in ("quest_grants", "quest_references"):
            rows = getattr(self.pack, name)
            key, row = next(iter(rows.items()))
            changed = dict(rows)
            changed[(key[0], float(key[1]))] = changed.pop(key)
            with patch.object(self.pack, name, changed):
                self.assertEqual(journal.entries(self.pack, state), ())
            for additions in ({("duplicate", 1): row}, {key: dict(row, floor=float(row["floor"]))},
                              {key: dict(row, script_sha256="0"*64)}, {key: dict(row, x=row["x"]+1)}):
                with patch.dict(rows, additions):
                    self.assertEqual(journal.entries(self.pack, state), ())
        with patch.dict(self.recipient["stages"][0], AddGold_literal=1001):
            self.assertEqual(journal.entries(self.pack, state), ())
        with patch.dict(self.sender["item_view"], quantity=2):
            self.assertEqual(journal.entries(self.pack, state), ())
        self.assertEqual(len(journal.entries(self.pack, state)), 12)

    def test_four_actual_local_grants_acceptance_settlement_and_codec(self):
        for number, (sender, recipient) in enumerate(self.routes):
            index = number * 3
            start = lab.near(self.start(), sender)
            issued = lab.attempt(lab.grant.receive, self.pack, start,
                                 lab.offer(self.pack, sender, start), "received")
            prior = journal.entries(self.pack, issued)
            self.assertEqual(prior[index].status, "未接取")
            self.assertIn("接取", prior[index].guidance)
            self.assertIn("其他委托物品", prior[(index+3) % 12].guidance)
            pending = self.accept(lab.decode(lab.encode(issued)), recipient)
            entry = journal.entries(self.pack, pending)[index]
            self.assertTrue(entry.accepted and not entry.completed)
            self.assertEqual(entry.status, "待交付")
            done = lab.attempt(runtime.submit, self.pack, pending,
                               lab.offer(self.pack, recipient, pending), "completed")
            completed = journal.entries(self.pack, lab.decode(lab.encode(done)))[index]
            self.assertTrue(completed.accepted and completed.completed)
            self.assertEqual(completed.status, "已完成")
            self.assertEqual(entry.status, "待交付")
            older = journal.entries(self.pack, character(done, level=10, gold=10_000_000))[index]
            self.assertEqual(older.status, "已完成")
            self.assertFalse(older.focus)

    def test_prior_acceptance_carried_parcel_and_inconsistent_flags(self):
        pending = self.accept(self.start(), self.recipient)
        self.assertEqual(journal.entries(self.pack, pending)[0].status, "缺少物品")
        old = journal.entries(self.pack, character(pending, level=10))
        self.assertTrue(old[0].accepted and old[0].focus and not old[0].completed)
        self.assertEqual(old[0].status, "等级不符")
        self.assertEqual(sum(row.focus for row in old), 5)
        start = self.start()
        issued = lab.attempt(lab.grant.receive, self.pack, start,
                             lab.offer(self.pack, self.sender, start), "received")
        carried = journal.entries(self.pack, character(issued, level=30))[0]
        self.assertTrue(carried.focus and not carried.accepted)
        flag = lab.offer(self.pack, self.recipient, pending).flag
        damaged = replace(start, world_flags=frozenset({flag + ":completed", "other:accepted"}))
        invalid = journal.entries(self.pack, damaged)[0]
        self.assertEqual(invalid.status, "记录异常")
        self.assertFalse(invalid.completed or invalid.accepted)

    def test_second_stage_valid_unit_and_invalid_first_slot(self):
        for i, (_, recipient) in enumerate(self.routes):
            index = 3*i + 1
            pending = self.accept(self.start(10), recipient)
            missing = journal.entries(self.pack, pending)[index]
            self.assertEqual(missing.status, "缺少物品")
            self.assertIn("尚未验证", missing.guidance)
            item = recipient["stages"][1]["source_required_ITEM"]
            unit = {"source_row_sha256": runtime.LATER_ITEM_ROWS[item]}
            slot = InventorySlot(12)
            pending.player_state.inventory[slot] = InventoryItem(slot, ItemTemplateId(item), unit)
            self.assertEqual(journal.entries(self.pack, pending)[index].status, "待交付")
            first = InventorySlot(0)
            pending.player_state.inventory[first] = InventoryItem(first, ItemTemplateId(item), dict(unit, quantity=2))
            self.assertEqual(journal.entries(self.pack, pending)[index].status, "物品异常")
            self.assertEqual(lab.offer(self.pack, recipient, pending).status, "invalid_item")

    def test_pet_rule_checks_the_first_matching_slot_and_keeps_binding(self):
        for i, (_, recipient) in enumerate(self.routes):
            pending = self.accept(self.start(29), recipient)
            target = lab.offer(self.pack, recipient, pending).required_pet
            first, last = PetSlot(0), PetSlot(4)
            pet = PetActor(last, EnemyVariantId(1), PetTemplateId(target), None, {"level": 1}, ())
            for level, binding, ready in ((2, None, False), (1, RuntimeObjectId(8), False), (1, None, True)):
                head = replace(pet, slot=first, runtime_object_id=binding, state={"level": level})
                player = replace(pending.player_state, pets={last: pet, first: head}, default_pet_slot=last)
                state = replace(pending, player_state=player)
                row = journal.entries(self.pack, state)[i*3+2]
                self.assertIn(str(target), row.requirement)
                self.assertEqual(row.status, "待交付" if ready else "缺少宠物")
                self.assertEqual(lab.offer(self.pack, recipient, state).status == "ready", ready)
                self.assertIs(player.pets[first], head)
                self.assertEqual(player.default_pet_slot, last)

    def test_actor_wallet_cap_and_no_reward_before_confirmation(self):
        start = self.start()
        issued = lab.attempt(lab.grant.receive, self.pack, start, lab.offer(self.pack, self.sender, start), "received")
        pending = self.accept(issued, self.recipient)
        for fields, label in ((dict(gold=999000), "待交付"), (dict(gold=999001), "石币空间不足"),
                              (dict(gold=10_000_000), "石币超限"), (dict(gold=-1), "石币异常"),
                              (dict(level=True), "角色异常"), (dict(transmigrations=1), "已转生"),
                              (dict(dead=True), "暂时无法办理"), (dict(battle_mode=1), "暂时无法办理")):
            state = character(pending, **fields)
            row = journal.entries(self.pack, state)[0]
            self.assertEqual(row.status, label)
            self.assertTrue(row.accepted and not row.completed)
            self.assertNotIn("10000000", row.guidance)
            if label == "石币空间不足":
                self.assertIn("腾出 1 石币", row.guidance)
        self.assertEqual(pending.player_state.character.fields["gold"], 100)

    def test_level_boundaries_invalid_slot_and_full_bag(self):
        for level, expected in ((1, 4), (9, 4), (10, 5), (19, 5), (20, 6), (29, 6), (30, None)):
            rows = journal.entries(self.pack, self.start(level))
            self.assertEqual([v.stage for v in rows if v.focus], [expected] * 4 if expected else [])
        state = self.start()
        for i in range(15):
            slot = InventorySlot(i)
            state.player_state.inventory[slot] = InventoryItem(slot, ItemTemplateId(1), {})
        self.assertIn("背包已满", journal.entries(self.pack, state)[0].guidance)
        state.player_state.inventory[InventorySlot(1)] = state.player_state.inventory[InventorySlot(0)]
        self.assertEqual(journal.entries(self.pack, state), ())
