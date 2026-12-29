"""Synthetic actors and terrain. Use real moves, event transitions and disposable saves."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_first_counter import combined_pack
from tests.test_stoneage_quest_two_station_walk import WalkFacade
from tools import stoneage_quest_two_journey as trial
from tools import stoneage_quest_two_runtime as runtime
from tools import stoneage_quest_two_station_walk as route
from tools.stoneage_map_world_desktop import MapWorldDesktop
from tools.stoneage_quest_two_joint import interact
from tools.stoneage_singleplayer_domain import InventorySlot, ItemTemplateId, MapPosition


class TwoJourneyTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        pack = self.pack = combined_pack()
        reg = pack.live_gate.registry_provider()
        self.facade = WalkFacade(Path(self.temp.name), reg)
        self.sites = route.stations()
        people = {}
        for number, site in self.sites.items():
            actor = pack.live_gate.additions[site.key] = reg.register_character(
                object_id=f"fixture-{site.floor}", position=MapPosition(site.floor, site.x, site.y),
                overable=False, provenance="synthetic")
            parts = [dict(number=n, branch=b, source_line=i) for n, b, i in route.SECTIONS]
            row = pack.exchanges[site.key] = dict(key=site.key, floor=site.floor, x=site.x, y=site.y,
                graphic=site.graphic, role="ExChangeMan", indexed=True, sections=parts)
            people[number] = runtime.Contact(site, runtime.exchange._row_signature(row, site), actor,
                                              "合成申请", "合成发放", "合成交付", "合成回礼")
        items = {n: MappingProxyType(dict(name=f"合成-{n}", image_alias=image, raw_type=16,
                                         raw_level=0, source_row_sha256=digest))
                 for n, (_, digest, image) in trial._sources().items()}
        self.binding = pack.quest_exchange_transactions.two = runtime.Binding(
            MappingProxyType(people), MappingProxyType(items))
        pack.draw = lambda canvas, p, rect, size: [s.key for s in self.sites.values() if s.floor == p.floor_id]
        app = self.app = object.__new__(MapWorldDesktop)
        app.facade, app.npc_visuals, app.size, app.canvas = self.facade, pack, (960, 640), Mock()
        app.root, app.summary, app.status = object(), Mock(), Mock()
        self.clicked = []
        self.dialogues = []
        for mock in (patch.object(route, "resolve_runtime_collision_with_occupancy",
                                 lambda **kw: SimpleNamespace(decision=route.CollisionDecision(
                                     not kw["destination_occupants"]))),
                     patch("tools.stoneage_quest_two_dialog.show_dialog", self.dialog),
                     patch("tools.stoneage_quest_two_joint.interact", self.click)):
            mock.start()
            self.addCleanup(mock.stop)

    def dialog(self, root, prompt, *, reference, confirm):
        """Replace only Tk widgets. Exercise decline, confirmation and desktop commit."""
        self.dialogues.append(prompt.action)
        win, text = Mock(), Mock()
        text.cget.return_value, text.get.return_value = "disabled", prompt.body
        win.winfo_exists.return_value = False
        buttons = []
        for label, callback in (("关闭", None), ("查看原参数", reference), (prompt.action, confirm)):
            if label:
                button = Mock()
                button.winfo_class.return_value, button.cget.return_value = "TButton", label
                button.winfo_children.return_value = ()
                button.invoke.side_effect = callback
                buttons.append(button)
        win.winfo_children.return_value = buttons
        return win, text

    def click(self, app, pack, at, number, action):
        self.assertIs(app.session, at)
        self.assertIs(app.npc_visuals, pack)
        self.assertFalse(app.dirty)
        self.assertIn(self.sites[number].key, app.npc_visible_keys)
        self.clicked.append((at.hometown_ordinal, number, action, app.pose_key))
        return interact(app, pack, at, number, action)

    def run_trial(self):
        return trial.verify(self.app, self.facade, self.pack, self.temp)

    def test_both_directions_really_depart_with_the_first_save(self):
        result = self.run_trial()
        rows = result.pop("rows")
        self.assertEqual(result, dict(requests=2, deliveries=2, save_reloads=4,
                         position_substitutions=0, timed_entries=0, wallet_changes=0, injected_items=0))
        self.assertEqual(self.clicked, [(1, 22, "接取", "e"), (1, 21, "交付", "q"),
                                        (2, 21, "接取", "q"), (2, 22, "交付", "e")])
        self.assertEqual(self.dialogues, ["接取", "接取", None, "交付", "交付", None] * 2)
        self.assertEqual([(r["birth"], r["station"], r["stop"], r["item"]) for r in rows], [
            (1, 22, [1000, 56, 124], 2415), (1, 21, [2000, 55, 93], 2414),
            (2, 21, [2000, 55, 93], 2414), (2, 22, [1000, 56, 124], 2415)])
        self.assertTrue(all(set(r) == {"birth", "station", "stop", "placements", "steps", "item"}
                            and len(r["steps"]) == 1 + len(r["placements"]) and min(r["steps"]) > 0 for r in rows))
        f = self.facade
        self.assertEqual(f.gates, [4054, 861, 866, 4184, 870, 856])
        self.assertEqual((len(f.births), len(f.departures), len(f.reads)), (2, 2, 4))
        self.assertIs(f.departures[0], f.reads["quest-two-journey-1-22"])
        self.assertIs(f.departures[1], f.reads["quest-two-journey-2-21"])
        for birth in f.births:
            self.assertFalse(birth.world_flags or birth.player_state.inventory)
        for row, phase in zip(rows, ("active", "completed") * 2, strict=True):
            h, n, item = row["birth"], row["station"], row["item"]
            loaded = f.reads[f"quest-two-journey-{h}-{n}"]
            self.assertEqual(loaded.world_flags, frozenset({f"quest:2:{h}:{phase}"}))
            self.assertEqual(loaded.player_state.character.fields["gold"], 10_000_000)
            held, = loaded.player_state.inventory.values()
            self.assertEqual((held.slot.value, held.template_id.value), (0, item))
            self.assertEqual(held.view, dict(self.binding.items[item], quest_two_birth=h, quest_two_station=n))
        self.assertEqual(f.store.load(route.SAVE_KEY), "preserved")

    def test_foreign_store_and_last_slot_occupied_stop_before_the_first_birth(self):
        other = TemporaryDirectory()
        self.addCleanup(other.cleanup)
        with self.assertRaisesRegex(ValueError, "disposable"):
            trial.verify(self.app, self.facade, self.pack, other)
        self.facade.store.save("quest-two-journey-2-22", "occupied")
        with self.assertRaisesRegex(ValueError, "occupied"):
            self.run_trial()
        self.assertFalse(self.facade.births or self.facade.reads)
        self.assertEqual(self.facade.store.load("quest-two-journey-2-22"), "occupied")

    def test_wrong_bound_view_fails_before_first_move(self):
        items = dict(self.binding.items)
        items[2414] = dict(items[2414], raw_level=False)
        self.pack.quest_exchange_transactions.two = replace(self.binding, items=MappingProxyType(items))
        with self.assertRaisesRegex(ValueError, "descriptor"):
            self.run_trial()
        self.assertFalse(self.facade.births)

    def test_no_success_on_wrong_slot_type_quantity_station_flag_or_actor(self):
        active = runtime.transition(self.binding, self.facade.new_game(1), 22, "接取")
        expected = trial.dump(active)
        player = active.player_state
        unit, = player.inventory.values()
        for wrong in (replace(unit, slot=InventorySlot(1)), replace(unit, template_id=ItemTemplateId(2414)),
                      *(replace(unit, view=dict(unit.view, **bad)) for bad in (
                          dict(quest_two_birth=True), dict(quest_two_station=21), dict(quantity=1),
                          dict(raw_level=False), dict(name="其他")))):
            changed = replace(active, player_state=replace(player, inventory={wrong.slot: wrong}))
            with self.assertRaises(ValueError):
                trial._check(changed, self.binding, expected, "active")
        extra = replace(unit, slot=InventorySlot(1))
        two = replace(player, inventory={unit.slot: unit, extra.slot: extra})
        character = replace(player.character, fields=dict(player.character.fields, gold=1_000_000))
        for changed in (replace(active, world_flags=frozenset({"quest:2:2:active"})),
                        replace(active, player_state=two),
                        replace(active, player_state=replace(player, character=character)),
                        replace(active, player_position=MapPosition(1000, 56, 124)),
                        replace(active, player_position=MapPosition(1006, 15.0, 22)),
                        replace(active, world_flags=active.world_flags | {"extra"})):
            with self.assertRaises(ValueError):
                trial._check(changed, self.binding, expected, "active")

    def test_readback_must_be_a_fresh_object_before_crossing(self):
        saved = []
        save = self.facade.save_game

        def remember(key, state):
            saved.append(state)
            save(key, state)

        with patch.object(self.facade, "save_game", remember), \
                patch.object(self.facade, "continue_game", lambda key: saved[-1]), \
                self.assertRaisesRegex(ValueError, "readback"):
            self.run_trial()
        self.assertEqual(self.facade.gates, [4054])
        self.assertEqual(len(saved), 1)

    def test_unexpected_write_is_blocked_and_a_replaced_primary_is_detected(self):
        def attempt(*args):
            self.facade.save_game(route.SAVE_KEY, args[2])

        with patch("tools.stoneage_quest_two_joint.interact", attempt), \
                self.assertRaisesRegex(AssertionError, "unexpected"):
            self.run_trial()
        self.assertEqual(self.facade.store.load(route.SAVE_KEY), "preserved")

        def overwrite(*args):
            self.facade.store.save(route.SAVE_KEY, "changed")
            return self.click(*args)

        with patch("tools.stoneage_quest_two_joint.interact", overwrite), \
                self.assertRaisesRegex(ValueError, "save drift"):
            self.run_trial()
        self.assertFalse(self.facade.reads)
