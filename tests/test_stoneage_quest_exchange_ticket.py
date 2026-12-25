"""Exercise the public ticket receipt without a private carrier or user data."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_ticket as tickets
from tools import stoneage_quest_exchange_ticket_probe as probe


class TicketReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = tickets.load_report()
        cls.report = tickets.source_report()
        cls.cases = tickets.verify(cls.data)
        cls.windows = {w["path"]: w for w in cls.data["windows"]}
        cls.city = cls.windows["chatroom/ticket1000"]

    def test_fixed_coverage_and_replay_subset(self):
        self.assertEqual(json.loads(tickets.serialize(self.data)), self.data)
        self.assertFalse(any(self.data["limits"].values()))
        self.assertEqual(self.data["summary"], dict(
            sessions=269, reopened=269, declined=260, prior_repeated=134, random_boundary=4,
            openings=60, unaltered_openings=15, state_changes=104, charged=118,
            paid_failures=10, changed_price=20, charge_without_initial_quote=10,
            repeat_added=9, repeat_no_write=10, paid_lab_samples=36, paid_lab_sites=4))
        self.assertEqual(len(self.cases), 36)
        self.assertEqual({r["map"] for r in self.cases}, {1000, 2000, 3000, 4000})
        for r in self.cases:
            self.assertEqual(r["after"], (r["item"],))
            self.assertEqual(r["price"], r["level"] * 3)
            self.assertNotIn(r["item"], r["before"])

    def test_dr_isolated_and_positive_comparison_controls(self):
        self.assertEqual(len(list(probe.controls())), 12)
        for path, group in self.windows.items():
            checks = group["conditions"]
            if path.endswith("012"):
                self.assertEqual(checks, {})
                continue
            original = checks["original-11"][0]
            self.assertEqual(checks["original-10"], [[[[11], [8], 1, 1]], 1, [0, 1], []])
            self.assertEqual(original, checks["original-12"][0])
            self.assertEqual(original[0], [[11], [8], 1, 0])
            for i, tag in enumerate(("DR<11", "DR=77", "DR=777"), 1):
                self.assertEqual(checks[tag], [[original[i]], -1, [2, 1], [33]])
                self.assertEqual(original[i][1:], [[], 1, 0])
                self.assertEqual(checks[f"match-{i+1}"][1:], [i + 1, [0, i + 1], []])
            self.assertEqual(checks["DR<11"], checks["ZZ<11"])
            self.assertEqual(checks["DR=0"][1], -1)

    @staticmethod
    def row(window, tag):
        return next(r for r in window["rows"] if r[0][0] == tag)

    def test_price_drift_late_input_and_capacity(self):
        for when in (1, 2):
            rise = self.row(self.city, f"rise-{when}")
            self.assertEqual(rise[0][5:8], [[33, 36], [0], 0])
            self.assertEqual(rise[1], ["clear", "balance", "make", "put"])
            self.assertEqual(self.row(self.city, f"fall-{when}")[0][5:8], [[36, 33], [3], 3])
            short = self.row(self.city, f"rise-short-{when}")
            self.assertEqual(short[0][5:8], [[33], [], 33])
            self.assertEqual(short[2][-1], [36])
            self.assertEqual(self.row(self.city, f"free-{when}")[0][5:8], [[33], [], 33])
            self.assertEqual(self.row(self.city, f"charge-{when}")[0][5:8], [[33], [0], 0])
        for tag in ("early-own", "arrives", "full-other", "twelve-35", "loss-1", "loss-2"):
            self.assertEqual(self.row(self.city, tag)[1], [])
        self.assertEqual(self.row(self.city, "last-slot")[0][9:12], [[19], [2597], [19]])
        self.assertEqual(self.row(self.city, "full-old")[0][9], list(range(5, 20)))
        neighbour = self.windows[tickets.CONTROL]
        self.assertEqual(self.row(neighbour, "full-old")[1], [])
        self.assertEqual(self.row(neighbour, "balance-33")[0][-1], [[5, 2521], [6, 2601]])

    def test_failures_and_repeated_final_reply_are_separate_evidence(self):
        for w in self.windows.values():
            if w["conditions"]:
                for tag, end in (("paid-factory", "make"), ("paid-insert", "put")):
                    row, effects, fresh, repeat = self.row(w, tag)
                    self.assertEqual(row[11:14], [[], 0, 1])
                    self.assertEqual(effects[-1], end)
                    self.assertEqual(fresh[-1], [33])
                    self.assertIsNone(repeat)
                row, _, fresh, repeat = self.row(w, "twice")
                self.assertEqual(fresh, [[1, 1], None, []])
                self.assertEqual(repeat, [[1, 1], None, [], row[-1], 33])
            free = self.row(w, "ten" if w["conditions"] else "other")
            self.assertEqual(free[3][2], ["make", "put"])
            self.assertEqual(len(free[3][3]), 2)

    def test_reject_false_read_wrong_effect_and_partial_session(self):
        for field in ("conditions", "order", "repeat", "reopen", "count", "earlier", "type"):
            data = deepcopy(self.data)
            w = data["windows"][0]
            r = self.row(w, "twice")
            if field == "conditions":
                w["conditions"]["original-11"][0][1][1].append(8)
            elif field == "order":
                r[1][:2] = reversed(r[1][:2])
            elif field == "repeat":
                r[3][2].append("balance")
            elif field == "reopen":
                r[2][0] = [2, 1]
            elif field == "count":
                w["rows"].pop()
            elif field == "earlier":
                self.row(w, "paid-insert")[0][11] = [5]
            else:
                r[0][12] = True
            with self.subTest(field=field), self.assertRaises(ValueError):
                tickets.collect(self.report, data["windows"])

    def test_pin_summaries_limits_and_full_private_trace(self):
        with patch.object(tickets, "source_report", return_value=self.report):
            for key in ("limits", "totals", "source", "trace"):
                data = deepcopy(self.data)
                if key == "limits":
                    data["limits"]["dr_meaning"] = True
                elif key == "totals":
                    data["summary"]["paid_lab_samples"] += 1
                elif key == "source":
                    data["sources_sha256"] = "0" * 64
                else:
                    data["windows"][0]["trace_sha256"] = "0" * 64
                with self.subTest(key=key), self.assertRaises(ValueError):
                    tickets.verify(data)

    def test_private_numeric_terms_must_match_before_invocation(self):
        synthetic = (b"GetItem:2601|DelItem:2521,2522,2523,2524|EventEnd|EventEnd|"
                     b"DelStone:LV*3|GetItem:2601|EventEnd")
        probe.verify_terms(self.report, tickets.CONTROL, synthetic)
        for wrong in (b"DelStone:LV*4|GetItem:2601", b"DelStone:LV*3|GetItem:2601*1",
                      b"DelStone:LV*3|DelItem:2521|GetItem:2601", b"GetItem:2601"):
            with self.assertRaises(ValueError):
                probe.verify_terms(self.report, tickets.CONTROL,
                                   synthetic.replace(b"DelStone:LV*3|GetItem:2601", wrong))


if __name__ == "__main__":
    unittest.main()
