from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import Mock, patch

from tools import stoneage_quest_request_message_special as audit


class MessageSpecial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(audit, "sources", side_effect=AssertionError("private inputs")):
            cls.doc = audit.report()
        cls.index, table = audit.index.collect()
        blocks, _ = audit.index._sources(audit.frozen_catalogue())
        cls.targets = audit._targets(table, blocks)
        cls.entries = cls.doc["entries"]
        cls.by_key = {(r["script"], r["ordinal"], r["group"]): r for r in cls.entries}

    def test_every_group_or_unparsed_section_once(self):
        self.assertEqual(self.doc["summary"], dict(
            sections=19, scripts=18, parsed_sections=14, groups=19,
            counts=dict(selected=18, redirected=1, held=4, service_stop=1),
            selected_sections=13, selected_headers=17, empty_counts=dict(no_match=11, redirected=8),
            empty_flag_rewrites=4))
        self.assertEqual(len(self.by_key), 24)
        self.assertEqual(self.doc["entries_sha256"], audit.digest(self.entries))
        self.assertFalse(any(self.doc["limits"].values()))
        for (p, n, j), r in self.by_key.items():
            source = self.targets[p, n]
            self.assertEqual(source["group"], "no_item_operation")
            self.assertEqual(r["section"], source["section"])
            self.assertEqual(j is None, not source["group_sizes"])

    def test_selected_without_header_and_redirected_offer(self):
        silent = self.by_key[audit.SHARED, 4, 1]
        self.assertEqual(silent["status"], "selected")
        self.assertIsNone(silent["header"])
        self.assertEqual(silent["accept_del"], [1])
        self.assertEqual(silent["ops"], [])
        diverted = self.by_key[audit.SHARED, 5, 1]
        self.assertEqual(diverted["status"], "redirected")
        self.assertEqual(diverted["selected"], [1, 1])
        self.assertEqual(diverted["header"], [0, 12, 235])
        self.assertEqual(diverted["accept_del"], [])

    def test_empty_roster_has_independent_flag_calls(self):
        calls = Counter()
        for row in self.entries:
            if row["group"] is None:
                continue
            self.assertFalse(row["ops"])
            self.assertEqual(row["pet_reads"], 6)
            empty = row["empty"]
            self.assertEqual(empty["pet_reads"], 0)
            for op, number in empty["ops"]:
                self.assertEqual(op, "take")
                self.assertIn(number, row["input"][1])
                self.assertEqual(empty["status"], "redirected")
                calls[number] += 1
        self.assertEqual(calls, {55: 2, 57: 2})

    def test_pet_opening_does_not_supply_a_response_or_allow_a_substitute(self):
        for row in self.entries:
            if row["group"] is None:
                continue
            key = row["script"], row["ordinal"], row["group"]
            party = deepcopy(row["roster"])
            party[0][0] += 1
            for label, value in (("roster", party), ("input", []), ("accept_del", [True]),
                                 ("replies", [4]), ("post", row["input"]), ("trace_sha256", "0"*64)):
                with self.subTest(owner=key, field=label), self.assertRaises(ValueError):
                    audit._check_pet(*key, dict(row, **{label: value}))
            with self.assertRaises(ValueError):
                audit._check_pet(key[0], key[1], True, row)
        self.assertEqual(len(audit._pet_rows()), 19)

    def test_unparsed_rows_never_get_a_branch(self):
        held = {(p, n) for (p, n, j), r in self.by_key.items() if r["status"] == "held"}
        self.assertEqual(held, audit.index.MALFORMED)
        for p, n in held:
            row = self.by_key[p, n, None]
            self.assertIsNone(row["stop"])
            self.assertNotIn("input", row)
        time = self.by_key[(*audit.index.TIME, None)]
        self.assertEqual(time["stop"], "_RealTimeToLSTime")
        self.assertEqual(time["clock"]["checks"], [0, 1, 2, 3])
        self.assertEqual(time["clock"]["returns"], [-1, -1, -1])
        self.assertIsNone(time["selected"])
        self.assertIsNone(time["header"])

    def test_source_and_observation_changes_fail_closed(self):
        for change in ("group", "section", "notice", "clock", "roster"):
            rows = deepcopy(self.entries)
            first = next(r for r in rows if r["group"] == 1)
            if change == "group":
                first["group"] = True
            elif change == "section":
                first["section"] = "0"*64
            elif change == "notice":
                next(r for r in rows if r["reason"] == "selection_without_window")["header"] = [0, 4, 231]
            elif change == "clock":
                next(r for r in rows if "clock" in r)["clock"]["returns"].append(-1)
            else:
                next(r for r in rows if r.get("empty", {}).get("ops"))["empty"]["ops"] = []
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._package(self.index, self.targets, rows)

    def test_no_unknown_callback_or_leaked_roster(self):
        probe = Mock()
        probe.start.return_value = ({}, {})
        probe.step.side_effect = ValueError("unknown callback")
        with self.assertRaisesRegex(ValueError, "unknown callback"):
            audit._opening(probe, b"", [1, 1], audit.Start(), ((74, 0, 1),))
        self.assertEqual(probe.roster, ())
        probe.step.assert_called_once_with(b"", {}, {}, None, None, None)


if __name__ == "__main__":
    unittest.main()
