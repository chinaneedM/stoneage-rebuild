from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tests.test_stoneage_map_world_entry_audit import topology
from tests.test_stoneage_map_world_regional_replay import Facade, session
from tools.stoneage_map_collision_model import CollisionDecision
from tools.stoneage_map_world_entry_audit import verify_passages
from tools import stoneage_map_world_regional_access as access
from tools.stoneage_singleplayer_domain import MapPosition as P
from tools.stoneage_singleplayer_world import LegacyWarpEdge as Edge
from types import SimpleNamespace as N


class RegionalAccessTests(unittest.TestCase):
    def test_split_landing_then_new_floor_once(self):
        room, first, second, exit_cell = P(11, 0, 0), P(12, 0, 0), P(12, 6, 0), P(11, 1, 0)
        gate, target = P(12, 7, 0), P(13, 0, 0)
        edges = [Edge(exit_cell, second), Edge(second, exit_cell), Edge(gate, target)]
        topo = topology({room, first, second, exit_cell, gate, target}, edges)
        positions = {"room":room, "old":first}
        saved = {k:session(300, p) for k, p in positions.items()}
        with patch("tools.stoneage_runtime_dynamic_occupancy.resolve_runtime_collision_with_occupancy",
                   return_value=N(decision=CollisionDecision(True))):
            result = verify_passages(Facade(saved, topo), Facade(saved, topo), positions,
                                     {(12, 0, 0, 13)}, saved["room"], {11, 12, 13}, [1], {11, 12, 13})
        self.assertEqual(result["newly_verified_floor_ids"], [13])
        self.assertEqual(result["retained_position_count"], 4)
        self.assertEqual(result["batches"][0]["attempts"][0]["origin"], [12, 6, 0])
        self.assertFalse(result["budget_reached"])
        self.assertFalse(result["complete_world_verified"])

    def test_walk_stops_at_adjacent_cell_and_gate_blocks_a_through_path(self):
        cells = [P(12, n, 0) for n in range(6)]
        top = topology(set(cells), [])
        saves = {"start":session(150, cells[0])}
        a, b = Facade(saves, top), Facade(saves, top)
        args = (a, b, {"start":cells[0]}, saves["start"], cells[-1])
        with patch.object(access, "collision", return_value=CollisionDecision(True)):
            blocked = access.approach(*args, {cells[2], cells[-1]}, "blocked")
            self.assertEqual(blocked["status"], "NO_VERIFIED_APPROACH")
            good = access.approach(*args, {cells[-1]}, "approach")
        self.assertEqual(good["actual_commands"], 4)
        self.assertEqual(saves["approach"].player_position, cells[4])
        self.assertNotIn("blocked", saves)
        self.assertTrue(good["independent_disk_reopen_verified"])
        self.assertEqual(saves["approach"].player_state, saves["start"].player_state)

    def test_no_verified_source_is_not_an_approach(self):
        p = P(12, 1, 1)
        a = Facade({}, topology({p}, []))
        row = access.approach(a, a, {}, None, p, {p}, "empty")
        self.assertEqual(row["status"], "NO_VERIFIED_ORIGIN")
        self.assertNotIn("approach_save", row)

    def test_endpoint_geometry_does_not_relocate_a_character(self):
        cells = [P(300, n, 0) for n in range(6)]
        edge = Edge(cells[-1], P(30501, 4, 5))
        top = topology(set(cells), [edge])
        with patch.object(access, "collision", return_value=CollisionDecision(True)):
            row, = access.endpoint_relations(N(topology=top), [[300, 1, 0]])
        self.assertIn([[300, 1, 0], 4], row["probe_distances"])
        self.assertNotIn("arrival", row)
        self.assertNotIn("origin_save", row)

    def test_changed_bus_source_refused(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name in (access.CREATE, access.BUS_FILE):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("changed")
            with self.assertRaisesRegex(ValueError, "bus source identity"):
                access.bus_endpoints(root)

    def test_no_outer_receipt_does_not_use_a_later_save(self):
        chain = dict(alternate_wave=dict(outer_return=dict(return_leg=dict(status="NO_VERIFIED_PAIR"))))
        result = access.verify_access(None, None, chain, None, {}, None)
        self.assertEqual(result["status"], "NO_VERIFIED_OUTER_RETURN")
        self.assertEqual(result["newly_verified_floor_ids"], [])
        self.assertFalse(result["dialogue_dispatched"])

    def test_new_room_supplies_return_to_previously_disconnected_exit(self):
        room, first, second = P(11, 0, 0), P(12, 0, 0), P(12, 6, 0)
        exit_cell, gate, target = P(11, 1, 0), P(12, 7, 0), P(13, 0, 0)
        # The outdoor map has a retained landing, distinct from the cave floors.
        hub = P(15, 0, 0)
        last_exit, back, next_gate, final = P(13, 1, 0), P(15, 9, 0), P(15, 10, 0), P(14, 0, 0)
        edges = [Edge(exit_cell, second), Edge(gate, target), Edge(last_exit, back), Edge(next_gate, final)]
        topo = topology({hub, room, first, second, exit_cell, gate, target, last_exit, back, next_gate, final}, edges)
        positions = {"room":room, "old":first, "hub":hub}
        saved = {k:session(300, p) for k, p in positions.items()}
        with patch("tools.stoneage_runtime_dynamic_occupancy.resolve_runtime_collision_with_occupancy",
                   return_value=N(decision=CollisionDecision(True))):
            result = verify_passages(Facade(saved, topo), Facade(saved, topo), positions,
                                     {(12, 0, 0, 13), (15, 0, 0, 14)}, saved["room"],
                                     {11, 12, 13, 14, 15}, [1], {11, 12, 13})
        self.assertEqual(result["newly_verified_floor_ids"], [13])
        check = result["return_check"]
        self.assertEqual(check["newly_verified_floor_ids"], [14])
        self.assertEqual(check["remaining_candidate_floor_ids"], [])
        self.assertEqual(check["alternate_attempts"][0]["destination"], [15, 9, 0])
        self.assertEqual(check["expansion"]["attempts"][0]["origin"], [15, 9, 0])
        self.assertNotIn("passages", check)

    def test_indexed_point_is_not_a_verified_gate(self):
        from hashlib import sha256
        with TemporaryDirectory() as temp:
            root = Path(temp)
            fn = "poru/wpm_500_470_470"
            (root / "poru").mkdir()
            raw = b"# test\n{\nfloorid=1000\nborncenter=71, 48,1,1\n}\n"
            (root / "site").write_bytes(raw)
            (root / fn).write_bytes(b"test")
            h = sha256(b"test").hexdigest()
            row = dict(floor_id=1000, source_borncenter_numbers=[71, 48, 1, 1], source_create_path="site",
                       original_source_script_path=fn, source_create_brace_ordinal=0,
                       source_create_sha256=sha256(raw).hexdigest(), original_source_script_sha256=h)
            seg = dict(script_path=fn, source_warp_coordinate_triples=[[500,274,369]],
                       source_item_numbers_by_operation={"condition_ITEM":[2414]},
                       source_condition_keywords={"ITEM":1, "LV":1}, original_file_sha256=h)
            with patch.object(access, "pinned_json", return_value={
                    "source_create_references":[row],"source_control_segments":[seg]}):
                point = access.village_site(root)
                self.assertTrue(point["placement_verified"])
                self.assertNotIn("source_verified", point)
                row["source_create_brace_ordinal"] = 1
                self.assertFalse(access.village_site(root)["placement_verified"])
                (root / fn).write_bytes(b"altered")
                with self.assertRaisesRegex(ValueError, "file identity"):
                    access.village_site(root)

    def test_floor40_approaches_keep_origin_scopes_and_hold_event_overlap(self):
        sites = [P(f, x, y) for f, x, y, *_ in access.FLOOR40_SITES]
        ordinary = {"a": P(31401, 90, 27), "duplicate": P(31401, 90, 27),
                    "wrong_scope": P(31301, 9, 103)}
        regional = {"ref": P(31301, 8, 103), "wrong_scope": P(31501, 33, 2)}
        facade = N(coordinator=N(topology=N(is_valid_position=lambda p: True,
                                               active_warp_at=lambda p: None)),
                   continue_game=lambda key: key)
        with patch.object(access, "floor40_source_receipt", return_value=access.FLOOR40_SHA), \
             patch.object(access, "approach", return_value={"status": "NO_VERIFIED_APPROACH"}) as walk:
            row = access.verify_floor40_approaches(facade, None, ordinary, regional, "paid", None, set())
        self.assertEqual([x["status"] for x in row["sites"]], [
            "NO_VERIFIED_APPROACH", "NO_VERIFIED_ORIGIN", "NO_VERIFIED_APPROACH", "HELD_EVENT_OVERLAP"])
        self.assertEqual(walk.call_count, 2)
        first, second = [c.args for c in walk.call_args_list]
        self.assertEqual(first[2], {"a": ordinary["a"]})
        self.assertEqual(first[3], "a")
        self.assertEqual(second[2], {"ref": regional["ref"]})
        self.assertEqual(second[3], "paid")
        self.assertEqual(first[5], set(sites))
        self.assertEqual(row["newly_verified_floor_ids"], [])
        self.assertFalse(row["floor40_entry_verified"])
        self.assertFalse(row["native_return_verified"])

    def test_floor40_rejects_activated_source(self):
        facade = N(coordinator=N(topology=N(is_valid_position=lambda p: True,
                                               active_warp_at=lambda p: object())))
        with patch.object(access, "floor40_source_receipt", return_value=access.FLOOR40_SHA), \
             patch.object(access, "approach") as walk:
            with self.assertRaisesRegex(ValueError, "no longer quarantined"):
                access.verify_floor40_approaches(facade, None, {}, {}, None, None, set())
        walk.assert_not_called()
