"""Tests for the bounded cross-project work-reuse ledger."""
import json
import pathlib
import unittest
from tools.stoneage_work_reuse_gate import work_key, decide

ROOT = pathlib.Path(__file__).resolve().parents[1]

class WorkReuseLedgerTest(unittest.TestCase):
    def test_all_seeded_keys_and_decisions(self):
        rows = json.loads((ROOT / "research/recovered/STONEAGE-WORK-REUSE-LEDGER-R1.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(rows), 15)
        self.assertEqual(len({r["work_key"] for r in rows}), len(rows))
        for row in rows:
            task = row["task"]
            self.assertEqual(work_key(task), row["work_key"])
            expected = {
                "VERIFIED": "REUSE_VERIFIED_RESULT",
                "BLOCKED": "HOLD_UNTIL_NEW_EVIDENCE",
                "PARTIAL": "RESUME_UNFINISHED_ONLY",
            }[row["status"]]
            self.assertEqual(decide(task, rows), expected)
        self.assertGreaterEqual(sum(r["status"] == "BLOCKED" for r in rows), 2)
        self.assertTrue(any(r["task"]["operation"] == "authenticated_cn85_group_extraction" for r in rows))
        self.assertTrue(any(r["task"]["operation"] == "acquisition_skill_role_audit" for r in rows))
        blocked = next(r for r in rows if r["status"] == "BLOCKED")
        reopened = dict(blocked["task"], reopen_reason="REQUIRED_INDEPENDENT_ACCEPTANCE", reopen_evidence="authorized real-browser replay")
        self.assertEqual(decide(reopened, rows), "REOPEN_REVIEW")

if __name__ == "__main__":
    unittest.main()
