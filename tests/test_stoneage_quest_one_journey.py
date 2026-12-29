"""Synthetic event 1 actions with the ordinary directed planner and real temporary saves."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_first_counter import combined_pack
from tests.test_stoneage_quest_one_station_walk import BACK, CAVE, HOME, OUT, FirstFacade
from tools import stoneage_quest_one_journey as trial
from tools import stoneage_quest_one_station_walk as route
from tools.stoneage_singleplayer_domain import InventoryItem, InventorySlot, ItemTemplateId, MapPosition


def synthetic_stage(binding, state):
    home = state.hometown_ordinal
    bag = [i.template_id.value for i in state.player_state.inventory.values()]
    if not state.world_flags and not bag:
        return "ready"
    if state.world_flags == {f"quest:1:{home}:active"}:
        return "active" if not bag else "carrying" if bag == [2401] else None
    if state.world_flags == {f"quest:1:{home}:completed"} and bag == [2427]:
        return "completed"
    return None


class OneJourneyTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        pack = self.pack = combined_pack()
        registry = pack.live_gate.registry_provider()
        self.facade = FirstFacade(Path(self.temp.name), registry)
        self.sites = route.stations()
        for number, site in self.sites.items():
            pack.live_gate.additions[site.key] = registry.register_character(
                object_id=f"fixture-{number}", position=MapPosition(site.floor, site.x, site.y),
                overable=False, provenance="synthetic")
            parts = [dict(number=n, branch=b, source_line=line) for n, b, line in route.SECTIONS[number]]
            pack.exchanges[site.key] = dict(key=site.key, floor=site.floor, x=site.x, y=site.y,
                graphic=site.graphic, role="ExChangeMan", indexed=True, sections=parts)
        items = {n: dict(name="synthetic", image_alias=n, raw_type=16, raw_level=0, source_row_sha256="a"*64)
                 for n in (2401, 2427)}
        self.binding = pack.quest_exchange_transactions.one = SimpleNamespace(items=items)
        pack.draw = lambda canvas, p, rect, size: [s.key for s in self.sites.values() if s.floor == p.floor_id]
        self.app = SimpleNamespace(facade=self.facade, npc_visuals=pack, size=(960, 640), canvas=Mock())
        self.actions = []

        def collision(**kw):
            return SimpleNamespace(decision=route.shared.CollisionDecision(not kw["destination_occupants"]))

        self.enterContext(patch.object(route.shared, "resolve_runtime_collision_with_occupancy", collision))
        self.enterContext(patch("tools.stoneage_quest_one_runtime.stage", synthetic_stage))
        self.enterContext(patch("tools.stoneage_quest_one_joint.act", self.act))

    def act(self, app, home, phase):
        number, item, before = {"request": (1, None, "ready"), "receive": (2, 2401, "active"),
                                "deliver": (1, 2427, "carrying")}[phase]
        self.assertEqual(synthetic_stage(self.binding, app.session), before)
        self.assertEqual(app.session.hometown_ordinal, home)
        self.assertIn(self.sites[number].key, app.npc_visible_keys)
        self.assertEqual(app.pose_key, "e")
        self.assertTrue(app.ready and not app.dirty)
        self.actions.append((home, phase))
        inventory = {}
        if item:
            k = InventorySlot(0)
            view = dict(self.binding.items[item], quest_one_birth=home, quest_one_station=number)
            inventory[k] = InventoryItem(k, ItemTemplateId(item), view)
        flag = "completed" if phase == "deliver" else "active"
        after = replace(app.session, player_state=replace(app.session.player_state, inventory=inventory),
                        world_flags=frozenset({f"quest:1:{home}:{flag}"}))
        app.session = route.readback(self.facade, f"quest-one-{home}-{phase}", after)
        return app.session

    def verify(self):
        return trial.verify(self.app, self.facade, self.pack, self.temp)

    def test_both_trips_leave_every_station_with_the_actual_loaded_actor(self):
        result = self.verify()
        rows, returns = result.pop("rows"), result.pop("returns")
        self.assertEqual(result, dict(requests=2, receipts=2, deliveries=2, save_reloads=8,
                         position_substitutions=0, timed_entries=0, wallet_changes=0, injected_items=0))
        self.assertEqual([r["station"] for r in rows], [1, 2, 1]*2)
        self.assertEqual([r["stop"] for r in rows], [[3110, 15, 15], [20105, 15, 20], [3110, 15, 15]]*2)
        self.assertEqual([r["items"] for r in rows], [[], [2401], [2427]]*2)
        self.assertEqual([r["stop"] for r in returns], [[3006, 21, 16], [4006, 14, 20]])
        self.assertEqual([r["items"] for r in returns], [[2427], [2427]])
        self.assertTrue(all(len(r["steps"]) == len(r["placements"])+1 and min(r["steps"]) > 0
                            for r in rows + returns))
        f = self.facade
        self.assertEqual(f.gates, OUT[3]+CAVE+BACK+HOME[3]+OUT[4]+CAVE+BACK+HOME[4])
        self.assertEqual((len(f.reads), len(f.departures)), (8, 6))
        self.assertEqual(self.actions, [(h, phase) for h in (3, 4) for phase in ("request", "receive", "deliver")])
        for index, (home, phase) in enumerate(self.actions):
            self.assertIs(f.departures[index], f.reads[f"quest-one-{home}-{phase}"])
        for birth in f.births:
            home = birth.hometown_ordinal
            restored = f.reads[f"quest-one-journey-return-{home}"]
            self.assertEqual(restored.player_position, birth.player_position)
            self.assertEqual(restored.world_flags, {f"quest:1:{home}:completed"})
            self.assertFalse(birth.world_flags or birth.player_state.inventory)
            self.assertEqual(restored.player_state.character.fields["gold"], 10_000_000)
            self.assertEqual(restored.player_state.inventory[InventorySlot(0)].template_id.value, 2427)
        self.assertEqual(f.store.load(route.SAVE_KEY), "preserved")

    def test_existing_final_save_or_foreign_store_prevents_any_trip(self):
        other = TemporaryDirectory()
        self.addCleanup(other.cleanup)
        with self.assertRaisesRegex(ValueError, "disposable"):
            trial.verify(self.app, self.facade, self.pack, other)
        self.facade.store.save("quest-one-journey-return-4", "occupied")
        with self.assertRaisesRegex(ValueError, "occupied"):
            self.verify()
        self.assertFalse(self.facade.births or self.actions)

    def test_equal_copy_cannot_replace_the_readback(self):
        def copy(app, home, phase):
            app.session = replace(self.act(app, home, phase))
            return app.session

        with patch("tools.stoneage_quest_one_joint.act", copy), self.assertRaisesRegex(ValueError, "loaded"):
            self.verify()
        self.assertEqual(self.facade.gates, OUT[3])
        self.assertFalse(self.facade.departures)

    def test_in_memory_echo_cannot_pass_as_a_readback(self):
        saved = []
        write = self.facade.save_game

        def remember(key, state):
            saved.append(state)
            write(key, state)

        with patch.object(self.facade, "save_game", remember), \
                patch.object(self.facade, "continue_game", lambda key: saved[-1]), \
                self.assertRaisesRegex(ValueError, "readback drift"):
            self.verify()
        self.assertFalse(self.facade.departures)

    def test_wrong_save_key_refused_before_a_write(self):
        def wrong(app, home, phase):
            app.facade.save_game(route.SAVE_KEY, app.session)

        with patch("tools.stoneage_quest_one_joint.act", wrong), self.assertRaisesRegex(ValueError, "unexpected"):
            self.verify()
        self.assertEqual(self.facade.store.load(route.SAVE_KEY), "preserved")
        self.assertFalse(self.facade.reads)

    def test_changed_station_metadata_stops_before_receipt(self):
        self.pack.exchanges[self.sites[2].key]["sections"][0]["branch"] = "REQUEST"
        with self.assertRaisesRegex(ValueError, "metadata"):
            self.verify()
        self.assertEqual(self.actions, [(3, "request")])
        self.assertEqual(list(self.facade.reads), ["quest-one-3-request"])

    def test_stage_label_cannot_hide_mismatched_markers_or_wallet(self):
        birth = self.facade.new_game(3)
        k = InventorySlot(0)
        view = dict(self.binding.items[2427], quest_one_birth=3, quest_one_station=1)
        held = InventoryItem(k, ItemTemplateId(2427), view)
        player = replace(birth.player_state, inventory={k: held})
        state = replace(birth, player_state=player, world_flags={"quest:1:3:completed"})
        expected = trial.dump(state)
        for changes in (dict(quest_one_station=True), dict(quest_one_birth=4), dict(quantity=2)):
            wrong = replace(held, view=dict(view, **changes))
            bad = replace(state, player_state=replace(player, inventory={k: wrong}))
            with self.assertRaises(ValueError):
                trial._check(bad, self.binding, "completed", expected)
        poor = replace(player.character, fields=dict(player.character.fields, gold=1_000_000))
        bad = replace(state, player_state=replace(player, character=poor))
        with self.assertRaises(ValueError):
            trial._check(bad, self.binding, "completed", expected)
