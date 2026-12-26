import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import stoneage_quest_request_random_operands as audit


def source_block(lines):
    return dict(script_path="example", source_eventno_line=1, source_type_line=2,
                event_number=-1, raw_type="ACCEPT",
                **{audit.SECTION: audit.digest(("\n".join(lines) + "\n").encode())})


class RandomOperands(unittest.TestCase):
    def test_pinned_projection_needs_no_private_files(self):
        with patch.object(audit, "checked", side_effect=AssertionError("private read")):
            result = audit.report()
        self.assertEqual(result["summary"], dict(
            sections=50, files=33, forms=dict(exact=10, reordered=14, repeated=26),
            source_positions=960, numeric_positions=959, empty_positions=1,
            repeated_positions=241, catalogue_positions=718, distinct_ids=328))
        self.assertFalse(any(result["limits"].values()))
        rows = result["entries"]
        self.assertEqual(len({r["section"] for r in rows}), 50)
        self.assertEqual(len({r["argument_sha256"] for r in rows}), 34)
        self.assertEqual(sum(r["kind"] == "MESSAGE" for r in rows), 4)
        for row in rows:
            self.assertEqual(sorted(set(row["slots"]) - {None}), row["catalogue_ids"])

    def test_distinguish_repeated_ids_from_empty_fields(self):
        rows = audit.by_section()
        empty, = [key for key, row in rows.items() if row["empty_positions"]]
        self.assertEqual(empty, ("quiz/equiz_03", 0))
        self.assertEqual(rows[empty]["empty_positions"], [2])
        self.assertIsNone(rows[empty]["slots"][1])
        self.assertEqual(len(rows[empty]["slots"]), 13)
        self.assertFalse(rows[empty]["repeated_positions"])
        repeated = rows["jaruga/event/oev_0", 2]
        self.assertEqual(repeated["repeated_positions"], [3, 5])
        self.assertEqual(repeated["slots"][1::2], repeated["slots"][2::2])
        same = rows["jaruga/event/oev_ed1", 2]
        self.assertEqual(repeated["argument_sha256"], same["argument_sha256"])
        self.assertNotEqual(repeated["section"], same["section"])

    def test_section_boundaries_and_digest(self):
        lines = ["EventNo:-1", "TYPE:ACCEPT", "GetRandItem:2,,4,2", "EventEnd"]
        block = source_block(lines)
        self.assertEqual(audit._section(lines + ["GetRandItem:7"], block),
                         [3, [2, None, 4, 2], audit.digest(b"2,,4,2")])
        variants = [lines[:-1], lines[:2] + lines[3:], lines[:2] + lines[2:3] + lines[2:],
                    lines[:2] + ["TYPE:MESSAGE"] + lines[2:], lines[:2] + ["EventNo:1"] + lines[2:],
                    ["EventNo:1"] + lines[1:], [""] + lines, lines[:2] + ["GetRandItem:"] + lines[3:],
                    lines[:2] + ["GetRandItem:2,4*2"] + lines[3:]]
        for bad in variants:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                audit._section(bad, source_block(bad))
        with self.assertRaisesRegex(ValueError, "section digest"):
            audit._section(lines[:2] + ["GetRandItem:4,,2,2"] + lines[3:], block)

    def test_private_path_checks_pin_and_exports_only_numeric_projection(self):
        lines = ["EventNo:-1", "TYPE:ACCEPT", "unused-private-marker", "GetRandItem:3,2,3", "EventEnd"]
        raw = ("\r\n".join(lines) + "\r\n").encode()
        scope = {7: source_block(lines)}, {"example": (len(raw), audit.digest(raw))}
        with tempfile.TemporaryDirectory() as temp, patch.object(audit, "_scope", return_value=scope):
            path = Path(temp) / "data/npc/example"
            path.parent.mkdir(parents=True)
            path.write_bytes(raw)
            doc = audit._measure(temp)
            self.assertEqual(doc["rows"], [[7, 4, [3, 2, 3], audit.digest(b"3,2,3")]])
            self.assertNotIn("unused-private-marker", audit.serialize(doc))
            path.write_bytes(raw.replace(b"3,2,3", b"2,3,3"))
            with self.assertRaisesRegex(ValueError, "identity"):
                audit._measure(temp)

    def test_reject_invalid_projection_even_if_equal_as_python_numbers(self):
        for slots in ([True], [1.0], [0], [-1], ["1"], [], [None], (1,)):
            with self.subTest(slots=slots), self.assertRaises(ValueError):
                audit._positions(slots, [1], audit.digest(b"1"))
        with self.assertRaisesRegex(ValueError, "candidate IDs"):
            audit._positions([1, 3], [1, 2], audit.digest(b"1,3"))

    def test_id_sets_cannot_authorize_order_multiplicity_or_empty_changes(self):
        for change in ("order", "repeat", "empty", "digest"):
            doc = audit._load(audit.NAME, audit.BLOB)
            if change == "empty":
                slots = next(row[2] for row in doc["rows"] if None in row[2])
                slots.remove(None)
            else:
                row = next(r for r in doc["rows"] if len(set(r[2])) < len(r[2]))
                slots = row[2]
                if change == "repeat":
                    slots[:] = list(dict.fromkeys(slots))
                else:
                    slots.reverse()
                if change == "digest":
                    row[3] = audit.digest(",".join(map(str, slots)).encode())
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._verify(doc)

    def test_duplicate_section_and_wrong_line_are_rejected(self):
        for change in ("duplicate", "shift", "line"):
            doc = audit._load(audit.NAME, audit.BLOB)
            if change == "duplicate":
                doc["rows"][0] = doc["rows"][1]
            elif change == "shift":
                doc["rows"][0][0] += 1
            else:
                doc["rows"][0][1] += 1
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._verify(doc)
