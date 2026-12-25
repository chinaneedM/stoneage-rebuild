"""Whole, measured sequences. No travel or production-save assertion."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_sequence as seq


class SequenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = seq.load_report()
        cls.paths = seq.verify(cls.report)

    def test_two_orders_have_same_flags_but_distinct_slot_sequences(self):
        a, b = (self.paths[k] for k in ("relay_first", "interlock_first"))
        self.assertEqual([r["event"] for r in a], [4, 32, 32, 33, 33, 34, 34, 41, 42, 41, 42])
        self.assertEqual([r["event"] for r in b], [4, 41, 42, 41, 42, 32, 32, 33, 33, 34, 34])
        self.assertEqual(a[-1]["post_end"], b[-1]["post_end"])
        self.assertEqual(a[-1]["post_slots"], ((5, 2606), (6, 2605), (7, 2604), (8, 2735)))
        self.assertEqual(b[-1]["post_slots"], ((5, 2735), (6, 2606), (7, 2605), (8, 2604)))
        self.assertTrue(all(r["post_field17"] == 22 for r in b[4:]))
        self.assertFalse(any(self.report["limits"].values()))

    def test_no_preset_items_or_flags(self):
        for n in (23, 24):
            path = self.paths[f"from{n}"]
            self.assertEqual([s["event"] for s in path], [n, 7, 7, 7, 8, 8])
            self.assertEqual(path[0]["slots"], ())
            self.assertEqual(path[0]["post_slots"], ((5, 2414),))
            self.assertEqual(path[2]["post_now"], (7, n))
            self.assertEqual(path[-1]["post_now"], (n,))
            self.assertEqual(path[-1]["post_end"], (7, 8))
            self.assertEqual(path[-1]["post_slots"], ((5, 2414), (6, 1206)))
        for path in self.paths.values():
            self.assertFalse(path[0]["now"] or path[0]["end"])
            for a, b in zip(path, path[1:]):
                for field in ("slots", "now", "end", "field17"):
                    self.assertEqual(a["post_" + field], b[field])
                self.assertEqual(a["level"], b["level"])

    def test_no_fixed_completion_without_reward_can_be_exported(self):
        for name in ("full_relay", "full_interlock"):
            trace = self.report["observation"]["entrance"]["chains"][name][2]
            self.assertEqual(trace["requested"], [2418])
            self.assertEqual(trace["inserted"], [])
            self.assertEqual(trace["post"][2], [4])
            with self.assertRaises(ValueError):
                seq.replay_steps(name)
            with self.assertRaises(ValueError):
                seq._advance([trace["post"][0], [4], [], 1, 20], trace, 4)

    def test_recompute_operations_independently_of_result(self):
        row = self.report["observation"]["origin"]["results"]["23"]["route"][0]
        for key in ("flag", "slot", "item", "button", "partial", "unrelated"):
            forged = deepcopy(row)
            if key == "flag":
                forged["changes"][0][1][-1][-1] = 24
            elif key == "slot":
                forged["post"][0][0][0] = forged["inserted"][0] = 6
            elif key == "item":
                forged["requested"][0] = 2415
            elif key == "button":
                forged["changes"][0][0] = 2
            elif key == "partial":
                forged["inserted"] = []
            else:
                forged["post"][2] = [8]
            with self.subTest(key=key), self.assertRaises(ValueError):
                seq._advance([[], [], [], 31, 20], forged, 23)

    def test_report_binds_order_scope_and_canonical_numbers(self):
        for key in ("order", "level", "access", "summary"):
            value = deepcopy(self.report)
            chains = value["observation"]["entrance"]["chains"]
            if key == "order":
                chains["relay_first"] = chains["interlock_first"]
            elif key == "level":
                chains["relay_first"][0]["post"][3] = 30.0
            elif key == "access":
                value["limits"]["travel"] = True
            else:
                value["summary"]["entrance"]["fixed_inserted"] = False
            with self.subTest(key=key), self.assertRaises(ValueError):
                seq.verify(value)
