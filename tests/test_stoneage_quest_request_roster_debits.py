from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import Mock

from tools import stoneage_quest_request_roster_debits as audit


class RosterDebitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.load_report()
        cls.entries = cls.doc["entries"]
        cls.cases = audit._cases()

    def test_six_non_numeric_sections_five_groups_each(self):
        group_counts = Counter((r["script"], r["ordinal"]) for r in self.entries)
        self.assertEqual(group_counts, {(p, i): 5 for p in audit.PATHS for i in (0, 1)})
        self.assertEqual(len(self.entries), 30)
        for case, row in zip(self.cases, self.entries, strict=True):
            for key in ("script", "ordinal", "group", "section"):
                self.assertEqual(row[key], case[key])
            self.assertEqual(row["opening"]["selected"], case["selected"])
            self.assertEqual(row["opening"]["header"], case["header"])
            self.assertEqual(len(case["roster"]) + row["group"], 6)

    def test_cancel_and_confirm_are_independent_forks(self):
        for row in self.entries:
            self.assertEqual(row["decline"], dict(reply=8, selected=None, header=None, stop="return"))
            self.assertEqual(row["decision"], dict(reply=4, selected=row["opening"]["selected"],
                                                   header=[0, 1, 430], stop="return"))
            final = row["confirm"]
            self.assertEqual(final["reply"], 1)
            self.assertEqual(final["selected"], row["opening"]["selected"])
            self.assertEqual(final["returns"]["EventFile"], [row["group"]])

    def test_entry_is_not_a_debit_or_completed_return(self):
        self.assertEqual(self.doc["summary"]["stops"], {"_NPC_PetLvCheckType2": 30})
        self.assertEqual(self.doc["summary"]["accept_entered"], 30)
        self.assertEqual(self.doc["summary"]["accept_returned"], 0)
        self.assertFalse(any(self.doc["limits"].values()))
        for row in self.entries:
            final = row["confirm"]
            self.assertEqual(final["pending"], ["_NPC_AcceptDel"])
            self.assertEqual(final["entered"], dict(AcceptDel=1, EventDelItem=0, EventAddItem=0))
            self.assertNotIn("AcceptDel", final["returns"])
            self.assertNotIn("post", final)
            self.assertFalse(any(final[k] for k in ("ops", "cleared", "retired", "requested", "inserted")))

    def test_message_control_is_a_separate_opening(self):
        row = self.doc["separate_message"]
        self.assertNotIn(row["script"], audit.PATHS)
        self.assertEqual(row["script"] + "#" + str(row["ordinal"]), audit.message.BAIT)
        self.assertEqual(row["input"], [[[5, 2593]], [], [], 5, 20])
        self.assertEqual(row["header"], [0, 4, 231])
        self.assertEqual(row["replies"], [])
        self.assertEqual(row["ops"], [["remove"]])
        self.assertEqual(row["cleared"], [5])
        self.assertEqual(row["post"], [[], [], [], 5, 20])

    def test_reject_extra_response_unknown_service_and_silent_continuation(self):
        probe = Mock()
        with self.assertRaises(ValueError):
            audit._confirm(probe, b"", {}, {}, [0, 12, 235])
        probe.stage.assert_not_called()
        probe.stage.side_effect = ValueError("unreviewed boundary")
        with self.assertRaisesRegex(ValueError, "unreviewed boundary"):
            audit._confirm(probe, b"", {}, {}, [0, 1, 430])
        probe.stage.assert_called_once_with(b"", {}, {}, [0, 1, 430], 1)
        probe.stage.side_effect = None
        with self.assertRaisesRegex(ValueError, "continuation"):
            audit._confirm(probe, b"", {}, {}, [0, 1, 430])

    def test_reject_mixed_keys_fake_effect_or_implied_continuation(self):
        for key, value in (("selected", [0, True]), ("pending", []), ("post", []),
                           ("cleared", [5]), ("stop", "return")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                rows = deepcopy(self.entries)
                rows[0]["confirm"][key] = value
                audit._validate(self.cases, rows)
        rows = deepcopy(self.entries)
        rows[0], rows[1] = rows[1], rows[0]
        with self.assertRaises(ValueError):
            audit._validate(self.cases, rows)

    def test_whole_report_locks_independent_control_and_traces(self):
        for section in ("separate_message", "entries"):
            doc = deepcopy(self.doc)
            if section == "separate_message":
                doc[section]["script"] = audit.PATHS[0]
            else:
                doc[section][0]["trace_sha256"] = "0" * 64
            with self.subTest(section=section), self.assertRaises(ValueError):
                audit.verify(doc)


if __name__ == "__main__":
    unittest.main()
