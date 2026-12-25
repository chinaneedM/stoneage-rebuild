"""No private files needed. Exercise both projections and the retained index."""
import json
from pathlib import Path
import unittest

from tools.stoneage_quest_exchange_inputs import (
    INDEX, Case, FOCUS, audit, check_setup, checked, digest, focus_hashes,
    frozen_catalogue, inspect_section, operands, table_audit,
)


def item(n, name, pile=b"", init=b""):
    row = [b""] * 94
    row[0], row[6], row[16], row[17], row[25] = name, init, str(n).encode(), b"789", pile
    return b",".join(row)


def section(condition, *additional):
    lines = ["EventNo:-1", "TYPE:ACCEPT", "EVENT:" + condition,
             "AcceptMsg:withheld", "DelItem:4", "GetItem:5*2", *additional, "EventEnd"]
    block = dict(source_eventno_line=1, source_type_line=2, script_block_ordinal=0,
                 source_section_decoded_cp950_normalized_UTF8_sha256=digest(("\n".join(lines) + "\n").encode()),
                 condition_expression_decoded_cp950_UTF8_sha256=digest(condition.encode()),
                 source_operations=dict.fromkeys(("EventNo", "TYPE", "EVENT", "DelItem", "GetItem"), 1),
                 condition_keywords={"ITEM": 2},
                 item_numeric_refs={"predicate_ITEM": [4, 5], "DelItem": [4], "GetItem": [5]})
    return lines, block


class ExchangeInputs(unittest.TestCase):
    def test_config_and_complete_file_identity(self):
        setup = b"".join(f"ItemSet{n}File = data/itemset.txt # test\n".encode() for n in range(3, 7))
        check_setup(setup)
        for bad in (setup + setup, setup.replace(b"3File", b"2File"), setup.replace(b".txt", b".bak")):
            with self.assertRaises(ValueError):
                check_setup(bad)
        path = Path(__file__).resolve()
        with self.assertRaisesRegex(ValueError, "identity"):
            checked(path.parent, path.name, (path.stat().st_size, "0" * 64))
        with self.assertRaisesRegex(ValueError, "external"):
            checked(path.parent, "../outside", (0, "0" * 64))

    def test_physical_unmarked_and_blank_zero_are_distinct(self):
        raw = b"\r\n".join((item(0, b"#withheld"), item(1, b"withheld", b"0"),
                             item(2, b"withheld", b"1", b"withheld")))
        data = table_audit(raw, {1, 2})
        self.assertEqual((data["physical"], data["unmarked"], data["marked_ids"]), (3, 2, [0]))
        self.assertEqual((INDEX["initfunc"], INDEX["campile"]), (6, 25))
        self.assertEqual(data["physical_counts"]["campile"], {"blank": 1, "0": 1, "1": 1})
        self.assertEqual(data["physical_counts"]["initfunc"], {"blank": 2, "present": 1})
        self.assertEqual(data["items"][1]["sha256"], digest(raw.splitlines()[2]))
        self.assertNotIn("withheld", json.dumps(data))
        for invalid in (0, 99):
            with self.assertRaisesRegex(ValueError, "marked"):
                table_audit(raw, {invalid})

    def test_missing_debit_and_additional_conditions_are_not_interpreted(self):
        lines, b = section("ITEM=4*10&ITEM!=5,DR=7", "KeyWord:withheld", "DelStone:3", "withheld")
        row = inspect_section(lines, b, "missing_detail")
        self.assertEqual(row["predicate_ITEM"], [[1, 4, 10, False], [1, 5, None, True]])
        self.assertEqual((row["DelItem"], row["GetItem"]), ([[4, None]], [[5, 2]]))
        self.assertEqual(row["extra_condition_keys"], ["DR"])
        self.assertEqual(row["extra_fields"], ["DelStone", "KeyWord"])
        self.assertEqual(row["unparsed_lines"], 1)
        self.assertNotIn("withheld", json.dumps(row))
        with self.assertRaisesRegex(ValueError, "fixture"):
            inspect_section(lines, b, Case("", 0, "", "", "", (), (), (5, 2), "", ()))

    def test_reject_drift_ambiguity_and_unknown_fields(self):
        for invalid in ("1*0", "1,", "1*2*3", "EVDEL", "-1", "2x"):
            with self.assertRaisesRegex(ValueError, "operand"):
                operands(invalid)
        lines, b = section("ITEM=4&ITEM!=5")
        with self.assertRaisesRegex(ValueError, "digest"):
            inspect_section([s.replace("5*2", "5*3") for s in lines], b, "held")
        b["item_numeric_refs"]["GetItem"] = [4]
        with self.assertRaisesRegex(ValueError, "IDs"):
            inspect_section(lines, b, "held")
        for extra in ("DelItem:6", "NewAction:7"):
            with self.assertRaises(ValueError):
                inspect_section(*section("ITEM=4&ITEM!=5", extra), "held")

    def test_exact_public_scope_and_focus_item_crosswalk(self):
        _, candidates = audit()
        blocks = {(b["script_path"], b["script_block_ordinal"]): b
                  for b in frozen_catalogue()["source_event_blocks"]}
        self.assertEqual((len(candidates), len({p for p, _ in candidates})), (51, 27))
        refs = {k: {i for ids in blocks[k]["item_numeric_refs"].values() for i in ids}
                for k in candidates}
        self.assertEqual(len(set.union(*refs.values())), 63)
        for q, expected in (("08", 6), ("17", 3), ("28", 2)):
            ids = set.union(*(v for (p, _), v in refs.items() if p in FOCUS[q]))
            self.assertEqual(len(ids), expected)
            self.assertTrue(ids <= set(focus_hashes(q)))


if __name__ == "__main__":
    unittest.main()
