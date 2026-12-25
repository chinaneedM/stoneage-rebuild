from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_entrance as entry


class EntranceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scope = entry.source_scope()
        cls.data = entry._projection()
        cls.chains = cls.data["chains"]
        cls.controls = cls.data["controls"]

    def test_public_projection_matches_original_numeric_measurements(self):
        self.assertEqual(entry.digest(self.data),
                         "bf0a303bee5399467298dbc02ecad9aab2a7a6b8fb22a9c51d29eeb65cbdc783")
        self.assertEqual(entry.digest(self.scope),
                         "7b3462698edc787df4462793f9782f06edf4493055031c8f0770de762a11c02f")
        with patch.object(entry, "sources", side_effect=AssertionError("private dependency")):
            result = entry.verify_private(json.loads(json.dumps(self.data)))
        self.assertEqual(result, dict(controls=24, completed_chains=2, completed_steps=22,
                                     blocked_chains=2, blocked_steps=10, alternate_levels_passed=[30, 31],
                                     fixed_grant_attempted=2418, fixed_cleared=0, fixed_inserted=0,
                                     retained_2417=15, final_field17=22))

    def test_quantities_and_short_center_are_preserved(self):
        a, b, alternate = self.scope["sites"]
        self.assertEqual([r["floor"] for r in (a, b, alternate)], [10204, 10204, 2000])
        self.assertEqual([r["borncorner"] for r in (a, b)], [[14, 6, 14, 6], [188, 13, 188, 13]])
        self.assertIsNone(alternate["borncorner"])
        self.assertEqual(alternate["borncenter"], [54, 50])
        self.assertEqual(alternate["qualification"], "short_center")
        self.assertTrue(all((s["population_cap"], s["time"]) == (1, 0) for s in self.scope["sites"]))
        give, ask, _, collect, other, _ = self.scope["sections"]
        self.assertEqual(give["conditions"], [[["ITEM", "=", 2417, None, 15]]])
        self.assertEqual(give["DelItem"], [[2417, 15]])
        self.assertEqual(give["GetItem"], [[2418, None]])
        self.assertEqual(collect["GetItem"], [[2417, 15]])
        self.assertEqual(collect["end_flags"], [])
        self.assertEqual([r["conditions"][0][0][2] for r in (ask, other)], [0, 29])
        self.assertEqual([r[0] for r in self.scope["items"]], [2417, 2418])

    def test_full_bag_does_not_clear_old_handles_or_insert_reward(self):
        first = self.chains["full_relay"]
        second = self.chains["full_interlock"]
        self.assertEqual(first[:3], second[:3])
        start, load, finish = first[:3]
        self.assertEqual(start["post"], [[], [4], [], 1, 20])
        self.assertEqual(load["inserted"], list(range(5, 20)))
        self.assertEqual(load["requested"], [2417] * 15)
        self.assertEqual(load["post"][0], [[i, 2417] for i in range(5, 20)])
        self.assertEqual(finish["post"], [load["post"][0], [], [4], 1, 20])
        self.assertEqual(finish["requested"], [2418])
        self.assertEqual(finish["cleared"], [])
        self.assertEqual(finish["inserted"], [])
        (attempt,) = finish["attempts"]
        self.assertEqual(attempt[:4], [2, [0], 0, [2001]])
        self.assertEqual(attempt[4]["EventDelItem"], [1])
        self.assertEqual(attempt[4]["EventAddItem"], [0])
        self.assertEqual(attempt[4]["AcceptDel"], [1])
        self.assertEqual(first[-1]["post"], finish["post"])
        self.assertEqual(second[-1]["post"], [load["post"][0], [41, 42], [4], 1, 20])
        for terminal in (first[-1], second[-1]):
            self.assertEqual(terminal["changes"], [])
            self.assertEqual(terminal["requested"], [])
            self.assertEqual(terminal["headers"][-1], [1, 231])

    def test_controls_distinguish_capacity_guard_and_failed_insertion(self):
        c = self.controls
        for key in ("one-occupied", "no-room"):
            self.assertEqual(c[key]["post"][0], [[5, 2479]])
            self.assertFalse(c[key]["attempts"])
        for key in ("level0", "no-task", "one-held", "already-full", "alternate-1", "alternate-29"):
            self.assertEqual(c[key]["stop"], "_rand")
        for stage in ("mid", "end"):
            for fault in ("factory", "insert"):
                row = c[stage + "-" + fault]
                self.assertEqual(row["attempts"][0][3], [] if fault == "factory" else [2001])
                self.assertEqual(row["attempts"][0][4]["EventAddItem"], [0])
                self.assertEqual(row["post"][1:3], [[4], []] if stage == "mid" else [[], [4]])
        self.assertEqual(c["without-flag"]["post"], self.chains["full_relay"][2]["post"])
        self.assertEqual(c["fourteen"]["headers"][0], [12, 232])
        self.assertEqual(c["fourteen-inactive"]["headers"][0], [12, 234])
        self.assertEqual(c["cancel"]["post"][1:], [[], [], 1, 19])
        self.assertEqual(len(c["cancel"]["post"][0]), 14)
        for i in (1, 2):
            lost = c[f"lost-{i}"]
            self.assertEqual(lost["selected"][i], [1, 1])
            self.assertFalse(lost["changes"])

    def test_alternate_and_both_parent_orders(self):
        c = self.controls
        self.assertEqual(c["alternate-again"]["changes"], [])
        for suffix in ("30", "31", "active", "loaded"):
            row = c["alternate-" + suffix]
            self.assertEqual(row["changes"], [[2, [["clear", 4], ["finish", 4]]]])
            self.assertFalse(row["requested"] or row["cleared"])
        self.assertEqual(len(c["alternate-loaded"]["post"][0]), 15)
        for key, awards, joint in (("interlock_first", [2735, 2606, 2605, 2604], 2),
                                   ("relay_first", [2606, 2605, 2604, 2735], 8)):
            rows = self.chains[key]
            self.assertTrue(all(r["decline"] and r["post"][3] == 30 for r in rows))
            self.assertEqual(rows[joint]["post"][1], [41, 42])
            self.assertEqual(rows[-1]["post"], [[[i, n] for i, n in enumerate(awards, 5)],
                                                [], [4, 32, 33, 34, 41, 42], 30, 22])

    def test_reject_cross_order_and_attempt_tampering(self):
        for tag in ("retired", "clear", "inner", "slot", "active", "type", "inputs", "trace", "control"):
            data = deepcopy(self.data)
            first, second = data["chains"]["full_relay"], data["chains"]["relay_first"]
            if tag == "retired":
                first[2]["attempts"][0][3] = [2417]
            elif tag == "clear":
                first[2]["cleared"] = [5]
            elif tag == "inner":
                first[2]["attempts"][0][4]["EventAddItem"] = [1]
            elif tag == "slot":
                second[-1]["inserted"] = [5]
            elif tag == "active":
                data["chains"]["full_interlock"][-1]["post"][1] = []
            elif tag == "type":
                first[2]["attempts"][0][1][0] = False
            elif tag in ("inputs", "trace"):
                data[tag + "_sha256"] = "0" * 64
            else:
                del data["controls"]["with-end"]
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                entry.verify_private(data)


if __name__ == "__main__":
    unittest.main()
