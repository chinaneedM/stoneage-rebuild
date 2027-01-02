import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "research/recovered/STONEAGE-QUEST-GMSV-PE-SECTIONS-REVERIFICATION-20270102.json"

EXPECTED = {
    ".text": ("2a42c0ce1951b0963898e2a5c95be920b8eb3b42bf329b012ba03a6d4ebcd11d", 1024, 1418752),
    ".data": ("f30026ba6ed6212b59cdf580fed718610c70af47f03c6d41ac65f35fc5a5ae95", 1419776, 213504),
    ".rdata": ("c2740af5992a885b4d4ba14c988525ff7fa3b3329e973d87d628a28d6b5c0611", 1633280, 105984),
    ".idata": ("4838a3158456bd0a8eee76a8a666fa67222d5e3b432a87f50906f0b2c64ae0d4", 1739264, 3072),
}


class GmsvPeSectionReverificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(REPORT.read_text(encoding="utf-8"))

    def test_parent_archive_identity(self):
        archive = self.doc["archive"]
        self.assertEqual(archive["bytes"], 361255180)
        self.assertEqual(archive["sha256"], "d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5")
        self.assertTrue(archive["current_full_archive_sha256_verified"])

    def test_gmsv_member_failure_is_not_misrepresented_as_complete(self):
        member = self.doc["member"]
        attempt = self.doc["extraction_attempt"]
        self.assertEqual(member["expected_bytes"], 1897867)
        self.assertEqual(member["rar_header_crc32"], "6e31b63a")
        self.assertEqual(attempt["emitted_bytes"], 1835008)
        self.assertEqual(attempt["missing_tail_bytes"], 62859)
        self.assertEqual(attempt["archive_read_data_result"], -30)
        self.assertFalse(attempt["complete_member"])
        self.assertFalse(member["historical_full_member_sha256_reverified_this_run"])

    def test_all_four_file_backed_sections_match_prior_verified_sections(self):
        rows = {r["name"]: r for r in self.doc["file_backed_sections"]}
        self.assertEqual(set(rows), set(EXPECTED))
        for name, (sha, offset, size) in EXPECTED.items():
            row = rows[name]
            self.assertEqual(row["sha256"], sha)
            self.assertEqual(row["raw_offset"], offset)
            self.assertEqual(row["raw_size"], size)
            self.assertEqual(row["raw_end"], offset + size)
            self.assertLessEqual(row["raw_end"], self.doc["extraction_attempt"]["emitted_bytes"])
            self.assertTrue(row["matches_prior_full_exe_section_receipt"])

    def test_symbol_table_and_dynamic_execution_limits_remain_explicit(self):
        pe = self.doc["pe"]
        q = self.doc["qualification"]
        self.assertEqual(pe["coff_symbol_table_end"] - pe["coff_symbol_table_pointer"], pe["coff_symbol_count"] * 18)
        self.assertEqual(pe["missing_coff_symbol_table_tail_bytes"], 1108)
        self.assertFalse(pe["string_table_available"])
        self.assertTrue(q["all_four_file_backed_pe_sections_reverified_from_current_parent_archive"])
        self.assertFalse(q["complete_gmsv_file_verified"])
        self.assertFalse(q["complete_coff_symbol_table_verified"])
        self.assertFalse(q["native_gmsv_execution_performed"])
        self.assertFalse(q["official_deployment_proven"])


if __name__ == "__main__":
    unittest.main()
