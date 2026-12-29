"""Use synthetic movement and canvas, real exchange handlers and temp files."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_first_counter import combined_pack
from tools import stoneage_quest_ticket_walk as trial
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState, decode_local_runtime_session
from tools.stoneage_map_world_desktop import MapWorldDesktop
from tools.stoneage_map_world_start import player_state
from tools.stoneage_quest_exchange_runtime import CONTRACT
from tools.stoneage_singleplayer_domain import MapPosition


class FixtureFacade:
    save_revision = LocalApplicationFacade.save_revision

    def __init__(self, folder):
        self.store = LocalFilesystemPersistenceStore(folder)
        self.coordinator = SimpleNamespace(persistence=self.store, topology=SimpleNamespace(maps=range(1067)))
        self.births = []
        self.store.save(trial.SAVE_KEY, "preserved")

    def new_game(self, i):
        state = LocalRuntimeSessionState(CONTRACT, "recovered25", i, MapPosition(i*1000+6, 15, 20),
                                         player_state(i, initial_stone=10_000_000))
        self.births.append(state)
        return state

    def save_game(self, slot, state):
        self.store.save(slot, trial.encode(state))

    def continue_game(self, slot):
        return decode_local_runtime_session(self.store.load(slot))

    def read_viewport(self, state, *, radius):
        p = state.player_position
        return SimpleNamespace(request=SimpleNamespace(floor_id=p.floor_id, x1=p.x-radius, y1=p.y-radius,
                                                       x2=p.x+radius, y2=p.y+radius))


def walk_inside(facade, state, *, rect):
    x, y, _, _ = rect
    pos = MapPosition(state.player_position.floor_id, x, y)
    return replace(state, player_position=pos), (pos,), 1, "REACHED_SOURCE_RECT", {}


class TicketWalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = trial.observations()

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.facade = FixtureFacade(Path(self.temp.name))
        self.pack = combined_pack()
        self.pack.draw = self.draw
        app = self.app = object.__new__(MapWorldDesktop)
        app.root, app.canvas, app.size = object(), Mock(), (960, 640)
        app.facade, app.npc_visuals = self.facade, self.pack
        messages = []
        app.status = SimpleNamespace(set=messages.append, get=lambda: messages[-1])
        app.summary = Mock()
        self.visited = []
        for mock in (patch.object(trial, "observations", return_value=self.records),
                     patch.object(trial, "leg", self.cross),
                     patch.object(trial, "planned_walk", walk_inside)):
            mock.start()
            self.addCleanup(mock.stop)

    def draw(self, canvas, position, rect, size):
        self.assertEqual((position.x, position.y, rect), (16, 16, (8, 8, 24, 24)))
        return [r.site.key for r in self.records if r.site.floor == position.floor_id]

    def cross(self, facade, state, target, physical):
        self.assertTrue(physical)
        ids = tuple(v.template_id.value for v in state.player_state.inventory.values())
        self.visited.append((state.hometown_ordinal, target, ids))
        return replace(state, player_position=MapPosition(target, 15, 21)), (state.player_position,)

    def run_trial(self):
        return trial.verify(self.app, self.facade, self.pack, self.temp)

    def test_six_receipts_cross_only_with_the_first_actual_disk_output(self):
        report = self.run_trial()
        self.assertEqual(report, dict(
            rows=[dict(hometown=i, floor=1000*i+12, item=2520+i, steps=[1]*3) for i in range(1, 5)],
            crossings=[dict(hometown=i, target=3-i, via=100, item=2523-i, steps=[1]*5) for i in (1, 2)],
            birth_refusals=4, wallet_fixtures=4, issued=4, exchanged=2, duplicate_refusals=6,
            save_reloads=6, position_substitutions=0, injected_items=0, timed_entries=0, natural_issuances=0))
        self.assertEqual(self.facade.store.load(trial.SAVE_KEY), "preserved")
        self.assertEqual(len(self.facade.births), 4)
        for i, birth in enumerate(self.facade.births, 1):
            self.assertEqual(birth.player_state.character.fields["gold"], 10_000_000)
            self.assertFalse(birth.player_state.inventory)
            steps = [(floor, ids) for home, floor, ids in self.visited if home == i]
            expected = [(i*1000, ()), (i*1000+12, ())]
            if i in (1, 2):
                other = (3-i)*1000
                expected.extend((floor, (2520+i,)) for floor in (i*1000, 100, other, other+12))
            self.assertEqual(steps, expected)
            saved = self.facade.continue_game(f"ticket-walk-{i}-issued")
            self.assertEqual(saved.player_state.character.fields["gold"], 99)
            self.assertEqual([v.template_id.value for v in saved.player_state.inventory.values()], [2520+i])

    def test_release_reports_only_measured_paths_and_explicit_wallet_fixtures(self):
        from copy import deepcopy
        from tools.stoneage_quest_exchange_joint_smoke import ticket_counts
        report = self.run_trial()
        counts = ticket_counts(report)
        self.assertEqual(counts["wallet_fixtures"], 4)
        self.assertNotIn("rows", counts)
        self.assertNotIn("crossings", counts)
        for path, value in ((("rows", 1, "steps", 0), True), (("rows", 3, "steps", 2), 0),
                            (("crossings", 0, "target"), 4), (("crossings", 1, "steps"), [1]*4),
                            (("position_substitutions",), 1), (("injected_items",), False),
                            (("unapproved",), 1), (("rows", 0, "extra"), 2)):
            bad = deepcopy(report)
            obj = bad
            for part in path[:-1]:
                obj = obj[part]
            obj[path[-1]] = value
            with self.assertRaises(ValueError):
                ticket_counts(bad)

    def test_unrelated_workspace_and_wrong_pack_do_not_start_a_character(self):
        with TemporaryDirectory() as other:
            self.assertRaises(ValueError, trial.verify, self.app, self.facade, self.pack, other)
        self.assertRaises(ValueError, trial.verify, self.app, self.facade, self.pack, self.temp.name)
        self.assertRaises(ValueError, trial.verify, self.app, self.facade, object(), self.temp)
        self.assertEqual(self.facade.births, [])

    def test_wrong_stop_or_missing_tag_cannot_issue(self):
        with patch.object(self.pack, "draw", return_value=[]):
            self.assertRaisesRegex(ValueError, "missing live", self.run_trial)
        with patch.object(trial, "planned_walk", lambda f, s, **kw: walk_inside(f, s, rect=(17, 16, 17, 16))):
            self.assertRaisesRegex(ValueError, "walk changed", self.run_trial)
        self.assertIsNone(self.facade.save_revision("ticket-walk-1-issued"))

    def test_dropped_ticket_before_the_next_counter_is_detected(self):
        def lose(facade, state, target, physical):
            after, path = self.cross(facade, state, target, physical)
            if target == 100:
                after = replace(after, player_state=replace(after.player_state, inventory={}))
            return after, path
        with patch.object(trial, "leg", lose):
            self.assertRaisesRegex(ValueError, "walk changed", self.run_trial)
        self.assertIsNotNone(self.facade.save_revision("ticket-walk-1-issued"))
        self.assertIsNone(self.facade.save_revision("ticket-walk-1-exchanged"))

    def test_never_overwrite_an_occupied_trial_slot(self):
        slot = "ticket-walk-1-issued"
        self.facade.store.save(slot, "previous")
        self.assertRaisesRegex(ValueError, "already exists", self.run_trial)
        self.assertEqual(self.facade.store.load(slot), "previous")


if __name__ == "__main__":
    unittest.main()
