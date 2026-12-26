from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_discovery as scan


class GateDiscoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = scan.report()

    def test_only_the_two_root_children_switch_order(self):
        a, b = scan._tree(False), scan._tree(True)
        self.assertEqual(set(a), set(b))
        for path in a:
            self.assertCountEqual(a[path], b[path])
            if path != scan.ROOT:
                self.assertEqual(a[path], b[path])
        self.assertEqual([i for i, pair in enumerate(zip(a[scan.ROOT], b[scan.ROOT], strict=True))
                          if pair[0] != pair[1]], [3, 6])
        self.assertEqual(scan.FIRST.split(b"/")[-1], scan.SECOND.split(b"/")[-1])

    def test_unsorted_candidate_order_reaches_the_header_check(self):
        direct, reverse = self.data["orders"]
        self.assertEqual(direct["directories"], [0, 1, 2, 3])
        self.assertEqual(reverse["directories"], [0, 2, 3, 1])
        self.assertEqual(direct["candidates"], [3, 1, 4, 7, 5, 2, 6, 8])
        self.assertEqual(reverse["candidates"], [5, 2, 6, 7, 3, 1, 4, 8])
        self.assertEqual([self.data[k] for k in ("entries", "dotted_skipped", "stat_skipped", "candidates")],
                         [15, 3, 1, 8])
        for row in self.data["orders"]:
            self.assertEqual(row["filter_results"], [0, 1, 0, 0, 0, 1, 0, 0])
            self.assertEqual([v for v, ok in zip(row["candidates"], row["filter_results"], strict=True) if ok],
                             row["accepted_sources"])

    def test_body_open_order_and_both_source_rows_match_previous_controls(self):
        prior = scan.overlap.report()
        for row, labels in zip(self.data["orders"], ([1, 2], [2, 1]), strict=True):
            self.assertEqual(row["accepted_sources"], labels)
            self.assertEqual(row["opens"], [[kind, n] for n in labels for kind in ("header", "body")])
            self.assertEqual(row["row_count"], 12)
            self.assertEqual(row["room_indices"], [[v["floor"], *v["indices"]] for v in prior["orders"]
                                                   if v["labels"] == labels])

    def test_file_open_and_header_match_are_independent(self):
        pairs = dict(zip(self.data["control_rows"], self.data["controls"], strict=True))
        self.assertEqual(pairs["wrong_header"], [1, 0])
        for case in ("backup", "tilde"):
            self.assertEqual(pairs[case], [0, 0])
        for case in ("match", "other_extension", "uppercase_backup"):
            self.assertEqual(pairs[case], [1, 1])

    def test_capacity_boundary_and_scope(self):
        self.assertEqual(self.data["load_capacity"], 9)
        self.assertEqual(self.data["capacity_control"], dict(limit=8, stops_before_filter=2, opened=0))
        self.assertFalse(any(self.data["limits"].values()))
        self.assertIsNone(self.data["selected"])
        allowed = scan._Discovery.native_functions
        self.assertTrue({scan.WALK, scan.FIND, scan.HEADER, scan.overlap.READ} <= allowed)
        self.assertFalse({scan.overlap.LOOP, "_opendir", "_readdir", "_fopen", "_stat"} & allowed)

    def test_reject_missing_inputs_wrong_sort_and_unearned_priority(self):
        for action in ("sort", "remove", "accept", "rank"):
            data = deepcopy(scan._expected())
            row = data["orders"][1]
            if action == "sort":
                row["candidates"].sort()
            elif action == "remove":
                row["room_indices"].pop()
            elif action == "accept":
                row["filter_results"][0] = 1
            else:
                data["selected"] = 1
            with self.subTest(action=action), self.assertRaises(ValueError):
                scan._check(data)
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            scan.report(td)
        with patch.object(scan, "LIMITS", (9, 9)), self.assertRaises(ValueError):
            scan.report()
