"""Synthetic terrain and note viewer, with the public topology and real temporary saves."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_station_access import World, topology
from tests.test_stoneage_quest_ticket_walk import FixtureFacade
from tools import stoneage_quest_regional_shop_walk as regional
from tools import stoneage_quest_village_message_walk as village
from tools.stoneage_map_collision_model import CollisionDecision
from tools.stoneage_singleplayer_domain import MapPosition


class VillageFacade(FixtureFacade):
    # Every command must move exactly one cell and trigger any active portal.
    move_one_cell = World.move_one_cell

    def __init__(self, root, graph):
        super().__init__(root)
        self.coordinator.topology = graph
        self.commands = []

    def new_game(self, i):
        start = super().new_game(i)
        xy = ((15, 22), (20, 16), (21, 16), (14, 20))[i-1]
        self.births[-1] = replace(start, player_position=MapPosition(i*1000+6, *xy))
        return self.births[-1]


class VillageMessageWalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = topology()
        cls.physical, _ = village.plan_routes(cls.graph)

    def setUp(self):
        self.workspace = TemporaryDirectory()
        root = Path(self.enterContext(self.workspace))
        self.facade = VillageFacade(root, self.graph)
        actors = {key: dict(floor=f, x=x, y=y) for _, key, _, (f, x, y), _, _ in village.VISITS}
        self.notes = {key: object() for key in actors}
        self.pack = SimpleNamespace(exchanges=actors, source_present=actors.__contains__,
                                    quest_exchange_transactions=SimpleNamespace(village_notes=self.notes))
        self.pack.draw = lambda canvas, pos, *_: [key for key, row in actors.items()
                                                 if row["floor"] == pos.floor_id]
        self.app = SimpleNamespace(facade=self.facade, npc_visuals=self.pack, size=(960, 640), canvas=Mock())
        self.routes = self.enterContext(patch.object(village, "plan_routes", return_value=(self.physical, None)))
        self.inspect = self.enterContext(patch.object(village.joint, "inspect_village_note", create=True))
        self.enterContext(patch.object(regional, "collision", new=lambda c, p, q: CollisionDecision(True)))

    def verify(self):
        return village.verify(self.app, self.facade, self.pack, self.workspace)

    def test_five_walks_and_ten_frames_with_distinct_reloaded_sessions(self):
        with patch.object(self.facade, "save_game", wraps=self.facade.save_game) as saves:
            report = self.verify()
        self.assertEqual((report["views"], report["reloads"], report["sites"], report["births"]), (10, 5, 5, 4))
        self.assertEqual([b.hometown_ordinal for b in self.facade.births], [1, 1, 2, 3, 4])
        self.assertEqual(self.inspect.call_count, 10)
        self.assertEqual(self.app.canvas.tag_bind.call_count, 10)
        self.assertEqual(len({c.args[0] for c in saves.call_args_list}), 5)
        self.assertEqual(self.facade.store.load(village.SAVE_KEY), "preserved")
        self.assertEqual([r["stop"] for r in report["rows"]], [
            [1000, 72, 49], [1003, 19, 16], [2003, 11, 13], [3003, 16, 20], [4003, 14, 16]])
        expected = [(1006, 10, 20), (1006, 10, 20), (1000, 69, 72), (2006, 20, 21),
                    (2000, 75, 57), (3006, 20, 21), (3000, 77, 91), (4006, 10, 20), (4000, 99, 72)]
        portals = {MapPosition(*r["source"]) for r in self.physical}
        self.assertEqual([p for p in self.facade.commands if p in portals], [MapPosition(*p) for p in expected])
        centers = {MapPosition(*r["site"]) for r in report["rows"]} | {MapPosition(1000, 71, 48)}
        self.assertFalse(centers.intersection(self.facade.commands))
        offset = 0
        for i, row in enumerate(report["rows"]):
            for n, gate, landing in zip(row["arrival_steps"], row["gates"], row["landings"], strict=True):
                offset += n
                self.assertEqual(self.facade.commands[offset-1], MapPosition(*gate))
                self.assertEqual(self.graph.active_warp_at(MapPosition(*gate)).destination, MapPosition(*landing))
            offset += row["steps"]
            before, after = [call.args for call in self.inspect.call_args_list[2*i:2*i+2]]
            self.assertEqual(before[3], after[3])
            self.assertEqual(before[2].player_position, self.facade.commands[offset-1])
            self.assertIsNot(before[2], after[2])
            self.assertEqual(village.encode(before[2]), village.encode(after[2]))
            self.assertEqual(row["step_counts_match"], (*row["arrival_steps"], row["steps"]) == village.VISITS[i][-1])
        self.assertEqual(offset, len(self.facade.commands))

    def test_requires_own_store_and_all_five_exact_bindings(self):
        with TemporaryDirectory() as other, self.assertRaises(ValueError):
            village.verify(self.app, self.facade, self.pack, other)
        self.notes[(village.NEWBIE, 0)] = self.notes.pop((village.NEWBIE, 4))
        with self.assertRaises(ValueError):
            self.verify()
        self.assertFalse(self.facade.births)

    def test_wrong_birth_changed_landing_or_timed_source_stops_before_walking(self):
        wrong = self.facade.new_game(2)
        with patch.object(self.facade, "new_game", return_value=wrong), self.assertRaises(ValueError):
            self.verify()
        source = MapPosition(1006, 10, 20)
        edges = tuple(replace(e, destination=MapPosition(1000, 98, 45)) if e.source == source else e
                      for e in self.graph.legacy_warps)
        changed = replace(self.graph, legacy_warps=edges)
        with patch.object(self.facade.coordinator, "topology", changed), self.assertRaises(ValueError):
            self.verify()
        self.routes.return_value = ([*self.physical, dict(source=(1006, 10, 20), timed=True)], None)
        with self.assertRaises(ValueError):
            self.verify()
        self.assertFalse(self.facade.commands)
        self.inspect.assert_not_called()

    def test_slot_already_present_cannot_be_overwritten(self):
        self.facade.store.save("village-note-1-0", "keep")
        with self.assertRaises(ValueError):
            self.verify()
        self.assertEqual(self.facade.store.load("village-note-1-0"), "keep")

    def test_changed_readback_or_missing_actor_cannot_supply_second_view(self):
        load = self.facade.continue_game
        with patch.object(self.facade, "continue_game", side_effect=lambda k: replace(load(k), hometown_ordinal=3)), \
                self.assertRaises(ValueError):
            self.verify()
        self.inspect.assert_called_once()

    def test_actor_must_be_present_at_each_visit(self):
        self.pack.source_present = Mock(side_effect=[True, False])
        with self.assertRaises(ValueError):
            self.verify()
        self.inspect.assert_called_once()

    def test_mutated_session_or_primary_slot_rejected(self):
        self.inspect.side_effect = lambda app, *_: setattr(app, "dirty", True)
        with self.assertRaises(ValueError):
            self.verify()
        self.assertIsNone(self.facade.save_revision("village-note-1-0"))
        self.inspect.side_effect = lambda *_: self.facade.store.save(village.SAVE_KEY, "unexpected")
        with self.assertRaisesRegex(ValueError, "save drift"):
            self.verify()
