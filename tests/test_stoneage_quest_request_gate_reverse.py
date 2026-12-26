import struct
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_reverse as reverse


class ReverseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = reverse.report()
        cls.sites = reverse._sources()
        cls.profiles = {p["floor"]: p for p in cls.doc["profiles"]}
        cls.rows = {r["ref"]: r for r in cls.doc["rows"]}

    def test_all_cells_and_registered_exits(self):
        self.assertEqual([self.doc[k] for k in ("cells", "registrations", "event_reads", "blank_controls")],
                         [49200, 54, 540, 6])
        self.assertEqual({f: p["exits"] for f, p in self.profiles.items()},
                         {3000: 25, 3006: 2, 3014: 2, 4000: 21, 4006: 2, 4014: 2})
        self.assertEqual([sum(p["class_counts"].get(k, 0) for p in self.profiles.values())
                          for k in ("3", "6", "7")], [50, 2, 2])

    def test_matching_exits_do_not_imply_identical_graphics(self):
        profiles = self.profiles.values()
        self.assertEqual(self.doc["difference_columns"], ["tile", "part", "either"])
        self.assertEqual([sum(p["differences"][j] for p in profiles) for j in range(3)], [2918, 1215, 4111])
        self.assertEqual(sum(p["read_cells"] for p in profiles), 25993)
        self.assertEqual([sum(p["read_differences"][j] for p in profiles) for j in range(3)], [2382, 47, 2423])
        self.assertTrue(all(self.profiles[f]["read_differences"] == [0, 0, 0] for f in reverse.ROOMS))
        self.assertEqual([(p["floor"], ref) for p in profiles for ref in p["changed_exit_tiles"]],
                         [(4000, 3216), (4000, 4309)])
        self.assertFalse(any(p["changed_exit_parts"] for p in profiles))
        self.assertEqual([ref for p in profiles for ref in p["static_blocked_exits"]], [1086])

    def test_five_exact_opposites_only(self):
        forward = {r["ref"]: r for r in reverse.handler.report()["rows"]}
        self.assertEqual({v["opposite"]: k for k, v in self.rows.items()},
                         {4256: 4257, 4270: 4271, 4302: 4303, 4304: 4305, 4309: 4310})
        for ref, row in self.rows.items():
            other = forward[row["opposite"]]
            self.assertEqual([row["source"], row["target"]], [other["target"], other["source"]])
            self.assertEqual([other["opposite"], row["category"], row["forward_category"]],
                             [ref, 3, 7 if ref in (4271, 4310) else 3])
        self.assertEqual(self.rows[4303]["target"], [4000, 80, 90])
        self.assertEqual(self.rows[4305]["target"], [4000, 80, 91])

    def test_neighboring_exits_are_registered_separately(self):
        neighbors = self.doc["other_room_exits"]
        self.assertEqual([r["ref"] for r in neighbors], [4258, 4272, 4311])
        for row in neighbors:
            exact = self.rows[row["ref"]-1]
            self.assertEqual(row["target"], exact["target"])
            self.assertEqual(row["source"][0], exact["source"][0])
            self.assertEqual(sum(abs(a-b) for a, b in zip(row["source"], exact["source"])), 1)
            self.assertNotIn("present", row)

    def test_no_automatic_return_or_completed_trip(self):
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["known_clock_reads"], 0)
        self.assertEqual(self.doc["phases"], [2, 2, 3, 3, 0, 0, 1, 1, 2, 2])
        self.assertEqual(self.doc["trials"], 2 * 5 * len(self.doc["offsets"]))
        self.assertEqual(self.doc["columns"], ["coordinate_result", "goal_result", "before_first_move", "event_return"])
        for row in self.rows.values():
            self.assertEqual(row["present"], [1, 1, 1, None])
            self.assertEqual(row["absent"], [0, -1, 0, 1])

    def test_reject_missing_or_partial_inputs(self):
        for args in (("unused", None), (None, "unused"), ("unused", "unused")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                reverse.report(*args)
        with patch.dict(reverse.ROOMS, {3006: ("wrong", "missing")}), self.assertRaises(ValueError):
            reverse.report()

    def test_reject_single_changed_trial_or_layer(self):
        for case in ("diff", "event", "absent", "present"):
            data = reverse._expected(self.sites)
            if case == "diff":
                data[0][4000][7].pop()
            elif case == "event":
                data[1][-1][1][-1] = 0
            elif case == "absent":
                data[2][-1][1][9][1][3] = 0
            else:
                data[2][0][1][0][0][3] = 1
            with self.subTest(case=case), patch.object(reverse, "_measure", return_value=data), \
                    self.assertRaises(ValueError):
                reverse.report("unused", "unused")

    def test_full_masked_plane_and_warp_heads_in_small_fixture(self):
        # Synthetic blank layers and two consecutive room exits.
        group = [(0, t, e, key, pin) for e, t, key, pin in self.sites if e.source[0] == 3006]
        codes = {e.ref: [3]*10 for _, _, e, *_ in group}
        cells = [0]*1200
        heads = [0]*1200
        for i in (0, 1):
            cells[860+i] = 0xc003
            heads[860+i] = 256+i*8
        cpu = SimpleNamespace(mem_read=lambda addr, n: struct.pack("<1200I", *heads))
        probe = SimpleNamespace(HEAD=0, NODES=256, cpu=cpu)
        grid = SimpleNamespace(raw=bytes(44+4800), point=lambda _: True)

        def compare():
            return reverse._compare(Path(), Path(), 3006, group, probe, codes, {})

        with patch.object(reverse.chart.prior.home.path, "_Grid", return_value=grid), \
                patch.object(reverse, "checked"), \
                patch.object(reverse, "parse_dat", return_value=(40, 30, [0]*1200, [0]*1200, cells)):
            self.assertEqual(compare(), [0, 0, 0, 2, 0, 0, 0, [], [], []])
            for target, index, value in ((heads, 860, 264), (heads, 1199, 272), (cells, 1199, 3),
                                         (cells, 861, 0xc000), (cells, 860, 0xc006), (cells, 860, 0x4003)):
                old, target[index] = target[index], value
                with self.assertRaises(ValueError):
                    compare()
                target[index] = old


if __name__ == "__main__":
    unittest.main()
