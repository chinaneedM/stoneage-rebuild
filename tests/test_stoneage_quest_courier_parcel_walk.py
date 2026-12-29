"""Four independent temporary worlds. No actual NPC art or live interaction."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tests.test_stoneage_quest_courier_room_walk import FixtureFacade
from tools import stoneage_quest_courier_parcel_walk as parcels
from tools import stoneage_quest_request_courier_roundtrip as lab
from tools.stoneage_quest_courier_room_walk import verify_rooms
from tools.stoneage_quest_courier_approach import placements
from tools.stoneage_singleplayer_world import HistoricalMapDefinition, HistoricalWorldTopology, LegacyWarpEdge


class TestWorld(FixtureFacade):
    def new_game(self, i):
        start = super().new_game(i)
        sample = lab.start(next(iter(self.pack.quest_grants.values())), i, 1, 10_000_000)
        return replace(sample, player_position=start.player_position, world_flags=frozenset(),
                       player_state=replace(sample.player_state, inventory={}))


class ParcelWalkTests(TestCase):
    def setUp(self):
        self.workspace = TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.world = TestWorld(Path(self.workspace.name))
        self.pack = self.world.pack = lab.bind_fixture()
        graph = self.world.coordinator.topology
        maps = dict(graph.maps)
        for i, field in enumerate((100, 200)):
            del maps[5000+i]
            maps[field] = HistoricalMapDefinition(field, 800, 800)
        edges = tuple(LegacyWarpEdge(parcels.MapPosition(*r["source"]), parcels.MapPosition(*r["target"]))
                      for r in parcels.geometry_rows(parcels.geometry())
                      if r["placement"] in (852, 848, 870, 866, 1071, 1067, 1089, 1087))
        self.world.coordinator.topology = HistoricalWorldTopology(maps, graph.legacy_warps + edges)
        verify_rooms(self.world, self.workspace)
        self.issued = []

    def issue(self, key, site, session):
        self.assertTrue(parcels.near(session.player_position, site))
        q = lab.grant.quote(self.pack, key, session, {key})
        changed = lab.attempt(lab.grant.receive, self.pack, session, q, "received")
        self.issued.append(changed)
        return changed

    def run_cases(self, issue):
        return parcels.verify_parcels(self.world, self.workspace, self.pack, issue)

    def test_four_real_inventory_transactions_across_synthetic_floors(self):
        result = self.run_cases(self.issue)
        self.assertEqual([r["item"] for r in result["rows"]], [2622, 2623, 2624, 2625])
        self.assertEqual((result["timed_entries"], result["receiver_interactions"], result["deliveries"]),
                         (0, 0, 0))
        self.assertEqual(result["indoor_fixture_origins"], 4)
        self.assertEqual(len(self.issued), 4)
        gates = {i: parcels.MapPosition(*gate["source"]) for i, _, gate, _, _ in placements()}
        for row, issued in zip(result["rows"], self.issued, strict=True):
            arrival = self.world.continue_game(f'carried-{row["hometown"]}-arrival')
            self.assertEqual(arrival.player_state, issued.player_state)
            self.assertFalse(arrival.world_flags)
            self.assertTrue(parcels.near(arrival.player_position, gates[row["target"]]))
            self.assertGreater(row["carried_steps"], 1)
            self.assertEqual(row["save_reloads"], 4)

    def test_refused_issuer_never_walks_or_saves_a_fake_parcel(self):
        with self.assertRaisesRegex(ValueError, "issuer result"):
            self.run_cases(lambda key, site, session: session)
        self.assertFalse(any(key.startswith("carried-") for key in self.world.saves))

    def test_modified_parcel_checkpoint_stops_before_travel(self):
        original = self.world.continue_game
        def lost(key):
            value = original(key)
            if key == "carried-1-issued":
                value = replace(value, player_state=replace(value.player_state, inventory={}))
            return value
        with patch.object(self.world, "continue_game", side_effect=lost), self.assertRaisesRegex(ValueError, "reload"):
            self.run_cases(self.issue)
        self.assertNotIn("carried-1-arrival", self.world.saves)

    def test_exit_never_steps_onto_another_door(self):
        _, _, gate, other, excluded = tuple(placements())[1]
        door = parcels.MapPosition(*gate["source"])
        destination = parcels.egress(self.world.coordinator, door, excluded)
        self.assertTrue(parcels.near(door, destination))
        self.assertNotEqual(destination, parcels.MapPosition(*other["source"]))
        with patch.object(parcels, "collision") as blocked:
            blocked.return_value.allowed = False
            with self.assertRaisesRegex(ValueError, "no verified step"):
                parcels.egress(self.world.coordinator, door, excluded)
