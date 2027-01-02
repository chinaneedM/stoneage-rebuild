import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "research/recovered/STONEAGE-QUEST-MIXED25-GMSV-DELIVERY-RETURN-EDGE-UNICORN-20270102.json"
TOOL = ROOT / "tools/stoneage_quest_mixed25_delivery_return_edges.py"


class Mixed25DeliveryReturnEdgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(REPORT.read_text(encoding="utf-8"))

    def test_complete_mixed25_gmsv_identity(self):
        c = self.doc["carrier"]
        self.assertEqual((c["bytes"], c["crc32"], c["sha256"]), (1897867, "6e31b63a", "d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00"))
        self.assertTrue(c["complete_member_verified"])
        self.assertEqual(self.doc["engine"]["version"], "2.1.4")

    def test_thanksmsg_outer_failures_block_flag_progress(self):
        rows = self.doc["results"]
        self.assertEqual(rows["thanksmsg_request_eventadd_failure"]["observed_target"], "0x4ae701")
        self.assertEqual(rows["thanksmsg_accept_acceptdel_failure"]["observed_target"], "0x4ae701")
        for name in ("thanksmsg_request_eventadd_failure", "thanksmsg_accept_acceptdel_failure"):
            self.assertTrue(any(e["event"] == "callee_return_injected" and e["eax"] == 0 for e in rows[name]["events"]))
            self.assertFalse(any(e["event"] == "unexpected_flag_helper" for e in rows[name]["events"]))

    def test_acceptmsg_eventadd_zero_return_is_not_checked_at_callsite(self):
        row = self.doc["results"]["acceptmsg_eventadd_zero_return_unchecked"]
        self.assertEqual(row["observed_target"], "0x4af0e6")
        self.assertEqual(row["events"][-1]["event"], "immediate_post_call_continuation")
        self.assertEqual(row["events"][-1]["eax_after_return"], 0)

    def test_acceptdel_item_helper_zero_returns_continue(self):
        rows = self.doc["results"]
        self.assertEqual(rows["acceptdel_getitem_zero_return_unchecked"]["observed_target"], "0x4b1132")
        self.assertEqual(rows["acceptdel_delitem_zero_return_unchecked"]["observed_target"], "0x4b0f82")
        for name in ("acceptdel_getitem_zero_return_unchecked", "acceptdel_delitem_zero_return_unchecked"):
            self.assertTrue(any(e["event"] == "callee_return_injected" and e["eax"] == 0 for e in rows[name]["events"]))
            self.assertTrue(any(e["event"] == "expected_continuation" for e in rows[name]["events"]))

    def test_exact_caller_instruction_windows_are_pinned(self):
        for row in self.doc["results"].values():
            w = row["caller_window"]
            self.assertEqual(len(bytes.fromhex(w["bytes_hex"])), 16)
            self.assertRegex(w["sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(row["result"], "pass")
        self.assertEqual(self.doc["summary"]["cases"], 5)
        self.assertEqual(self.doc["summary"]["passed"], 5)

    def test_tool_digest_and_gameplay_limits(self):
        self.assertEqual(hashlib.sha256(TOOL.read_bytes()).hexdigest(), self.doc["tool_sha256"])
        for value in self.doc["limits"].values():
            self.assertFalse(value)


if __name__ == "__main__":
    unittest.main()
