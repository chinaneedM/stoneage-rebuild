from hashlib import sha256
import json
from unittest import TestCase

from tools.stoneage_map_world_gate_item_sources import (
    ROOT, SECTIONS, fields, positive_sources, pinned,
)


class PrerequisiteSourceTests(TestCase):
    def test_match_each_condition_not_just_numeric_ids(self):
        rows = pinned(ROOT/"STONEAGE-QUEST-STORY-MODULE-01-ORIGINAL-EXCHANGEMAN-QUEST-SOURCE-BLOCK-CATALOG-R1.json",
                      "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2")["source_event_blocks"]
        for path, ordinal, clause in SECTIONS:
            row, = (x for x in rows if x["script_path"] == path and x["script_block_ordinal"] == ordinal)
            self.assertEqual(sha256(clause.encode()).hexdigest(),
                             row["condition_expression_decoded_cp950_UTF8_sha256"])

    def test_distinguish_multiplier_and_stop_at_section_boundary(self):
        clause = "ITEM=9*3"
        row = dict(source_type_line=1, raw_type="ACCEPT", end_set_flags=[1],
                   item_numeric_refs={"DelItem": [9]},
                   condition_expression_decoded_cp950_UTF8_sha256=sha256(clause.encode()).hexdigest())
        raw = b"TYPE:ACCEPT\nEVENT:ITEM=9*3\nDelItem:9*3\nEndSetFlg:1\nEventEnd\nGetItem:88"
        self.assertEqual(fields(raw, row, clause), {"DelItem": "9*3", "EndSetFlg": "1"})
        for other in (raw.replace(b"9*3", b"9"), raw.replace(b"DelItem:9", b"DelItem:10"),
                      raw.replace(b"EventEnd", b"DelItem:9")):
            with self.assertRaises(ValueError):
                fields(other, row, clause)

    def test_zero_weight_and_duplicate_group_cannot_invent_location(self):
        enemy = dict(id=4, itemids=[2417, 2706], itemprobs=[10, 0])
        group = dict(id=17, enemyids=[4], enemyprobs=[1])
        area = dict(groupids=[17], groupprobs=[3], pmax=10, enemymax=2, floor=91, event_now=0, event_end=0)
        def check(grps, areas):
            return {r["item"]: r["floor_ids"] for r in positive_sources([enemy], grps, areas)}
        result = check([group], [area])
        self.assertEqual(result[2417], [91])
        self.assertEqual(result[2706], [])
        self.assertEqual(check([dict(group, enemyprobs=[0]), group], [area])[2417], [])
        for key, value in (("groupprobs", [0]), ("pmax", 0), ("enemymax", 0)):
            self.assertEqual(check([group], [{**area, key: value}])[2417], [])

    def test_both_pinned_callers_and_control_cases(self):
        report = json.loads((ROOT/"STONEAGE-MAP-WORLD-FACING-PROBE-CI-20261220.json").read_bytes())
        result = report["result"]
        self.assertEqual(result["full_trace_pins_checked"], 4)
        self.assertEqual(len(result["grid"]), 2)
        for name, rows in result["grid"].items():
            self.assertEqual([r["cases"] for r in rows], [512] * 3)
            self.assertEqual([r["disagreement_count"] for r in rows], [0] * 3)
            self.assertEqual([r["counts"] for r in rows],
                             [dict(mutual=8, single=56, refused=448), dict(mutual=8, refused=504), dict(refused=512)])
            self.assertEqual(result["controls"][name],
                             dict(other_floor="refused", same_cell="refused", different_kind="refused"))
        self.assertEqual(len(result["observed"]), 7)
        for r in result["observed"]:
            accepted = [(i, x) for i, x in enumerate(r["by_direction"]) if x != "refused"]
            self.assertEqual(accepted, [{811: (7, "single"), 851: (1, "single"), 20301: (4, "mutual")}[r["origin"][0]]])
        self.assertFalse(result["real_actor_state"] or result["native_process_started"]
                         or result["dialogue_dispatched"] or result["conditional_transfers"] or result["ticket_issued"])
