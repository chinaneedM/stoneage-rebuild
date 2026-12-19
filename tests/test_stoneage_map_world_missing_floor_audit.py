from types import SimpleNamespace
from unittest import TestCase

from tools.stoneage_map_world_missing_floor_audit import audit, links, partition, source_components


class MissingFloorTests(TestCase):
    def test_snapshot_disjoint_even_with_duplicate_targets(self):
        report = audit()
        self.assertEqual((report["inventory"], report["previous_distinct_including_fixtures"]), (826, 321))
        parts = [report["ordinary_only"], *(r["floor_ids"] for r in report["gate_layers"]),
                 report["outside_both_indexes_from_prior"]]
        self.assertEqual([len(p) for p in parts], [33, 152, 13, 2, 305])
        self.assertEqual(len(set().union(*parts)), report["missing_before"])
        self.assertEqual(len(report["ordinary_boundary_pairs"]), 6)
        direct = report["direct_gate_ordinary_groups"]
        self.assertEqual(len(direct), 37)
        self.assertEqual(direct[30001], direct[30015])
        self.assertEqual(set(parts[1]) - set().union(*direct.values()), {812})
        self.assertEqual(report["direct_gate_unique_count"], 151)
        self.assertEqual(len(report["upstream_components_outside_both_indexes"]), 237)
        presence = report["remaining_local_create_record"]
        self.assertEqual([len(v) for v in presence.values()], [97, 208])
        self.assertEqual(set().union(*presence.values()), set(parts[-1]))
        self.assertEqual(report["newly_verified_floor_ids"], [])
        self.assertFalse(report["predicates_evaluated"])

    def test_lower_gate_count_overrides_shorter_path(self):
        result = partition(set(range(8)), {0}, {0:{1}, 1:{2}, 3:{4}, 4:{5}}, {0:{6}, 2:{3}, 6:{5}, 5:{7}})
        self.assertEqual(result["ordinary_only"], [1,2])
        self.assertEqual(result["direct_gate_ordinary_groups"], {6:[6]})
        self.assertEqual([r["floor_ids"] for r in result["gate_layers"]], [[3,4,5,6],[7]])

    def test_root_cycles_do_not_count_downstream_or_self_loops_twice(self):
        self.assertEqual(source_components({1,2,3,4,5}, {1:{2}, 2:{1,3}, 3:{3}, 4:{3}, 5:{5}}),
                         [[1,2], [4], [5]])
        empty = partition({1,2}, {1}, {1:{2}}, {})
        self.assertEqual(empty["direct_gate_unique_count"], 0)
        self.assertEqual(empty["gate_layers"], [])
        with self.assertRaises(ValueError):
            partition({1,2}, {1}, {}, {1:{9}})

    def test_no_spurious_joins_across_revisions_or_custom_scope(self):
        topology = SimpleNamespace(maps={1,2}, is_valid_position=lambda p: p.x < 10)
        ref = dict(original_source_script_path="s", original_source_script_sha256="a",
                   source_create_path="create", floor_id=1)
        row = dict(script_path="s", original_file_sha256="a",
                   source_warp_coordinate_triples=[[0,0,0], [1,2,2], [2,10,3], [2,5,5]])
        catalog = dict(source_create_references=[ref], source_control_segments=[row])
        graph, counts = links(topology, catalog)
        self.assertEqual(graph, {1:{2}})
        self.assertEqual(counts, dict(noncanonical=1, same_floor=1, out_of_bounds=1, indexed_cross_floor=1))
        ref["source_create_path"] = "my/site"
        self.assertFalse(links(topology, catalog)[0])
        row["original_file_sha256"] = "b"
        with self.assertRaises(ValueError):
            links(topology, catalog)
