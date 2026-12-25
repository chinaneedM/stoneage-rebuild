"""Regression boundaries for the public, isolated PC exchange evidence experiment."""
from collections import Counter
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.stoneage_character_npc_exchange_reference import frozen_catalogue
from tools.stoneage_character_npc_world_census import read
from tools.stoneage_exchangeman_condition_model import ExchangeState, ItemState, evaluate_event_expression
from tools.stoneage_exchangeman_mutation_model import item_capacity_projection
from tools.stoneage_local_runtime_core import decode_local_runtime_session, encode_local_runtime_session
from tools.stoneage_quest_exchange_audit import NPC, Case, amounts, audit, bindings
from tools.stoneage_quest_exchange_fixture import (
    CONTRACT, PROFILE, confirm, counts, fixture, pairs, propose, replay, roundtrip, unit,
)
from tools.stoneage_singleplayer_domain import InventorySlot, PlayerState


class ExchangeSources(unittest.TestCase):
    def test_distinct_denominators_and_exact_holds(self):
        summary, review = audit()
        self.assertEqual((summary["scripts"], summary["sections"], summary["unique_matched_sections"]),
                         (295, 1349, 920))
        self.assertEqual(summary["report_sections"], dict(normalized=766, byte_blocks=162, repeated=8,
                                                          aggregate_paths=53, outside_paths=2))
        self.assertEqual(summary["additional_commands"], dict(NotDel=6, Charm=5, CleanFlg=2, DelStone=1))
        self.assertEqual(summary["npc"], dict(direct=307, corrected=6, short_center=13, unindexed=2))
        self.assertEqual(summary["unmatched_catalogue_keys"],
                         [("genout/shop_m.create", 13), ("giiru/event/sink/sink.create", 14)])
        self.assertEqual(len(review), 51)
        self.assertEqual(summary["holds"], dict(missing_detail=21, implicit_or_complex_deletion=7,
                                                 mixed_alternatives=1))
        self.assertEqual(review["poru/boy05", 0], "mixed_alternatives")
        for path, index in (("poru/mary12", 0), ("sainasu/event/nevent02_2", 0),
                            ("sainasu/event/nevent03_1", 2)):
            self.assertEqual(review[path, index], "implicit_or_complex_deletion")
        rows = [v for v in review.values() if isinstance(v, Case)]
        self.assertEqual(len(rows), 22)
        self.assertEqual(len({c.path for c in rows}), 11)
        self.assertEqual(len({s.key for c, s in pairs()}), 12)
        self.assertEqual(Counter(c.report for c, s in pairs()),
                         {"08": 8, "11": 2, "16": 1, "17": 9, "28": 3})

    def test_changed_creates_and_ambiguous_operands_are_rejected(self):
        cat = frozen_catalogue()
        npc = read(NPC)
        row = next(r for r in npc["create_rows"] if r[:2] == ["poru/poru02.create", 15])
        row[4] = "0" * 64
        with self.assertRaisesRegex(ValueError, "corrected exchange"):
            bindings(cat, npc)
        cat["source_creation_references"][0]["original_script_sha"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "reference mismatch"):
            bindings(cat, read(NPC))
        for raw in ("1*0", "0", "2*-1", "2*2*", "2*1,2*1", "2*1,", "EVDEL", "2*1x"):
            self.assertEqual(amounts(raw.split(",")), ())
        self.assertEqual(amounts(["1"], explicit=True), ())
        with patch("tools.stoneage_quest_exchange_audit.REPORTS", {"08": "0" * 40}):
            with self.assertRaisesRegex(ValueError, "changed report Q08"):
                audit()


class ExchangeExperiment(unittest.TestCase):
    def test_all_pairs_and_each_missing_unit(self):
        attempts = 0
        for c, s in pairs():
            with self.subTest(path=c.path, section=c.ordinal, source=s.key):
                self.assertEqual(replay(c, s), "settled")
                visible = {s.key}
                start = fixture(c, s)
                for slot in start.player_state.inventory:
                    inv = start.player_state.inventory.copy()
                    del inv[slot]
                    short = replace(start, player_state=replace(start.player_state, inventory=inv))
                    self.assertIsNone(propose(c, s, short, visible))
                    attempts += 1
                # No initial free slots. Real released slots, not quantity
                # projection alone, must be enough to hold the outputs.
                full = fixture(c, s, fill=True)
                old = counts(full)
                q = propose(c, s, full, visible)
                result, status = confirm(c, s, full, visible, q, confirmed=True)
                self.assertEqual(status, "settled")
                self.assertEqual(counts(full), old)
                expected = old - Counter(dict(c.debit)) + Counter(dict([c.credit]))
                self.assertEqual(counts(roundtrip(result)), expected)
                self.assertEqual(confirm(c, s, full, visible, q, confirmed=False), (full, "cancelled"))
        self.assertEqual(attempts, 126)

    def test_order_of_alternatives_and_remainder(self):
        # Independent oracle for counts around every threshold. Commas
        # separate ordered predicates, not mutually exclusive amount bins.
        order = {1: (11, 12, 13), 2: (9, 8, 10), 3: (7, 6, 5)}
        outputs = {1: (11, 3), 2: (8, 2), 3: (5, 1)}
        hits = Counter()
        for c, s in pairs():
            if "," not in c.condition:
                continue
            thresholds = order[c.ordinal]
            required, grant = outputs[c.ordinal]
            self.assertEqual((c.debit[0][1], c.credit[1]), (required, grant))
            source = c.debit[0][0]
            session = fixture(c, s)
            for n in range(16):
                session.player_state.inventory = {
                    InventorySlot(i): unit(InventorySlot(i), source) for i in range(n)}
                expected = next((i for i, x in enumerate(thresholds, 1) if n >= x), None)
                q = propose(c, s, session, {s.key})
                self.assertEqual(None if q is None else q.branch, expected)
                hits[expected] += 1
                if q is not None:
                    result, why = confirm(c, s, session, {s.key}, q, confirmed=True)
                    self.assertEqual(why, "settled")
                    self.assertEqual(counts(result)[source], n - required)
                    self.assertEqual(counts(result)[c.credit[0]], grant)
        self.assertEqual(hits, {None: 46, 1: 31, 2: 2, 3: 1})

    def test_check_only_items_and_reordered_inputs(self):
        preserved = []
        for c, s in pairs():
            session = fixture(c, s)
            inv = session.player_state.inventory
            session.player_state.inventory = {InventorySlot(14 - i): unit(InventorySlot(14 - i), v.template_id.value)
                                              for i, v in enumerate(inv.values())}
            q = propose(c, s, session, {s.key})
            new, why = confirm(c, s, session, {s.key}, q, confirmed=True)
            self.assertEqual(why, "settled")
            for i in set(dict(c.required)) - set(dict(c.debit)):
                self.assertEqual(counts(new)[i], 1)
                preserved.append(i)
        self.assertCountEqual(preserved, [2414, 2414, 1982])

    def test_untrusted_case_position_state_and_stale_confirmation(self):
        c, s = pairs()[0]
        t = fixture(c, s)
        before = encode_local_runtime_session(t)
        visible = {s.key}
        q = propose(c, s, t, visible)
        self.assertIsNotNone(q)
        for fake in (replace(c, debit=()), replace(c, credit=(2, -1)), replace(c, args=""),
                     replace(c, section_sha="0" * 64)):
            self.assertIsNone(propose(fake, s, t, visible))
        self.assertIsNone(propose(c, replace(s, graphic=0), t, visible))
        self.assertIsNone(propose(c, s, t, set()))
        self.assertIsNone(propose(c, s, replace(t, world_profile="recovered25"), visible))
        self.assertIsNone(propose(c, s, replace(t, contract_id="other"), visible))
        for pos in (replace(t.player_position, x=s.x), replace(t.player_position, x=s.x + 2),
                    replace(t.player_position, floor_id=s.floor + 1)):
            self.assertIsNone(propose(c, s, replace(t, player_position=pos), visible))
        for fields in ({"level": 1}, {"level": 1, "gold": "bad"}, {"level": True, "gold": 0}):
            player = replace(t.player_state, character=PlayerState(fields))
            self.assertIsNone(propose(c, s, replace(t, player_state=player), visible))
        changed = replace(t, world_flags=t.world_flags | {"changed"})
        self.assertIs(confirm(c, s, changed, visible, q, confirmed=True)[0], changed)
        with patch("tools.stoneage_quest_exchange_fixture.unit", side_effect=ValueError("output failed")):
            with self.assertRaisesRegex(ValueError, "output failed"):
                confirm(c, s, t, visible, q, confirmed=True)
        self.assertEqual(encode_local_runtime_session(t), before)

    def test_distinct_npcs_and_file_roundtrip(self):
        c = next(c for c, _ in pairs() if len(c.sites) > 1)
        a, b = c.sites
        first, second = fixture(c, a), fixture(c, b)
        self.assertNotEqual(a.floor, b.floor)
        q = propose(c, a, first, {a.key})
        self.assertIs(confirm(c, b, second, {b.key}, q, confirmed=True)[0], second)
        with TemporaryDirectory() as root:
            path = Path(root) / "fixture.json"
            for site, original in ((a, first), (b, second)):
                current = original
                for step in ("before", "after"):
                    path.write_text(encode_local_runtime_session(current), encoding="utf-8")
                    loaded = decode_local_runtime_session(path.read_text(encoding="utf-8"),
                                                          expected_contract_id=CONTRACT,
                                                          expected_world_profile=PROFILE)
                    self.assertEqual(loaded, current)
                    if step == "before":
                        q = propose(c, site, loaded, {site.key})
                        current, status = confirm(c, site, loaded, {site.key}, q, confirmed=True)
                        self.assertEqual(status, "settled")
                    else:
                        self.assertIsNone(propose(c, site, loaded, {site.key}))

    def test_two_eligible_sections_and_old_quote_after_reload(self):
        # A pair of matching sections does not establish native priority.
        a, site = next((c, s) for c, s in pairs() if c.report == "17" and c.ordinal == 6)
        b = next(c for c, s in pairs() if s == site and c.ordinal == 7)
        start = fixture(a, site)
        for i, n in enumerate([2591, 2591, 2590, 2590], 2):
            start.player_state.inventory[InventorySlot(i)] = unit(InventorySlot(i), n)
        visible = {site.key}
        q = propose(a, site, start, visible)
        self.assertIsNotNone(propose(b, site, start, visible))
        self.assertIs(confirm(b, site, start, visible, q, confirmed=True)[0], start)
        done, why = confirm(a, site, start, visible, q, confirmed=True)
        self.assertEqual(why, "settled")
        loaded = roundtrip(done)
        self.assertIsNotNone(propose(a, site, loaded, visible))
        self.assertIs(confirm(a, site, loaded, visible, q, confirmed=True)[0], loaded)

    def test_counted_pile_is_not_a_free_slot_or_a_carried_unit(self):
        c, s = next((c, s) for c, s in pairs() if c.report == "08" and c.ordinal == 0)
        item = c.required[0][0]
        # Descendant count/projection can pass where the actual inventory
        # would still have only one free slot after deleting one pile.
        model = ExchangeState(items=(ItemState(item, pile=14, carried=False),))
        self.assertEqual(evaluate_event_expression(c.condition, model), 1)
        projected = item_capacity_projection(c.args, mode=0, event_branch_index=1,
                                             carried_item_ids=[item] + [0] * 14)
        self.assertTrue(projected.allowed)
        t = fixture(c, s, fill=True)
        t.player_state.inventory[InventorySlot(0)] = replace(
            unit(InventorySlot(0), item), view={"fixture": CONTRACT, "pile": 14})
        self.assertIsNone(propose(c, s, t, {s.key}))


if __name__ == "__main__":
    unittest.main()
