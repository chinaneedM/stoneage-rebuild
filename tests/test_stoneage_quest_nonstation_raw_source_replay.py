import hashlib
import unittest
import json
from tempfile import TemporaryDirectory
from pathlib import Path

from tools import stoneage_quest_nonstation_raw_source_replay as audit


class RawSourceReplayParserTests(unittest.TestCase):
    def test_event_block_ordinals_condition_hash_and_action_order(self):
        source = (
            "EventNo:27\n"
            "TYPE:ACCEPT\n"
            "EVENT:ITEM=2533&ENDEV!=27\n"
            "GetItem:2527\n"
            "DelItem:2533\n"
            "EndSetFlg:27\n"
            "EventEnd\n"
            "TYPE:MESSAGE\n"
            "EVENT:NOWEV=27\n"
            "NomalWindowMsg:dummy\n"
            "EventEnd\n"
            "EventNo:11\n"
            "TYPE:ACCEPT\n"
            "EVENT:ENDEV=10&NOWEV=11&ITEM=2420\n"
            "GetItem:1052\n"
            "DelItem:2420\n"
            "EndSetFlg:11,12\n"
            "Charm:1\n"
            "EventEnd\n"
        ).encode("cp950")
        rows = audit.parse_event_blocks(source)
        self.assertEqual([row["ordinal"] for row in rows], [0, 1, 2])
        self.assertEqual(rows[0]["event_number"], 27)
        self.assertEqual(rows[0]["raw_type"], "ACCEPT")
        self.assertEqual(rows[0]["condition_sha256"],
                         hashlib.sha256("ITEM=2533&ENDEV!=27".encode()).hexdigest())
        self.assertIsNone(rows[1]["event_number"])
        self.assertEqual(rows[1]["raw_type"], "MESSAGE")
        self.assertEqual(rows[2]["event_number"], 11)
        self.assertEqual([row["operation"] for row in rows[2]["actions"]],
                         ["GetItem", "DelItem", "EndSetFlg", "Charm"])
        self.assertEqual(rows[2]["end_set_flags"], [11, 12])
        self.assertEqual(rows[2]["item_action_ids"], {"GetItem": [1052], "DelItem": [2420]})

    def test_selected_group_condition_evaluation_supported_fields(self):
        state = ([[5, 2533]], [], [], 31, 20)
        result = audit.evaluate_condition("ITEM=2533&ENDEV!=27&LV>30", state, 1)
        self.assertEqual(result["selected_group_result"], "PASS")
        failed = audit.evaluate_condition("ITEM=2533&ENDEV=27", state, 1)
        self.assertEqual(failed["selected_group_result"], "FAIL")
        unknown = audit.evaluate_condition("ITEM=2533&PET>0-1", state, 1)
        self.assertEqual(unknown["selected_group_result"], "PARTIAL_UNKNOWN")
        self.assertEqual(unknown["alternatives"][0]["atoms"][1]["reason"], "unsupported field")

    def test_condition_group_selection_is_not_silently_rebased(self):
        state = ([[5, 2533]], [], [27], 31, 20)
        result = audit.evaluate_condition("ITEM=2533,ENDEV=27", state, 2)
        self.assertEqual(result["selected_group"], 2)
        self.assertEqual(result["selected_group_result"], "PASS")
        outside = audit.evaluate_condition("ITEM=2533", state, 2)
        self.assertEqual(outside["selected_group_result"], "GROUP_OUT_OF_RANGE")

    def test_item_quantities_are_not_extra_ids_and_unknown_spelling_is_not_deletion(self):
        block, = audit.parse_event_blocks(
            b"EventNo:7\nTYPE:ACCEPT\nGetItem:987*1,400*2\nelItem:400*1\nEventEnd\n")
        self.assertEqual(block["item_action_ids"], {"GetItem": [987, 400]})
        self.assertEqual(block["actions"][0]["terms"], [[987, 1], [400, 2]])
        self.assertEqual(block["unmapped_lines"][0]["line"], 4)
        self.assertNotIn("DelItem", block["action_counts"])

    def test_empty_groups_preserve_indices_and_private_text_is_not_emitted(self):
        state = ([], [], [], 31, 20)
        for expression, group in (("LV=31,,LV>20", 2), ("LV=31&", 1), ("ITEM=17*0", 1),
                                  ("PRIVATE_PHRASE", 1), ("VALUE17=20", 1)):
            result = audit.evaluate_condition(expression, state, group)
            self.assertEqual(result["selected_group_result"], "PARTIAL_UNKNOWN")
            self.assertNotIn("PRIVATE_PHRASE", json.dumps(result))

    def test_reject_crossed_blocks_and_changed_archive(self):
        for source in (b"TYPE:MESSAGE\nTYPE:ACCEPT\nEventEnd\n",
                       b"TYPE:ACCEPT\nEventNo:9\nTYPE:MESSAGE\nEventEnd\n", b"TYPE:ACCEPT"):
            with self.assertRaises(ValueError):
                audit.parse_event_blocks(source)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "unrelated.zip"
            path.write_bytes(b"other")
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                audit.replay(path)

    def test_full_section_hash_includes_unstripped_body_not_preamble(self):
        section = "EventNo:3\nTYPE:ACCEPT\nEVENT:LV=1\n  Extra:synthetic  \nEventEnd\n"
        raw = ("# preamble\n" + section).replace("\n", "\r\n").encode("cp950")
        block, = audit.parse_event_blocks(raw)
        self.assertEqual(block["section_sha256"], hashlib.sha256(section.encode()).hexdigest())
        self.assertEqual(block["start_line"], 2)
        self.assertNotIn("synthetic", json.dumps(block))

    def test_missing_identity_fields_are_not_fabricated(self):
        source = b"TYPE:MESSAGE\nEventEnd\n"
        rows = audit.parse_event_blocks(source)
        self.assertIsNone(rows[0]["event_number"])
        self.assertEqual(rows[0]["raw_type"], "MESSAGE")
        self.assertEqual(rows[0]["condition"], "")


if __name__ == "__main__":
    unittest.main()
