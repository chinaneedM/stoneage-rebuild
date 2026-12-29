from dataclasses import FrozenInstanceError
import unittest

from tools import stoneage_quest_courier_approach as approach
from tools import stoneage_quest_courier_doors as doors
from tools import stoneage_quest_courier_grant as grant
from tools import stoneage_quest_courier_reference as reference
from tools import stoneage_quest_request_gate_client_clock as clock
from tools import stoneage_quest_request_gate_client_window as window


def location(row):
    return row["floor"], row["x"], row["y"]


class CourierDoorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.senders, cls.held_senders = grant.source_contract()
        cls.recipients, cls.held_recipients = reference.contract(grant.ROOT / reference.INDEX)
        cls.placements = tuple(approach.placements())
        cls.windows = window.report()

    def test_exact_same_room_pair_from_each_pinned_index(self):
        self.assertEqual(len(doors._ROOMS), 4)
        self.assertEqual({s for s, _, _ in doors._ROOMS}, set(map(location, self.senders.values())))
        self.assertEqual({r for _, r, _ in doors._ROOMS}, set(map(location, self.recipients.values())))
        self.assertEqual(len({d.ref for _, _, d in doors._ROOMS}), 4)
        for sender, recipient, door in doors._ROOMS:
            self.assertNotEqual(sender, recipient)
            for point in (sender, recipient):
                self.assertEqual(point[0], door.target[0])
                self.assertIs(doors.door_for(point), door)
            self.assertIn("室外 M 门 %d (%d,%d)" % door.source, door.hint)
            self.assertIn("室内落点 %d (%d,%d)" % door.target, door.hint)
            self.assertIn("客户端参考时段 701–930", door.hint)
            self.assertIn("单机暂未启用入室", door.hint)
            with self.assertRaises(FrozenInstanceError):
                door.ref = 0

    def test_all_eight_geometry_records_match_client_windows_and_only_m_is_displayed(self):
        by_ref = {row["ref"]: row for row in self.windows["rows"]}
        shown = {d.ref: d for _, _, d in doors._ROOMS}
        self.assertEqual(len(self.placements), 4)
        self.assertFalse(any(self.windows["limits"].values()))
        for _, _, m, a, _ in self.placements:
            for gate, marker, code in ((m, "M", 6), (a, "A", 7)):
                row = by_ref[gate["placement"]]
                self.assertEqual((row["marker"], row["code"]), (marker, code))
                self.assertEqual((tuple(row["source"]), tuple(row["target"])), (gate["source"], gate["target"]))
                self.assertIsNone(doors.door_for(gate["source"]))
                self.assertIsNone(doors.door_for(gate["target"]))
            self.assertNotIn(a["placement"], shown)
            door = shown[m["placement"]]
            self.assertEqual((door.source, door.target), (m["source"], m["target"]))
            row = by_ref[door.ref]
            self.assertEqual(row["accepted_units"], [list(door.units)])
            self.assertEqual(row["seconds"], door.seconds)
            other = by_ref[a["placement"]]
            self.assertEqual(other["accepted_units"], [[0, 300], [931, 1023]])
            self.assertEqual((other["seconds"], other["client_only"]), (2078, 528))

    def test_all_units_and_full_model_day_without_wall_clock(self):
        evidence = clock.report()
        self.assertFalse(any(evidence["limits"].values()))
        day = tuple(clock._time(clock.clock.START + i)[2] for i in range(clock.clock.DAY))
        self.assertEqual(len(day), 5400)
        self.assertEqual([day[i] for i in (3705, 3706, 4918, 4919)], [700, 701, 930, 931])
        for _, _, door in doors._ROOMS:
            lo, hi = door.units
            self.assertEqual((lo, hi, door.seconds, door.period), (701, 930, 1213, len(day)))
            self.assertTrue(all((lo <= u <= hi) == window._model(6, u) for u in range(1024)))
            self.assertEqual(sum(lo <= u <= hi for u in day), door.seconds)

    def test_two_verified_exterior_stops_neighbor_both_m_and_a(self):
        stops = ((1000, 63, 116), (2000, 102, 81), (3000, 104, 66), (4000, 56, 94))
        for stop, (ordinal, _, m, a, _) in zip(stops, self.placements, strict=True):
            def adjacent(gate):
                return max(abs(x-y) for x, y in zip(stop, gate["source"], strict=True)) == 1
            self.assertTrue(adjacent(m))
            self.assertEqual(adjacent(a), ordinal in (2, 4))
            self.assertIsNone(doors.door_for(stop))
            for rows in (self.senders, self.recipients):
                site, = (location(r) for r in rows.values() if r["floor"] == m["target"][0])
                self.assertEqual(doors.door_for(site).source, m["source"])

    def test_held_and_unrelated_indoor_placements_stay_unmapped(self):
        index = reference.read_pinned(grant.ROOT, reference.INDEX)
        held = [location(r) for r in self.held_senders.values()]
        held.extend((r["floor"], *r["quest_source_borncenter"]) for r in index["npc_source_crosswalk"]["rows"]
                    if (r["create_path"], r["ordinal"]) in self.held_recipients)
        self.assertEqual(len(held), 8)
        for point in held:
            self.assertIsNone(doors.door_for(point))
        known = {p for s, r, _ in doors._ROOMS for p in (s, r)}
        for floor, x, y in known:
            for shifted in ((floor, x+1, y), (floor, x, y-1), (floor+1, x, y)):
                if shifted not in known:
                    self.assertIsNone(doors.door_for(shifted))

    def test_exact_exterior_match_uses_both_original_cells_and_no_neighborhood(self):
        for _, _, main, other, _ in self.placements:
            door, kind = doors.door_at(main["source"])
            self.assertEqual(kind, "M")
            self.assertEqual(door.target, main["target"])
            self.assertEqual(doors.door_at(other["source"]), (door, "A"))
            self.assertNotEqual(door.target, other["target"])
            self.assertIsNone(doors.door_at(main["target"]))
            for x in (-1, 0, 1):
                for y in (-1, 0, 1):
                    f, mx, my = main["source"]
                    point = (f, mx+x, my+y)
                    if point not in (main["source"], other["source"]):
                        self.assertIsNone(doors.door_at(point))
        for wrong in (None, [1000, 63, 117], (1000, 63.0, 117), (1000, 63), (4000, True, 93)):
            self.assertIsNone(doors.door_at(wrong))

    def test_no_type_coercion_or_partial_match(self):
        class OtherInt(int):
            pass
        for invalid in (None, (), (1011,), (1011, 14), (1011, 14, 17, 0), [1011, 14, 17],
                        (1011.0, 14, 17), (1011, OtherInt(14), 17), (1011, 14, 17.0),
                        ("1011", 14, 17), (1011, True, 17), (1011, [], 17)):
            self.assertIsNone(doors.door_for(invalid))
