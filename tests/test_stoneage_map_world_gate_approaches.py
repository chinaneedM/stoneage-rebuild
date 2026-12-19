from hashlib import sha256
from types import SimpleNamespace as N
from unittest import TestCase
from unittest.mock import patch

from tools import stoneage_map_world_gate_approaches as control
from tools.stoneage_map_world_gate_sources import char_index
from tools.stoneage_ordered_runtime_world_topology import load_ordered_materializable_runtime_topology
from tools.stoneage_singleplayer_domain import MapPosition as P


class ControlApproachTests(TestCase):
    def test_exact_control_scope_excludes_custom_records(self):
        related, excluded = control.related_blocks(control.exchange_index())
        self.assertEqual(len(related), 10)
        self.assertEqual(sum(len(v) for v in related.values()), 21)
        self.assertEqual(excluded, [dict(reason="CUSTOM_SCOPE", event_four_literal=True)])
        self.assertEqual([k for k, rows in related.items() if any(4 in r["end_set_flags"] for r in rows)],
                         ["jaruga/event/event04_1"])
        sources = [r for rows in related.values() for r in rows if 2414 in r["item_numeric_refs"].get("GetItem", [])]
        self.assertEqual((len(sources), sum(r["raw_type"] == "MESSAGE" for r in sources)), (12, 2))

    def test_hash_mismatch_duplicate_or_outside_section_not_interpreted(self):
        value = b"ITEM=50&LV>2"
        row = dict(source_type_line=1, raw_type="REQUEST", script_block_ordinal=0,
                   condition_expression_decoded_cp950_UTF8_sha256=sha256(value).hexdigest(),
                   item_numeric_refs={"GetItem":[2414]}, end_set_flags=[])
        header = b"TYPE:REQUEST\n"
        field = b"EVENT:" + value + b"\n"
        self.assertEqual(control.event_evidence(header + field, row)["numeric_terms"],
                         [["ITEM","=",50],["LV",">",2]])
        for bad in (field + field, b"EventEnd\n" + field, b"TYPE:MESSAGE\n" + field, field.replace(b"50", b"51")):
            r = control.event_evidence(header + bad, row)
            self.assertFalse(r["condition_hash_matched"])
            self.assertIsNone(r["numeric_terms"])
        with self.assertRaises(ValueError):
            control.event_evidence(b"TYPE:OTHER\n" + field, row)

    def test_same_map_group_counted_once_without_admission(self):
        r = control.graph_screen(load_ordered_materializable_runtime_topology().topology)
        groups = r["ordinary_only_outside_birth_and_region"]
        self.assertEqual(groups[30001], groups[30015])
        self.assertEqual(r["paired_unique_count"], 16)
        self.assertEqual((len(groups[500]), len(groups[5510])), (13,2))
        self.assertEqual(r["shared_across_5510_21001_21201"], [117])
        self.assertEqual(len(r["unique_event_four_candidates"]), 46)
        self.assertFalse(r["actual_arrival_verified"])

    def test_placement_requires_one_matching_ordinal_template_and_position(self):
        rec = [None, 0, None, None, None, 12, None, [3,7,3,7], None, 1, None, "gate"]
        block = [(b"floorid", b"12"), (b"borncorner",b"3,7,3,7"), (b"enemy",b"gate|file:sample")]
        args = ({b"gate":b"warpman"}, rec, "sample", b"warpman")
        self.assertEqual(control.active_point([block], *args), P(12,3,7))
        self.assertIsNone(control.active_point([block, block], *args))
        self.assertIsNone(control.active_point([[], block], *args))
        self.assertIsNone(control.active_point([block + [block[2]]], *args))
        rec[7] = [3,8,3,8]
        self.assertIsNone(control.active_point([block], *args))

    def test_only_bounded_failures_retry_once_per_location(self):
        starts = {"a":P(200,5,1), "b":P(200,5,1), "c":P(200,5,2), "d":P(200,5,3)}
        rows = [dict(origin_scope="ORDINARY", attempts=[
            dict(origin_save=k, status="PLANNING_BOUND_REACHED" if k != "d" else "REPLAY_REFUSED")])
                for k in starts]
        rows.append(dict(origin_scope="REGIONAL_REFERENCE", attempts=[
            dict(origin_save="other", status="PLANNING_BOUND_REACHED")]))
        self.assertEqual(control.bounded_retry_keys(rows, starts), ["a","c"])

    def test_retry_whitelist_only_archived_budget_exhaustion_sites(self):
        self.assertEqual(control.BOUNDED_RETRY_WARPS, {
            "genout/wpm_200_73_696", "genout/wpm_200_316_711", "genout/wpm_100_278_325"})
        self.assertLessEqual(control.BOUNDED_RETRY_WARPS, set(control.EXTRA_WARPS))
        self.assertNotIn("genout/wpm_811_28_20", control.BOUNDED_RETRY_WARPS)

    def test_distinct_spawn_and_grant_are_not_interchangeable(self):
        entries = char_index()["create_rows"]
        grouped, _ = control.related_blocks(control.exchange_index())
        floors = {r[5] for r in entries if any(x[0] in grouped for x in r[15])}
        self.assertEqual(floors, {500,2000,4000,10204,30600,31003,31103,31805,31902})
        row = dict(placement_verified=True, point=[500, 3, 7], floor=500)
        with patch.object(control, "sources", return_value=([row], [])), \
             patch.object(control, "graph_screen", return_value={}), \
             patch("tools.stoneage_map_world_regional_access.approach") as walk:
            result = control.verify_control_approaches(
                N(coordinator=N(topology=N(is_valid_position=lambda p: True))), None, {}, {}, None, None, set())
            walk.assert_not_called()
            self.assertEqual(row["status"],"NO_VERIFIED_ORIGIN")
            self.assertFalse(result["items_granted"])
            self.assertEqual(result["newly_verified_floor_ids"], [])
