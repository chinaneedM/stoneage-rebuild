from collections import Counter
from copy import deepcopy
from hashlib import sha256
import unittest
from unittest.mock import Mock, patch

from tools import stoneage_quest_request_message_keywords as audit


class MessageKeywords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(audit, "sources", side_effect=AssertionError("private input")):
            cls.doc = audit.report()
        cls.receipt = audit._load(audit.NAME, audit.BLOB)
        cls.entries = cls.doc["entries"]
        cls.index, cls.targets = audit._scope()

    def test_public_scope_and_complete_controls(self):
        self.assertEqual(len({e["script"] for e in self.entries}), 48)
        self.assertEqual(self.doc["summary"], dict(
            sections=48, groups=48, counts={"selected": 48},
            controls=dict(empty=48, held=48, full=48, extra=48, missing=48, with17=12, with17_empty=12),
            split_controls=5, openings=317, empty_verified=60, changed=192, removed=240, inserted=192, silent=1))
        self.assertEqual(self.doc["entries_sha256"], audit.digest(self.entries))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertLess(len(audit.serialize(self.receipt)), 90000)
        self.assertEqual(self.receipt["columns"], audit.COLUMNS)

    def test_previous_blank_controls_and_current_placement(self):
        for e, (source, _, base) in zip(self.entries, self.targets, strict=True):
            self.assertEqual(e["section"], source["section"])
            self.assertEqual(e["selected"], [e["ordinal"], 1])
            self.assertEqual(e["header"], [0, 4, 231])
            self.assertEqual(e["before"][0], [[5, e["debit_id"]]])
            self.assertEqual(e["post"][0], [[5, e["credit_id"]]])
            self.assertEqual(e["ops"], [["remove"], ["create"], ["insert"]])
            self.assertEqual(e["before"][1:], e["post"][1:])
            for tag, (_, old) in base.items():
                empty = e["controls"]["empty" if tag == "primary" else "with17_empty"]
                self.assertEqual({k: empty[k] for k in old}, old)
                self.assertNotIn(e["ordinal"], empty["checks"])
            if "split_control" in e:
                self.assertEqual(e["split_control"], e["controls"]["empty"])

    def test_full_bag_repeated_reward_and_two_input_units(self):
        for e in self.entries:
            controls = e["controls"]
            held, full, extra = (controls[k] for k in ("held", "full", "extra"))
            self.assertEqual(held["post"][0], [[5, e["credit_id"]], [6, e["credit_id"]]])
            self.assertEqual(len(full["post"][0]), 15)
            self.assertEqual(full["post"][0][1:], full["before"][0][1:])
            self.assertEqual(full["cleared"], [5])
            self.assertEqual(full["inserted"], [5])
            self.assertEqual(extra["cleared"], [5, 6])
            self.assertEqual(extra["inserted"], [5])
            self.assertEqual(extra["post"], e["post"])
            for row in (held, full, extra):
                self.assertEqual(row["credit"], [e["credit_id"]])
                self.assertEqual(row["grant"], 1)
                self.assertEqual(row["before"][1:], row["post"][1:])

    def test_missing_material_and_prior_completion(self):
        alternates = Counter()
        for e in self.entries:
            row = e["controls"]["missing"]
            self.assertEqual(row["before"], row["post"])
            self.assertEqual(row["status"], "redirected")
            self.assertFalse(row["ops"])
            self.assertEqual(row["checks"].count(e["ordinal"]), 1)
            self.assertEqual(row["header"] is None, e["script"] == "sainasu/event/oev_4d")
            if "with17" in e["controls"]:
                prior = e["controls"]["with17"]
                self.assertEqual(prior["selected"][0], 0)
                self.assertIn(17, prior["before"][2])
                self.assertEqual(prior["before"], prior["post"])
                alternates[prior["selected"][1]] += 1
        self.assertEqual(alternates, Counter(range(1, 13)))

    def test_whole_line_binding_and_no_residual_input(self):
        # Synthetic field, unrelated to any private input.
        fake = b"left|right"
        lines = [b"TYPE:MESSAGE", b"EVENT:test", b"KeyWord:" + fake, b"EventEnd"]
        block = dict(source_type_line=1, script_block_ordinal=0,
                     condition_expression_decoded_cp950_UTF8_sha256=sha256(b"test").hexdigest())
        joined = b"|".join(lines)
        self.assertEqual(audit._binding(b"\n".join(lines), joined, block), (fake, b"left"))
        for invalid in (lines + lines[2:3], lines[:2] + lines[3:], [lines[0], b"EVENT:other", *lines[2:]]):
            with self.assertRaises(ValueError):
                audit._binding(b"\n".join(invalid), joined, block)
        probe = Mock()
        probe.start.return_value = ({}, {})
        probe.step.side_effect = ValueError("unverified callback")
        with self.assertRaisesRegex(ValueError, "unverified callback"):
            audit._call(probe, b"", None, fake)
        self.assertEqual(probe.word, b"")
        probe.step.assert_called_once_with(b"", {}, {}, None, None, None)

    def test_invented_backpack_flag_or_scan_is_rejected(self):
        for tag, key, bad in (("extra", "cleared", [5]), ("primary", "ops", []),
                              ("held", "grant", True), ("empty", "header", None),
                              ("full", "inserted", [6]), ("missing", "checks", [0, 0])):
            rows = deepcopy(self.receipt["observations"])
            rows[0][tag][audit.COLUMNS.index(key)] = bad
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                audit._receipt(self.index, self.targets, rows)
        rows = deepcopy(self.receipt["observations"])
        rows[0]["primary"][audit.COLUMNS.index("post")][1].append(17)
        with self.assertRaises(ValueError):
            audit._receipt(self.index, self.targets, rows)


if __name__ == "__main__":
    unittest.main()
