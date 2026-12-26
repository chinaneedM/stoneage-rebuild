import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_field_return as field


class FieldReturnTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = field.report()
        cls.steps = {(r["ref"], r["neighbor"]): r for r in cls.doc["steps"]}

    def test_exhaustive_neighbor_set(self):
        self.assertEqual(len(self.steps), 34)
        self.assertEqual(len({a for a, _ in self.steps}), 14)
        self.assertEqual(len({b for _, b in self.steps}), 14)
        self.assertEqual(sum(len(r["queries"]) for r in self.steps.values()), 72)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_two_destination_blocks_and_one_side_block(self):
        blocked = {k: r["step"][1] for k, r in self.steps.items() if r["step"][2] == 6}
        self.assertEqual(blocked, {(1085, 1080): [0], (1086, 1079): [1, 0, 1], (1086, 1080): [0]})
        self.assertEqual(self.steps[1086, 1079]["queries"], [[200, 588, 317], [200, 588, 318], [200, 587, 317]])
        for k in blocked:
            row = self.steps[k]
            self.assertEqual(row["step"][3:], [row["start"], [2], [0], "return"])
            self.assertEqual((row["occupants"], row["kind_reads"]), ([], 0))

    def test_success_stops_before_encounter(self):
        passed = []
        for (e, b), row in self.steps.items():
            self.assertEqual(row["event_code_reads"], 0)
            if row["step"][2] is None:
                passed.append((e, b))
                self.assertEqual(row["step"][3:], [row["target"], [], [0, 2], "before_encounter"])
                self.assertEqual((row["occupants"], row["kind_reads"]), ([1, 0], 4))
        self.assertEqual(len(passed), 31)
        self.assertEqual({e for e, _ in self.steps} - {e for e, _ in passed}, {1086})
        self.assertEqual({b for _, b in self.steps} - {b for _, b in passed}, {1080})

    def test_independent_reverse_includes_impassable_control(self):
        returns = self.doc["independent_returns"]
        self.assertEqual(len(returns), len({tuple(r["reverse"][3]) for r in returns}))
        self.assertEqual(len(returns), 14)
        self.assertEqual([r["ref"] for r in returns if not r["ordinary"]], [1080])
        for row in returns:
            self.assertEqual(row["reverse"][:3], [1, 1, 1])
            self.assertEqual(row["reverse"][4:], [[0], [2], 1])
            self.assertEqual((row["village_marker"], row["village_ordinary"]), ([1], 1))

    def test_two_selected_field_routes_have_orthogonal_returns(self):
        for entry, back, at in ((1071, 1067, [3000, 57, 117]), (1089, 1087, [4000, 103, 55])):
            row = self.steps[entry, back]
            self.assertIsNone(row["step"][2])
            self.assertEqual(row["step"][0] % 2, 0)
            r, = [v for v in self.doc["independent_returns"] if v["ref"] == back]
            self.assertEqual(r["start"], row["target"])
            self.assertEqual(r["reverse"][3], at)

    def test_lost_actor_or_implicit_request_rejected(self):
        for i in range(2):
            data = field._reference(field._pairs())
            if i:
                data[0][0]["event_code_reads"] = 1
            else:
                data[1][0]["reverse"][5] = []
            with patch.object(field, "_measure", return_value=data), self.assertRaises(ValueError):
                field.report("unused")


if __name__ == "__main__":
    unittest.main()
