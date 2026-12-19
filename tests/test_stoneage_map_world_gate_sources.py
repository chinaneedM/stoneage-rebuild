from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools.stoneage_map_world_gate_sources import (
    EVENT_FOUR, char_index, dual_records, inspect_pairs, strict_terms,
)
from tools.stoneage_map_world_regional_access import village_site
from tools.stoneage_map_world_regional_overlap import matched_rectangles, placement_rectangle
from tools.stoneage_map_world_regional_transport_frontier import WARP, pinned_json


class PlacementTests(TestCase):
    center = (b"borncenter", b"71, 48, 1, 1")
    corner = (b"borncorner", b"71,48,71,48")

    def test_point_agreement_both_orders_and_single_forms(self):
        for fields in ([self.center], [self.corner], [self.center, self.corner], [self.corner, self.center]):
            self.assertEqual(placement_rectangle(fields), (71, 48, 71, 48))
        self.assertEqual(placement_rectangle([(b"borncorner", b"8,9,4,5")]), (4, 5, 8, 9))

    def test_reject_conflict_duplicate_missing_and_truncated(self):
        for fields in ([], [self.corner, self.corner], [self.center, self.center],
                       [self.center, self.corner, self.center], [self.corner, (b"borncenter", b"71,48,2,1")],
                       [self.center, (b"borncorner", b"71,49,71,49")],
                       [self.center, (b"borncorner", b"71,48,71")],
                       [self.corner, (b"borncenter", b"71,48,1,1x")]):
            with self.subTest(fields=fields):
                self.assertIsNone(placement_rectangle(fields))

    def test_file_and_template_still_required(self):
        b = [self.center, self.corner, (b"floorid", b"1000"), (b"enemy", b"service|file:example")]
        self.assertEqual(matched_rectangles([b], {b"service":b"warpman"}, 1000, "example"),
                         [(0,(71,48,71,48))])
        self.assertEqual(matched_rectangles([b], {b"service":b"warp"}, 1000, "example"), [])
        self.assertEqual(matched_rectangles([b], {b"service":b"warpman"}, 1000, "other"), [])

    def test_indexed_village_both_fields_and_conflict(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            script = "poru/wpm_500_470_470"
            (root / "poru").mkdir()
            (root / script).write_bytes(b"fixture")
            sha = sha256(b"fixture").hexdigest()
            row = dict(original_source_script_path=script, floor_id=1000, source_create_path="site",
                       source_borncenter_numbers=[71,48,1,1], original_source_script_sha256=sha,
                       source_create_brace_ordinal=1)
            seg = dict(script_path=script, source_warp_coordinate_triples=[[500,274,369]],
                       source_item_numbers_by_operation={"condition_ITEM":[2414]},
                       source_condition_keywords={"ITEM":1,"LV":1}, original_file_sha256=sha)
            for x, result in ((71, True), (72, False)):
                data = (b"# fixture\n{\nfloorid=1000\nborncenter=72,48,1,1\n}\n"
                        b"{\nfloorid=1000\nborncenter=71,48,1,1\nborncorner=%d,48,%d,48\n}\n" % (x,x))
                row["source_create_sha256"] = sha256(data).hexdigest()
                (root / "site").write_bytes(data)
                with patch("tools.stoneage_map_world_regional_access.pinned_json",
                           return_value={"source_create_references":[row], "source_control_segments":[seg]}):
                    self.assertIs(village_site(root)["placement_verified"], result)

    def test_full_index_distinct_representations(self):
        data = char_index()
        rows = dual_records(data)
        self.assertEqual((len(data["create_rows"]), len(rows), len({r[0] for r in rows})), (4985,55,6))
        self.assertEqual(Counter(r[11] for r in rows)["npcgen_warpman"], 2)
        for r in rows:
            block = [(k, b",".join(str(v).encode() for v in a))
                     for k,a in ((b"borncenter",r[8]), (b"borncorner",r[7]))]
            self.assertEqual(placement_rectangle(block), tuple(r[7]))

    def test_raw_slice_mismatch_cannot_be_verified(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            raw = b"# test\n{\nfloorid=7\nborncenter=1,2,1,1\nborncorner=1,2,1,2\n}\n"
            (root / "test").write_bytes(raw)
            row = ["test", 0, 7, len(raw), "bad", 7, None, [1,2,1,2], [1,2,1,1], 1, 4, "sample"]
            data = {"create_rows":[row],"source_files":[["test", len(raw), sha256(raw).hexdigest()]]}
            with self.assertRaisesRegex(ValueError, "byte range"):
                inspect_pairs(data, root)
            row[4] = sha256(raw[7:]).hexdigest()
            self.assertEqual(inspect_pairs(data, root)["parsed_ordinal_same_point"], 1)

    def test_exact_event_group_and_no_inference_from_malformed_terms(self):
        rows = pinned_json(WARP)["source_control_segments"]
        group = [r for r in rows if r["original_FREE_decoded_cp950_utf8_sha256"] == sha256(EVENT_FOUR).hexdigest()]
        self.assertEqual(len(group),7)
        self.assertEqual({r["source_warp_coordinate_triples"][0][0] for r in group},
                         {21001,21201,30301,30307,30001,30015})
        self.assertEqual(strict_terms(EVENT_FOUR), [["LV",">",64],["ENDEV","=",4]])
        for value in (None, b"LV>1,ITEM=2", b"LV>2x", b"ITEM=2414*2", b"LV=5&", b"UNKNOWN=3"):
            self.assertIsNone(strict_terms(value))
