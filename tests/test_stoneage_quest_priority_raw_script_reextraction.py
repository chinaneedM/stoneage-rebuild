import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "research/recovered/STONEAGE-QUEST-PRIORITY-RAW-SCRIPT-REEXTRACTION-20270102.json"
SOURCE_REPORT = ROOT / "research/recovered/STONEAGE-QUEST-NONSTATION-PRIORITY-REQUEST-ACCEPT-RAW-CONDITIONS-20270102.json"


class PriorityRawScriptReextractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(REPORT.read_text(encoding="utf-8"))
        cls.source_bytes = SOURCE_REPORT.read_bytes()
        cls.source = json.loads(cls.source_bytes)

    def test_parent_archive_and_original_script_files_are_pinned(self):
        self.assertTrue(self.doc["source_archive"]["hash_reverified"])
        self.assertEqual(self.doc["source_archive"]["sha256"], "d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5")
        self.assertEqual(len(self.doc["source_files"]), 14)
        self.assertTrue(self.doc["extraction"]["all_reads_returned_zero"])
        self.assertTrue(self.doc["extraction"]["all_sha256_match_pinned_report"])
        actual = {x["path"]: x["sha256"] for x in self.doc["source_files"]}
        expected = {}
        for edge in self.source["entries"]:
            for role in ("request", "accept"):
                row = edge[role]
                expected[row["script"]] = row["source_file_sha256"]
        self.assertEqual(actual, expected)
        git_blob = hashlib.sha1(b"blob " + str(len(self.source_bytes)).encode() + b"\0" + self.source_bytes).hexdigest()
        self.assertEqual(git_blob, self.doc["source_report"]["git_blob"])

    def test_priority_denominators_and_source_order(self):
        s = self.doc["summary"]
        self.assertEqual((s["priority_edges"], s["unique_target_indices"]), (10, 9))
        self.assertEqual((s["request_accept_edge_records"], s["request_records"], s["accept_records"]), (20, 10, 10))
        self.assertEqual(s["unique_event_blocks"], 19)
        self.assertEqual((s["request_GetItem_last"], s["request_EndSetFlg"]), (10, 0))
        self.assertEqual((s["accept_EndSetFlg_last"], s["accept_GetItem"], s["accept_DelItem"]), (10, 7, 8))
        self.assertEqual(s["accept_order_patterns"], {"GetItem>DelItem>EndSetFlg": 4, "DelItem>GetItem>EndSetFlg": 3, "DelItem>EndSetFlg": 1, "EndSetFlg": 2})

    def test_runtime_semantics_are_not_overclaimed(self):
        limits = self.doc["limits"]
        self.assertTrue(limits["script_declarations_reextracted"])
        self.assertFalse(limits["GetItem_return_value_observed"])
        self.assertFalse(limits["GetItem_failure_branch_observed"])
        self.assertFalse(limits["native_RequestMain_or_AcceptMain_reexecuted"])
        self.assertFalse(limits["automatic_NOWEVENT_write_proven"])
        self.assertFalse(limits["ENDEVENT_persistence_proven"])
        self.assertFalse(limits["task_completion_proven"])


if __name__ == "__main__":
    unittest.main()
