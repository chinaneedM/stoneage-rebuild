"""Real desktop transactions and temporary saves with synthetic walking and graphics."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_first_counter import combined_pack
from tests.test_stoneage_quest_ticket_walk import FixtureFacade, walk_inside
from tools import stoneage_quest_ticket_handoff_walk as bridge
from tools import stoneage_quest_ticket_walk as trial
from tools.stoneage_map_world_desktop import MapWorldDesktop
from tools.stoneage_quest_ticket_directions import gates
from tools.stoneage_singleplayer_domain import MapPosition, PlayerState


class HandoffWalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = trial.observations()
        cls.physical = trial.geometry_rows(trial.geometry())
        # Independent, directed placement numbers in the pinned public geometry.
        cls.birth = ((4054, 4077), (4184, 4201), (4257, 4275), (4303, 4315))
        cls.crossings = ((4078, 861, 874, 4201), (4200, 873, 851, 4077))
        cls.by_number = {r["placement"]: r for r in cls.physical}
        cls.portals = {(r["source"][0], r["target"][0]): r for route in cls.birth + cls.crossings
                       for n in route for r in [cls.by_number[n]]}

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.facade = FixtureFacade(Path(self.temp.name))
        self.pack = combined_pack()
        self.pack.draw = lambda canvas, pos, rect, size: [r.site.key for r in self.records
                                                        if r.site.floor == pos.floor_id]
        app = self.app = object.__new__(MapWorldDesktop)
        app.root, app.canvas, app.size = object(), Mock(), (960, 640)
        app.facade, app.npc_visuals, app.summary = self.facade, self.pack, Mock()
        messages = []
        app.status = SimpleNamespace(set=messages.append, get=lambda: messages[-1])
        self.moves, self.reads = [], {}
        read = self.facade.continue_game

        def load(slot):
            state = self.reads[slot] = read(slot)
            return state
        self.facade.continue_game = load
        for mock in (patch.object(trial, "observations", return_value=self.records),
                     patch.object(trial, "leg", self.leg), patch.object(trial, "planned_walk", walk_inside)):
            mock.start()
            self.addCleanup(mock.stop)

    def leg(self, facade, state, floor, physical):
        r = self.portals[state.player_position.floor_id, floor]
        self.assertIn(r, physical)
        self.moves.append((state, r["placement"]))
        return replace(state, player_position=MapPosition(*r["target"])), (MapPosition(*r["source"]),)

    def run_walk(self):
        return bridge.verify(self.app, self.facade, self.pack, self.temp)

    def test_all_numeric_directions_match_untimed_public_placements(self):
        for crossing, routes in ((False, self.birth), (True, self.crossings)):
            for home, route in enumerate(routes, 1):
                rows = [self.by_number[n] for n in route]
                self.assertTrue(all(not r["timed"] for r in rows))
                self.assertEqual(gates(home, crossing=crossing), tuple((r["source"], r["target"]) for r in rows))
        for home, crossing in ((0, False), (True, False), (3, True), (4, True), (1, 1)):
            with self.assertRaises(ValueError):
                gates(home, crossing=crossing)

    def test_eight_handoffs_start_from_actual_first_readbacks(self):
        with patch.object(trial, "_settle", wraps=trial._settle) as settle:
            result = self.run_walk()
        self.assertEqual(result, dict(walked_pairs=8, birth_refusals=2, wallet_fixtures=8, bag_fixtures=8,
                        injected_items=26, nine_item_inputs=2, save_reloads=16, duplicate_refusals=16,
                        position_substitutions=0, mid_route_bag_replacements=0, timed_entries=0,
                        natural_acquisitions=0, birth_steps=[[1]*3]*2, crossing_steps=[[1]*5]*8))
        self.assertEqual((len(self.reads), len(self.facade.births), settle.call_count), (16, 2, 16))
        self.assertEqual(self.facade.store.load(trial.SAVE_KEY), "preserved")
        for home, birth in enumerate(self.facade.births, 1):
            moves = [(s, n) for s, n in self.moves if s.hometown_ordinal == home]
            self.assertEqual(tuple(n for _, n in moves), self.birth[home-1] + self.crossings[home-1]*4)
            self.assertTrue(all(s.player_state == birth.player_state for s, _ in moves[:2]))
            self.assertFalse(birth.player_state.inventory)
            self.assertEqual(birth.player_state.character.fields["gold"], 10_000_000)
            for index, count in enumerate((1, 2, 9, 1)):
                key = f"ticket-handoff-{home}-{index}"
                first, final = self.reads[key], self.reads[key+"-second"]
                fixture = settle.call_args_list[8*(home-1) + 2*index].args[4]
                self.assertEqual(fixture.player_position, MapPosition(1000*home+12, 16, 16))
                self.assertEqual(len(fixture.player_state.inventory), count)
                self.assertEqual(fixture.player_state.character.fields, {**birth.player_state.character.fields,
                                                                        "gold": 99})
                path = moves[2+4*index:6+4*index]
                self.assertIs(path[0][0], first)
                self.assertTrue(all(s.player_state == first.player_state for s, _ in path))
                for state, i in ((first, home), (final, 3-home)):
                    self.assertEqual(state.player_position, MapPosition(1000*i+12, 16, 16))
                    self.assertEqual([v.template_id.value for v in state.player_state.inventory.values()], [2520+i])
                    self.assertEqual(state.player_state.character.fields["gold"], 99)

    def test_same_floor_wrong_entry_or_landing_fails(self):
        for alter_entry in (True, False):
            def shifted(*args):
                arrived, path = self.leg(*args)
                pos = path[-1] if alter_entry else arrived.player_position
                shifted_pos = MapPosition(pos.floor_id, pos.x+1, pos.y)
                if alter_entry:
                    return arrived, (shifted_pos,)
                return replace(arrived, player_position=shifted_pos), path
            with patch.object(trial, "leg", shifted), self.assertRaisesRegex(ValueError, "directed ticket gate"):
                self.run_walk()
        self.assertFalse(self.reads)

    def test_no_intermediate_bag_replacement(self):
        def lose(*args):
            state, path = self.leg(*args)
            if state.player_position.floor_id == 100:
                state = replace(state, player_state=replace(state.player_state, inventory={}))
            return state, path
        with patch.object(trial, "leg", lose), self.assertRaisesRegex(ValueError, "leg changed"):
            self.run_walk()
        self.assertEqual(list(self.reads), ["ticket-handoff-1-0"])

    def test_unrelated_change_to_fixture_is_rejected(self):
        prepare = bridge._fixture

        def altered(*args):
            state = prepare(*args)
            fields = {**state.player_state.character.fields, "other": 1}
            return replace(state, player_state=replace(state.player_state, character=PlayerState(fields)))
        with patch.object(bridge, "_fixture", altered), self.assertRaisesRegex(ValueError, "fixture changed"):
            self.run_walk()
        self.assertFalse(self.reads)

    def test_preserve_trial_slots_and_require_disposable_store(self):
        with TemporaryDirectory() as wrong, self.assertRaises(ValueError):
            bridge.verify(self.app, self.facade, self.pack, wrong)
        self.assertRaises(ValueError, bridge.verify, self.app, self.facade, object(), self.temp)
        self.assertEqual(self.facade.births, [])
        old = "ticket-handoff-1-0-second"
        self.facade.store.save(old, "occupied")
        self.assertRaisesRegex(ValueError, "slot already exists", self.run_walk)
        self.assertFalse(self.reads)
        self.assertEqual(self.facade.store.load(old), "occupied")

    def test_second_write_must_preserve_first(self):
        save = self.facade.save_game

        def corrupt(slot, state):
            save(slot, state)
            if slot.endswith("-second"):
                self.facade.store.save(slot.removesuffix("-second"), "changed")
        self.facade.save_game = corrupt
        self.assertRaisesRegex(ValueError, "changed source", self.run_walk)
