"""Public projections cannot turn prompts or visual centres into grants."""
from collections import Counter
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_pending as pending
from tools import stoneage_quest_exchange_pending_probe as probe
from tools import stoneage_quest_exchange_lab as lab


class PendingExchangeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = pending.load_report()
        pending.verify(cls.report)
        cls.by_path = {w["path"]: w for w in cls.report["windows"]}

    def row(self, path, ordinal, tag):
        row, = (r for r in self.by_path[path]["rows"] if r[:2] == [ordinal, tag])
        return dict(zip(pending.COLUMNS, row, strict=True))

    def test_numeric_counts_and_no_promotion(self):
        self.assertEqual(json.loads(pending.serialize(self.report)), self.report)
        self.assertFalse(any(self.report["limits"].values()))
        self.assertEqual(self.report["summary"], dict(
            roster_openings=26, earlier_selected=14, sessions=86, reopened=86, decline_forks=65,
            faults=18, original_sessions=74, inventory_changes=38, switched_into_seven=2,
            switched_to_accept=8, granted_without_clear=4, separator_controls=12,
            separator_grants=4, ack_only=21, changed_before_ack=12, poru=36, poru_issued=22,
            poru_failed_after_clear=6, poru_blocked_space=2))
        ledger = pending.catalogue()
        reviewed = [r for r in ledger["rows"] if "review" in r]
        self.assertEqual(Counter(r["decision"] for r in reviewed),
                         {"ack_only": 3, "centre_only": 3, "no_accept": 1})
        for row in reviewed:
            del row["review"]
        self.assertEqual(ledger, pending.prior_catalogue())
        self.assertEqual(len(ledger["rows"]), 51)
        self.assertEqual((ledger["replay_inputs"], ledger["site_replays"]), (46, 55))

    def test_earlier_condition_controls_are_openings_only(self):
        for path in probe.RANCH:
            tests = {tag: rest for tag, *rest in self.by_path[path]["guards"]}
            self.assertEqual(len(tests), 13)
            self.assertEqual(tests["one-plus-four"][0], [0, 5])
            self.assertEqual(tests["five-without-2590"][0], [1, 1])
            self.assertEqual(tests["other-number"][2], [53])
            self.assertEqual(tests["field-67"][2], [53, 67])
            for tag in ("certificate", "other-number", "field-67", "level-zero", "no-certificate"):
                self.assertEqual(tests[tag][0], [7, 1])

    def test_item_priority_and_changed_final_reply(self):
        self.assertEqual(pending._choose(probe.B, (2590,) * 4 + (2591,) * 2), [6, 1])
        self.assertEqual(pending._choose(probe.C, (2590,) * 4 + (2591,)), [7, 1])
        for n in (6, 8):
            for when in (1, 2):
                r = self.row(probe.B, 7, f"shift-{when}-{n}")
                self.assertEqual(r["selected"], [[7, 1]] * when + [[n, 1]] * (3 - when))
                self.assertEqual((r["cleared"], r["requested"], r["granted"]), ([], [2592], 1))
            self.assertIsNone(self.row(probe.B, n, "into-seven")["accepted"])
            for fault in ("factory", "insert"):
                r = self.row(probe.B, 7, f"shift-{n}-{fault}")
                self.assertEqual((r["accepted"], r["granted"], r["inserted"]), (1, 0, []))
        self.assertEqual(self.row(probe.B, 7, "lost-1")["reopen"], [[-1, -1], None, "_rand"])

    def test_ack_does_not_rescan_until_reopened(self):
        for n in (6, 7, 8):
            r = self.row(probe.C, n, "message-1")
            self.assertEqual(r["selected"], [[n, 1], None])
            self.assertEqual(r["reopen"], [[9, 2], [0, 4, 231], "return"])
            self.assertFalse(r["decline_checked"])
            self.assertIsNone(r["accepted"])
        for path in probe.RANCH:
            for n in probe.TARGETS[path]:
                self.assertIsNone(self.row(path, n, "same")["accepted"])
                control = self.row(path, n, "separator-ok")
                self.assertEqual(control["cleared"], [])
                self.assertEqual(control["requested"], [2592])
                self.assertEqual(control["granted"], 1)
                self.assertEqual(self.row(path, n, "separator-insert")["inserted"], [])

    def test_poru_capacity_priority_and_failure(self):
        self.assertEqual(self.row(probe.BOY, 0, "reverse-all")["cleared"], [10, 9, 8, 7, 6, 5])
        self.assertEqual(self.row(probe.BOY, 0, "switch-2")["selected"][-1], [0, 6])
        first = self.row(probe.MARY, 0, "both-reversed")
        self.assertEqual(first["reopen"][0], [1, 1])
        self.assertEqual(first["post"], [[5, 18561], [6, 18558], [7, 18558]])
        for tag in ("one-free-after-clear", "other-remains"):
            r = self.row(probe.MARY, 0, tag)
            self.assertEqual((r["capacity"], r["cleared"], r["requested"]), (0, [], []))
        self.assertEqual(self.row(probe.MARY, 0, "two-free-after-clear")["inserted"], [18, 19])
        self.assertEqual(self.row(probe.MARY, 0, "factory")["post"], [])
        self.assertEqual(self.row(probe.MARY, 1, "switch-1")["requested"], [18558, 18558])

    def test_mutated_observations_are_not_replayable(self):
        for mode in ("guards", "inputs", "order", "missing", "grant", "bool", "reopen", "amount"):
            data = deepcopy(self.report["windows"])
            first = data[0]["rows"][0]
            if mode == "guards":
                data[0]["guards"][0][1] = [0, 1]
            elif mode == "inputs":
                data[0]["inputs_sha256"] = "0" * 64
            elif mode == "order":
                data.reverse()
            elif mode == "missing":
                data[2]["rows"].pop()
            elif mode == "grant":
                first[7] = 1
            elif mode == "bool":
                first[4] = 1
            elif mode == "reopen":
                first[-1][0] = [6, 1]
            else:
                data[3]["rows"][0][9].pop()
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                pending._windows(data)

    def test_trace_and_ledger_are_pinned(self):
        for key in ("trace", "ledger"):
            data = deepcopy(self.report)
            if key == "trace":
                data["windows"][0]["trace_sha256"] = "0" * 64
            else:
                data["catalogue"]["reviewed"][0]["new_replays"] = 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                pending.verify(data)

    def test_all_original_ranch_inputs_block_after_reload(self):
        counts = Counter()
        save = lab.LocalFilesystemPersistenceStore.save

        def record(store, slot, payload):
            counts[store.root] += 1
            return save(store, slot, payload)

        with patch.object(lab.LocalFilesystemPersistenceStore, "save", record):
            report = pending.ranch_lab()
        self.assertEqual(report["status"], {"no_accept": 13, "ack_only": 130, "debit_conflict": 117})
        self.assertEqual(report["reopened"], 260)
        self.assertEqual(report["committed"], 0)
        self.assertEqual(Counter(counts.values()), {1: 260})
        self.assertFalse(any(root.exists() for root in counts))


if __name__ == "__main__":
    unittest.main()
