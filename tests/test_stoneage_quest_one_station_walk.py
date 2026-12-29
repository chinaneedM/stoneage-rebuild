"""Exercise the exact first-task itinerary on synthetic terrain, actors and windows."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_first_counter import combined_pack
from tests.test_stoneage_quest_two_station_walk import WalkFacade
from tools import stoneage_quest_one_station_walk as trial
from tools.stoneage_map_world_desktop import MapWorldDesktop
from tools.stoneage_singleplayer_domain import MapPosition


OUT = {3: [4257, 1071, 1105, 4340], 4: [4303, 1089, 1105, 4340]}
CAVE = [4341, 1109, 1768, 1772, 1776, 1780, 1782]
BACK = [1783, 1781, 1777, 1773, 1769, 1105, 4340]
HOME = {3: [4341, 1109, 1067, 4256], 4: [4341, 1109, 1087, 4302]}


class FirstFacade(WalkFacade):
    def __init__(self, path, registry):
        super().__init__(path, registry)
        refs = set(OUT[3] + OUT[4] + CAVE + BACK + HOME[3] + HOME[4])
        physical = trial.shared.geometry_rows(trial.shared.geometry())
        self.edges.clear()
        for r in physical:
            if r["placement"] in refs:
                self.edges[MapPosition(*r["source"])] = SimpleNamespace(
                    active=True, destination=MapPosition(*r["target"]), time_token=None, ref=r["placement"])

    def new_game(self, i):
        state = super().new_game(i)
        p = MapPosition(3006, 21, 16) if i == 3 else MapPosition(4006, 14, 20)
        self.births[-1] = replace(state, player_position=p)
        return self.births[-1]

    def move_one_cell(self, current, *, destination):
        if current.player_position in (MapPosition(3110, 15, 15), MapPosition(20105, 15, 20)):
            self.departures.append(current)
        return super().move_one_cell(current, destination=destination)


class OneStationWalkTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.pack = combined_pack()
        reg = self.pack.live_gate.registry_provider()
        self.facade = FirstFacade(Path(self.temp.name), reg)
        self.sites = trial.stations()
        for number, site in self.sites.items():
            self.pack.live_gate.additions[site.key] = reg.register_character(
                object_id=f"test-{number}", position=MapPosition(site.floor, site.x, site.y),
                overable=False, provenance="test")
            parts = [dict(number=n, branch=kind, source_line=line, operation_keys=(),
                          condition_keywords=(), literal={}) for n, kind, line in trial.SECTIONS[number]]
            self.pack.exchanges[site.key] = dict(key=site.key, floor=site.floor, x=site.x, y=site.y,
                graphic=site.graphic, role="ExChangeMan", indexed=True, name="synthetic", sections=parts)
        self.pack.draw = lambda canvas, p, rect, size: [s.key for s in self.sites.values() if s.floor == p.floor_id]
        app = self.app = object.__new__(MapWorldDesktop)
        app.facade, app.root, app.npc_visuals = self.facade, object(), self.pack
        app.status, app.canvas, app.size = Mock(), Mock(), (960, 640)
        self.views = []

        def display(root, row):
            self.assertIs(root, app.root)
            win, text = Mock(), Mock()
            text.cget.return_value = "disabled"
            text.get.return_value = trial.shared.reference.exchange_text(row)
            self.views.append((row["floor"], app.pose_key, win))
            return win, text

        def collision(**kw):
            return SimpleNamespace(decision=trial.shared.CollisionDecision(not kw["destination_occupants"]))
        for mock in (patch.object(trial.shared, "resolve_runtime_collision_with_occupancy", collision),
                     patch.object(trial.shared.reference, "show_exchange", display)):
            mock.start()
            self.addCleanup(mock.stop)

    def run_walk(self):
        return trial.verify(self.app, self.facade, self.pack, self.temp)

    def test_two_complete_trips_use_all_six_readbacks_and_same_birth_actor(self):
        report = self.run_walk()
        rows, returns = report.pop("rows"), report.pop("returns")
        self.assertEqual(report, dict(reference_views=12, save_reloads=8, position_substitutions=0,
                                     actor_changes=0, timed_entries=0, requests=0, deliveries=0))
        self.assertEqual([r["station"] for r in rows], [1, 2, 1]*2)
        self.assertEqual([r["stop"] for r in rows], [[3110, 15, 15], [20105, 15, 20], [3110, 15, 15]]*2)
        self.assertEqual([r["stop"] for r in returns], [[3006, 21, 16], [4006, 14, 20]])
        self.assertEqual(self.facade.gates, OUT[3]+CAVE+BACK+HOME[3]+OUT[4]+CAVE+BACK+HOME[4])
        self.assertEqual([(f, p) for f, p, _ in self.views], ([(3110, "e")]*2+[(20105, "e")]*2+[(3110, "e")]*2)*2)
        self.assertTrue(all(win.destroy.call_count == 1 for _, _, win in self.views))
        self.assertEqual(len(self.facade.reads), 8)
        self.assertEqual(len(self.facade.departures), 6)
        for i, home in enumerate((3, 4)):
            for j in range(3):
                self.assertIs(self.facade.departures[3*i+j], self.facade.reads[f"quest-one-station-{home}-{j}"])
            self.assertEqual(self.facade.births[i], self.facade.reads[f"quest-one-station-{home}-3"])
        self.assertEqual(self.facade.store.load(trial.SAVE_KEY), "preserved")

    def test_wrong_village_or_skipped_station_is_refused(self):
        start = self.facade.new_game(3)
        for target in (4, 2, 3, True):
            self.assertRaises(ValueError, trial.approach, self.facade, start, target)
        self.assertFalse(self.facade.gates)

    def test_exact_cave_gate_and_failure_coordinates_are_preserved(self):
        self.facade.edges[MapPosition(20104, 23, 19)].time_token = "M"
        with self.assertRaisesRegex(ValueError, "ordinary") as caught:
            self.run_walk()
        self.assertIn("[20104, 23, 19]", caught.exception.__notes__[0])
        self.assertEqual(self.facade.gates, OUT[3]+CAVE[:-1])
        self.assertEqual(list(self.facade.reads), ["quest-one-station-3-0"])

    def test_wrong_branch_on_second_speaker_does_not_open_any_transaction(self):
        row = self.pack.exchanges[self.sites[2].key]
        row["sections"][3]["branch"] = "REQUEST"
        self.assertRaisesRegex(ValueError, "metadata", self.run_walk)
        self.assertEqual(len(self.views), 2)
        self.assertEqual(list(self.facade.reads), ["quest-one-station-3-0"])

    def test_foreign_workspace_and_existing_return_slot(self):
        other = TemporaryDirectory()
        self.addCleanup(other.cleanup)
        self.assertRaises(ValueError, trial.verify, self.app, self.facade, self.pack, other)
        self.assertFalse(self.facade.births)
        slot = "quest-one-station-3-3"
        self.facade.store.save(slot, "prior")
        self.assertRaisesRegex(ValueError, "already exists", self.run_walk)
        self.assertEqual(self.facade.store.load(slot), "prior")
        self.assertEqual(self.facade.store.load(trial.SAVE_KEY), "preserved")
