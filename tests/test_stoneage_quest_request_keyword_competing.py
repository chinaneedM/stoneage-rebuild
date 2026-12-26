from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import Mock, patch

from tools import stoneage_quest_request_keyword_competing as audit


class KeywordCompeting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(audit, "sources", side_effect=AssertionError("private inputs")):
            cls.doc = audit.report()
        cls.receipt = audit._load(audit.NAME, audit.BLOB)
        cls.cases = audit._cases()
        cls.entries = cls.doc["entries"]

    def test_every_competing_offer_and_material(self):
        self.assertEqual(self.doc["summary"], dict(
            sections=18, groups=72, scripts=6, declined=72, confirmations=72, removed=72, inserted=0,
            counts=dict(service_stop=42, debit_only=30)))
        self.assertEqual(Counter(r["width"] for r in self.entries), {1: 6, 4: 24, 7: 42})
        self.assertEqual(set(Counter(r["before"][0][0][1] for r in self.entries).values()), {3})
        self.assertEqual(audit.digest(self.entries), self.doc["entries_sha256"])
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertLess(len(audit.serialize(self.receipt)), 90000)
        for (key, state, scan, block), row in zip(self.cases, self.entries, strict=True):
            self.assertEqual(key, (row["script"], row["ordinal"], row["group"]))
            self.assertEqual(row["section"], block[audit.endpoints.SECTION])
            self.assertEqual(row["before"], audit._post(state))
            self.assertEqual(row["selected"], [key[1], key[2]])
            self.assertEqual(row["checks"], scan[0]*2)
            self.assertEqual(row["header"], [0, 12, 235])

    def test_decline_is_independent_and_confirmation_follows_430(self):
        for row in self.entries:
            self.assertEqual(row["decline"], dict(reply=8, stop="return", header=None,
                                                  ops=[], post=row["before"]))
            self.assertEqual(row["confirmation"], [0, 1, 430])
            self.assertEqual(row["replies"], [4, 1])
            self.assertEqual(row["ops"], [["remove"]])
            self.assertEqual(row["cleared"], [5])
            self.assertEqual(row["post"], [[], [], [], 1, 20])
            self.assertEqual(row["debit"], 1)
            self.assertEqual(row["credit"], [])
            self.assertEqual(row["inserted"], [])
            self.assertIsNone(row["grant"])

    def test_no_random_result_is_supplied(self):
        self.assertNotIn(audit.RANDOM, audit.offers.OpeningProbe.native_functions)
        for row in self.entries:
            if row["width"] == 7:
                self.assertEqual(row["status"], "service_stop")
                self.assertEqual(row["stop"], "_NPC_RandItemGet")
                self.assertIsNone(row["outer"])
            else:
                self.assertEqual(row["status"], "debit_only")
                self.assertEqual(row["stop"], "return")
                self.assertEqual(row["outer"], 1)

    def test_no_blind_confirmation_or_repeated_window_response(self):
        probe = Mock()
        probe.start.return_value = ({}, {})
        opening = dict(header=audit.OFFER, post=[])
        decline = dict(header=None, post=[], ops=[])
        unexpected = dict(header=[0, 1, 231], post=[])
        with patch.object(audit, "_phase", side_effect=[(opening, {}, {1: 2}),
                                                       (decline, {}, {1: 3}),
                                                       (unexpected, {}, {})]) as step:
            result = audit._trial(probe, b"", None)
            self.assertIsNone(result["final"])
            self.assertEqual(step.call_count, 3)
            self.assertEqual(step.call_args.args[3], {1: 2})
        with patch.object(audit, "_phase", return_value=(unexpected, {}, {})) as step:
            self.assertIsNone(audit._trial(probe, b"", None)["decline"])
            step.assert_called_once()

    def test_unknown_callback_does_not_become_a_random_stop(self):
        probe = Mock()
        probe.step.side_effect = ValueError("unsupported call unknown at boundary")
        with self.assertRaisesRegex(ValueError, "unknown"):
            audit._phase(probe, b"", {}, {}, audit.FINAL, 1)
        probe.step.side_effect = ValueError("unsupported call " + audit.RANDOM + " at boundary")
        with self.assertRaisesRegex(ValueError, "random call boundary"):
            audit._phase(probe, b"", {}, {}, audit.OFFER, 4)

    def test_changed_phase_or_early_item_removal_fails(self):
        trial = self.receipt["trials"][0]
        self.assertEqual(trial["final"]["stop"], audit.RANDOM)
        for phase, field, value in (("open", "ops", [["remove"]]), ("decision", "header", None),
                                    ("decline", "post", [[], [], [], 1, 20]), ("final", "outer", 1),
                                    ("final", "grant", 0), ("final", "cleared", [])):
            bad = deepcopy(trial)
            bad[phase][field] = value
            with self.subTest(phase=phase, field=field), self.assertRaises(ValueError):
                audit._entry(self.cases[0], bad)


if __name__ == "__main__":
    unittest.main()
