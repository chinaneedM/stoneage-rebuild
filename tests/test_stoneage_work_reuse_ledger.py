"""Verify initial work-reuse ledger keys and bounded decisions."""
import json
import pathlib
import unittest
from tools.stoneage_work_reuse_gate import work_key, decide

ROOT = pathlib.Path(__file__).resolve().parents[1]

class WorkReuseLedgerTest(unittest.TestCase):
    def test_seed(self):
        rows = json.loads((ROOT / "research/recovered/STONEAGE-WORK-REUSE-LEDGER-R1.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 4)
        self.assertEqual(len({r["work_key"] for r in rows}), 4)
        for row in rows:
            task = row["task"]
            self.assertEqual(work_key(task), row["work_key"])
            expected = "REUSE_VERIFIED_RESULT" if row["status"] == "VERIFIED" else "HOLD_UNTIL_NEW_EVIDENCE"
            self.assertEqual(decide(task, rows), expected)
        self.assertEqual(sum(r["status"] == "BLOCKED" for r in rows), 1)
        self.assertEqual(decide(dict(rows[1]["task"], reopen_reason="REQUIRED_INDEPENDENT_ACCEPTANCE", reopen_evidence="authorized owner browser test"), rows), "REOPEN_REVIEW")
