from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_return_scope as scope


class GateReturnScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = scope.report()
        cls.by_ref = {r["ref"]: r for r in cls.doc["rows"]}
        cls.sites, cls.exits, cls.selection = scope._sources()

    def test_every_entrance_including_convergent_targets(self):
        summary = self.doc["summary"]
        self.assertEqual(summary, dict(entrances=46, floors=23, unique_targets=45, distinct_cells=291,
                         local_exits=56, same_cell=32, exact_same=31, previously_checked=5,
                         additional_exact=26, with_neighbor=43, neighbor_matches=63, exact_neighbors=11))
        self.assertEqual(set(self.by_ref), {e.ref for e, *_ in self.sites})
        exact = {ref: r["same"]["ref"] for ref, r in self.by_ref.items() if r["same"] and r["same"]["exact"]}
        self.assertTrue(scope.handler.BACK.items() < exact.items())
        self.assertEqual(len(exact), 31)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_shared_cell_only_returns_to_one_exact_entrance(self):
        first, second = self.by_ref[4259], self.by_ref[4261]
        self.assertEqual(first["target"], second["target"])
        self.assertEqual(first["target"], [3020, 4, 12])
        self.assertTrue(first["same"]["exact"])
        self.assertEqual(second["same"], dict(ref=4260, cell=[4, 12], village_cell=[112, 80], exact=False))
        self.assertEqual(second["source"], [3000, 112, 81])
        self.assertFalse(second["neighbors"])

    def test_floor_200_has_adjacent_records_only(self):
        records = [r for r in self.by_ref.values() if r["target"][0] == 200]
        self.assertEqual(len(records), 14)
        for r in records:
            self.assertIsNone(r["same"])
            self.assertEqual(r["target_event"], 0)
            self.assertIn(len(r["neighbors"]), (2, 3))
            self.assertTrue(all(not n["exact"] for n in r["neighbors"]))
        self.assertEqual([(n["ref"], n["village_cell"]) for n in self.by_ref[1086]["neighbors"]],
                         [(1079, [74, 58]), (1080, [74, 59])])

    def test_neighbors_are_scored_independently_of_same_cell(self):
        self.assertEqual(self.by_ref[4270]["same"]["ref"], 4271)
        self.assertEqual(self.by_ref[4270]["neighbors"][0]["ref"], 4272)
        self.assertTrue(self.by_ref[4270]["neighbors"][0]["exact"])
        self.assertFalse(self.by_ref[4302]["neighbors"][0]["exact"])
        for r in self.by_ref.values():
            self.assertEqual(r["target_event"], 3 if r["same"] else 0)
            for n in r["neighbors"]:
                self.assertEqual(max(abs(a-b) for a, b in zip(r["target"][1:], n["cell"])), 1)
                self.assertEqual(n["exact"], n["village_cell"] == r["source"][1:])

    def test_conflicts_are_preserved_outside_the_sampled_cells(self):
        maps = self.doc["target_maps"]
        self.assertEqual(maps["table_only_lines"], list(range(2930, 2935)))
        self.assertEqual(maps["nonwarp_client_event"], [200, 479, 507, 5])
        self.assertEqual(maps["local_event_flags"], 0xc000)
        self.assertEqual(maps["table_rows"]-maps["create_warps"], 5)
        self.assertEqual(maps["table_cells"]-maps["client_warp_cells"], 5)
        self.assertEqual(len(self.doc["competing_outside_windows"]), 4)
        self.assertIn([3220, 3222], self.doc["competing_outside_windows"])

    def test_reject_omission_competing_local_exit_or_changed_input(self):
        with self.assertRaises(ValueError):
            scope._collect(self.sites[:-1], self.exits)
        changed = deepcopy(self.exits)
        changed[3020, 4, 12].append((10000, (3000, 112, 81)))
        with self.assertRaisesRegex(ValueError, "competing"):
            scope._collect(self.sites, changed)
        with patch.object(scope, "_sources", return_value=(self.sites, changed, self.selection)):
            with self.assertRaisesRegex(ValueError, "return inputs"):
                scope.report()

    def test_missing_private_sources_do_not_revert_to_public_results(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "missing"):
                scope.report(root=tmp)
            with self.assertRaisesRegex(ValueError, "missing"):
                scope.report(client_root=tmp)
            (Path(tmp)/"map").mkdir()
            (Path(tmp)/"map"/"200.dat").write_bytes(bytes(8))
            with self.assertRaisesRegex(ValueError, "DAT extent"):
                scope.report(client_root=tmp)


if __name__ == "__main__":
    unittest.main()
