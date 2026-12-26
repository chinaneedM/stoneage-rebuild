import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_handler as handler


class HandlerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = handler.report()
        cls.index = {r["ref"]: r for r in cls.doc["rows"]}

    def test_measurement_stops_at_request(self):
        self.assertEqual([self.doc["trials"], self.doc["map_count"], len(self.index)], [920, 23, 46])
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual([sum(r["category"] == c for r in self.index.values()) for c in (3, 6, 7)], [42, 2, 2])
        self.assertEqual({r["target"][0] for r in self.index.values()}, set(handler.MAPS))
        self.assertEqual({r["source"][0] for r in self.index.values()}, {3000, 4000})

    def test_absent_target_can_still_return_one(self):
        for row in self.index.values():
            self.assertEqual(row["present"], [1, 1, 1, None])
            self.assertEqual(row["absent"], [0, -1, 0, 1])
        self.assertEqual(self.doc["columns"][-1], "event_return")

    def test_static_obstacle_is_independent(self):
        self.assertEqual([r["ref"] for r in self.index.values() if not r["terrain_free"]], [1086])
        self.assertEqual(self.index[1086]["target"], [200, 587, 318])
        self.assertIsNone(self.index[1086]["opposite"])
        self.assertEqual(self.index[1086]["present"][2], 1)

    def test_five_exact_reverse_triggers_do_not_prove_immediate_return(self):
        self.assertEqual({k: r["opposite"] for k, r in self.index.items() if r["opposite"]},
                         {4256: 4257, 4270: 4271, 4302: 4303, 4304: 4305, 4309: 4310})
        self.assertEqual(self.index[4270]["target"], [3014, 16, 21])
        self.assertEqual(self.index[4309]["target"], [4014, 16, 21])
        for key in (4267, 4306):
            self.assertIsNone(self.index[key]["opposite"])

    def test_all_four_phases_checked_per_village(self):
        self.assertEqual(self.doc["known_clock_reads"], 0)
        self.assertEqual(self.doc["phases"], [2, 2, 3, 3, 0, 0, 1, 1, 2, 2])
        self.assertEqual(self.doc["offsets"], [0, 1068, 1069, 1596, 1597, 3705, 3706, 4918, 4919, 5399])

    def test_tile_reads_agree_with_all_six_independent_physical_checks(self):
        from tools import stoneage_quest_request_gate_terrain as terrain
        data = terrain.report()
        self.assertEqual(data["map_sha256"], handler.MAPS[200][-1])
        self.assertEqual(data["dimensions"], list(handler.MAPS[200][1:3]))
        self.assertEqual([r["ref"] for r in data["cells"]], list(range(1081, 1087)))
        for cell in data["cells"]:
            route = self.index[cell["ref"]]
            self.assertEqual(route["target"], cell["destination"])
            self.assertEqual(route["present"][0], cell["valid"])
            self.assertIs(route["terrain_free"], bool(cell["ordinary"]))

    def test_listener_floors_are_independent_from_matched_requests(self):
        from tools import stoneage_quest_request_gate_listener as listener
        data = listener.report()
        rooms = {r["target"][0] for r in self.index.values() if r["category"] == 7}
        self.assertEqual(rooms, {3014, 4014})
        self.assertEqual(rooms, {row[0] for row in data["rows"]})
        self.assertIsNone(data["selected"])
        self.assertFalse(any(data["limits"].values()))
        self.assertFalse(self.doc["limits"]["room_open"])

    def test_reject_trace_or_floor_drift(self):
        for change in ("offset", "missing", "unexpected"):
            rows = handler._expected(handler.chart._sources())
            if change == "offset":
                rows[0][2].pop()
            elif change == "missing":
                rows[-1][2][9][1][3] = 0
            else:
                rows[1][2][3][0][3] = 1
            with patch.object(handler, "_measure", return_value=rows), self.assertRaises(ValueError):
                handler.report("unused")
        with patch.dict(handler.MAPS, {3014: ("wrong", 30, 30, "missing")}), self.assertRaises(ValueError):
            handler.report()


if __name__ == "__main__":
    unittest.main()
