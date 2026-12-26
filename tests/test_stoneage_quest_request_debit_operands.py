import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_debit_operands as audit


class DebitOperands(unittest.TestCase):
    def test_literal_order_and_implicit_quantity_are_preserved(self):
        self.assertEqual(audit._parse(b"2534*1,2536"), [[2534, 1], [2536, None]])
        self.assertEqual(audit._parse(b"2417*15"), [[2417, 15]])
        for value in (b"", b"1,", b"1,2*unknown", b"1*1,missing", b"1*"):
            with self.subTest(value=value):
                self.assertIsNone(audit._parse(value))

    def test_full_scope_and_partial_numeric_references(self):
        with patch.object(audit, "checked", side_effect=AssertionError("private read")):
            result = audit.report()
        self.assertEqual((result["files"], result["sections"], result["numeric_terms"]), (198, 442, 738))
        self.assertEqual(result["unresolved_with_numeric_refs"], 5)
        self.assertFalse(any(result["limits"].values()))
        missing = [r for r in result["entries"] if r["terms"] is None]
        self.assertEqual(len(missing), 11)
        self.assertTrue(all(r["form"] == "unresolved" for r in missing))
        self.assertEqual(len(audit.by_section()), 442)

    def test_type_and_end_bound_the_source_line(self):
        block = {"source_type_line": 2, "raw_type": "REQUEST"}
        rows = [b"DelItem:9", b"TYPE:REQUEST", b"DelItem:1*1,2", b"EventEnd", b"DelItem:3"]
        self.assertEqual(audit._section(rows, block), [3, [[1, 1], [2, None]]])
        for variant in (rows[:3], rows[:2]+rows[3:], rows[:3]+rows[2:],
                        rows[:2]+[b"TYPE:REQUEST"]+rows[2:], [b""]+rows):
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                audit._section(variant, block)

    def test_wrong_operand_shape_cannot_authorize_a_debit(self):
        ref = dict(has_noninteger_operation_arguments=[], item_numeric_refs={"DelItem": [1]})
        for bad in (None, [], [[1, True]], [[True, None]], [[1, 0]], [[1, -2]], [[2, None]]):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                audit._kind(ref, bad)
        ref["has_noninteger_operation_arguments"] = ["DelItem"]
        with self.assertRaises(ValueError):
            audit._kind(ref, [[1, None]])

    def test_id_only_equality_does_not_allow_changing_the_quantity(self):
        data = audit._load(audit.NAME, audit.BLOB)
        target, = (row for row in data["rows"] if row[2] == [[2417, 15]])
        target[2][0][1] = None
        with self.assertRaisesRegex(ValueError, "changed debit operands"):
            audit._verify(data)

    def test_duplicate_or_shifted_section_is_rejected(self):
        data = audit._load(audit.NAME, audit.BLOB)
        data["rows"][0] = data["rows"][1]
        with self.assertRaisesRegex(ValueError, "shifted"):
            audit._verify(data)
