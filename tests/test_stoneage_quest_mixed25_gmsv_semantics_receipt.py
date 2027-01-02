import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "research/recovered/STONEAGE-QUEST-MIXED25-GMSV-STATIC-SEMANTICS-20270102.json"
HELPER = ROOT / "research/recovered/STONEAGE-QUEST-MIXED25-GMSV-FLAG-HELPER-UNICORN-20270102.json"
HELPER_TOOL = ROOT / "tools/stoneage_quest_mixed25_gmsv_flag_helper_probe.py"
RECHECK_TOOL = ROOT / "tools/stoneage_quest_mixed25_gmsv_recheck.py"


class Mixed25GmsvSemanticsReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.static_bytes = STATIC.read_bytes()
        cls.static = json.loads(cls.static_bytes)
        cls.helper_bytes = HELPER.read_bytes()
        cls.helper = json.loads(cls.helper_bytes)

    def test_complete_parent_archive_and_gmsv_member_identity(self):
        archive = self.static["source_archive"]
        member = self.static["member"]
        self.assertTrue(archive["full_archive_sha256_reverified"])
        self.assertEqual(archive["bytes"], 361255180)
        self.assertEqual(archive["sha256"], "d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5")
        self.assertEqual(member["bytes"], 1897867)
        self.assertEqual(member["rar_header_crc32"], "6e31b63a")
        self.assertEqual(member["extracted_crc32"], "6e31b63a")
        self.assertEqual(member["sha256"], "d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00")
        self.assertTrue(member["complete_member_verified"])
        self.assertEqual(self.static["extractor"]["version"], "26.07")
        self.assertEqual(self.static["extractor"]["member_test_result"], "Everything is Ok")

    def test_pe_symbol_and_string_tables_are_complete(self):
        pe = self.static["pe"]
        self.assertEqual(pe["machine_name"], "IMAGE_FILE_MACHINE_I386")
        self.assertEqual(pe["optional_header"], "PE32")
        self.assertEqual(pe["coff_symbol_count"], 5210)
        self.assertEqual(pe["coff_symbol_table_end"], 1836116)
        self.assertTrue(pe["coff_symbol_table_complete"])
        self.assertEqual(pe["string_table_offset"], 1836116)
        self.assertEqual(pe["string_table_length_field"], 61751)
        self.assertTrue(pe["string_table_complete"])
        sections = {row["name"]: row for row in pe["sections"]}
        self.assertEqual(sections[".text"]["sha256"], "2a42c0ce1951b0963898e2a5c95be920b8eb3b42bf329b012ba03a6d4ebcd11d")
        self.assertEqual(sections[".data"]["sha256"], "f30026ba6ed6212b59cdf580fed718610c70af47f03c6d41ac65f35fc5a5ae95")
        self.assertEqual(sections[".rdata"]["sha256"], "c2740af5992a885b4d4ba14c988525ff7fa3b3329e973d87d628a28d6b5c0611")
        self.assertEqual(sections[".idata"]["sha256"], "4838a3158456bd0a8eee76a8a666fa67222d5e3b432a87f50906f0b2c64ae0d4")

    def test_fourteen_priority_npc_source_files_match_crc_and_sha(self):
        rows = self.static["priority_npc_source_files"]
        self.assertEqual(len(rows), 14)
        self.assertTrue(all(row["rar_header_crc32"] == row["extracted_crc32"] for row in rows))
        self.assertTrue(all(row["sha256_matches_prior_raw_condition_receipt"] for row in rows))
        self.assertEqual(len({row["path"] for row in rows}), 14)

    def test_request_and_accept_paths_keep_distinct_return_contracts(self):
        flows = self.static["control_flow"]
        request = flows["request_like_thanksmsg_eventadd"]
        accept = flows["accept_like_thanksmsg_acceptdel"]
        self.assertEqual(request["callee"], "_NPC_EventAdd")
        self.assertEqual(request["return_test"], "0x4aea09 test eax,eax")
        self.assertIn("failure", request["failure_branch"])
        self.assertEqual(accept["callee"], "_NPC_AcceptDel")
        self.assertEqual(accept["return_test"], "0x4ae4b6 test eax,eax")
        item_contract = flows["acceptdel_item_return_contract"]
        self.assertIn("without testing EAX", item_contract["grant"])
        self.assertIn("without testing EAX", item_contract["debit"])
        self.assertIn("static risk inference", flows["eventadditem_failure"]["prior_success_rollback"])

    def test_isolated_native_flag_helpers_match_exact_gmsv(self):
        probe = self.helper
        self.assertEqual(probe["carrier"]["bytes"], 1897867)
        self.assertEqual(probe["carrier"]["sha256"], self.static["member"]["sha256"])
        self.assertEqual(probe["carrier"]["crc32"], self.static["member"]["rar_header_crc32"])
        self.assertEqual(probe["execution"]["engine"], "Unicorn 2.1.4")
        self.assertEqual([row["flag"] for row in probe["results"]], [0, 2, 13, 18, 19, 31, 32, 34, 63])
        self.assertEqual(probe["semantics"]["NOWEVENT_set"], "idempotent OR")
        self.assertEqual(probe["semantics"]["NOWEVENT_setflgcls"], "unconditional XOR toggle")
        self.assertIn("conditionally clears", probe["semantics"]["CleanFlg"])
        gate = probe["execution"]["request_main_gate"]
        self.assertEqual(gate["NOWEVENT_absent_message_mode"], 5)
        self.assertEqual(gate["NOWEVENT_present_message_mode"], 0)
        self.assertFalse(gate["flag_mutations"])

    def test_receipts_bind_to_helper_tool_and_keep_gameplay_limits(self):
        helper_digest = hashlib.sha256(self.helper_bytes).hexdigest()
        tool_digest = hashlib.sha256(HELPER_TOOL.read_bytes()).hexdigest()
        pins = self.static["helper_runtime_probe"]
        self.assertEqual(pins["report_sha256"], helper_digest)
        self.assertEqual(pins["probe_script_sha256"], tool_digest)
        recheck_digest = hashlib.sha256(RECHECK_TOOL.read_bytes()).hexdigest()
        self.assertEqual(self.static["reproducibility"]["static_recheck_tool_sha256"], recheck_digest)
        limits = self.static["limits"]
        self.assertFalse(limits["whole_server_started"])
        self.assertFalse(limits["original_client_started"])
        self.assertFalse(limits["real_player_save_loaded"])
        self.assertFalse(limits["official_early_deployment_identity_authenticated"])
        self.assertFalse(limits["gameplay_verified"])
        helper_limits = self.helper["limits"]
        self.assertFalse(helper_limits["REQUEST_script_execution_flow_executed"])
        self.assertFalse(helper_limits["ACCEPT_script_execution_flow_executed"])
        self.assertFalse(helper_limits["persistence_verified"])
        self.assertFalse(helper_limits["gameplay_verified"])


if __name__ == "__main__":
    unittest.main()
