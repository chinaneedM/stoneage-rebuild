"""Coverage, priority and negative controls for the last 24 sections."""
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_remaining as m
from tools import stoneage_quest_exchange_remaining_probe as probe
from tools.stoneage_quest_exchange_audit import ROOT, REC


class RemainingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = m.load_report()
        cls.rows = {w["path"]: {r[0]: m._fields(r) for r in w["rows"]} for w in cls.data["windows"]}

    def test_identity_and_total_catalogue(self):
        self.assertEqual((ROOT / REC / m.NAME).read_bytes(), (m.serialize(self.data) + "\n").encode())
        self.assertEqual(len(m.verify(self.data)), 31)
        self.assertEqual(len(self.rows), 15)
        self.assertTrue(all(r["inserted_same_selection"] for r in self.data["sections"]))
        self.assertEqual(self.data["summary"], {
            "inputs": 239, "initial_target": 197, "declines": 217, "inserted": 137,
            "failed": 47, "partial": 3, "failed_after_charge": 10, "failed_after_debit": 39,
            "decisions": {"unresolved_dr": 5, "currency": 4, "observed_bag_only": 9,
                          "centre_only": 3, "debit_conflict": 3},
            "replay_inputs": 28, "site_replays": 31})
        combined = m.catalogue()
        self.assertEqual(Counter(r["evidence"] for r in combined["rows"]),
                         {"site_checks": 22, "handoff": 5, "remaining": 24})
        self.assertEqual(combined["counts"], {"ack_only": 3, "centre_only": 3, "currency": 4,
                         "debit_conflict": 21, "no_accept": 1, "observed_bag_only": 14, "unresolved_dr": 5})
        self.assertEqual((combined["replay_inputs"], combined["site_replays"]), (46, 55))
        self.assertFalse(any(combined["limits"].values()))

    def test_level_and_cost_boundaries_with_neighbour(self):
        for i, suffix in enumerate(("1000", "2000", "3000", "4000", "110")):
            rows = self.rows["chatroom/ticket" + suffix]
            missed, exact, over = [rows[f"balance-{n}"] for n in (32, 33, 34)]
            self.assertEqual(rows["ten"]["selection"][0], [0, 1])
            self.assertEqual(rows["eleven-own"]["selection"], [[1, 1]])
            self.assertEqual(rows["arrives"]["selection"], [[2, 1], [2, 1], [1, 1]])
            self.assertEqual(missed["masks"], [12, 1, 1])
            self.assertEqual((missed["requested"], missed["cleared"], missed["writes"]), ([], [], []))
            self.assertEqual((exact["gold"], over["gold"]), (0, 1))
            self.assertEqual((exact["prices"], rows["twelve"]["prices"]), ([33, 33], [36, 36]))
            self.assertEqual(exact["requested"], [2597 + i])
            self.assertEqual(exact["cleared"], [5] if i < 4 else [])
            for label in ("paid-factory", "paid-insert"):
                failed = rows[label]
                self.assertEqual((failed["gold"], failed["grant"], failed["outer"]), (0, 0, 1))
                self.assertFalse(failed["inserted"])
        self.assertFalse(any(r["path"].endswith("ticket110") and r["ordinal"] == 2
                             for r in self.data["sections"]))

    def test_positive_level_ticket_does_not_require_old_ticket(self):
        for i in range(1, 5):
            rows = self.rows[f"chatroom/ticket{i}012"]
            self.assertEqual(rows["empty"]["requested"], [2520 + i])
            self.assertFalse(rows["zero"]["requested"])
            self.assertEqual(rows["own"]["post"], [[5, 2520 + i], [6, 2520 + i]])
            self.assertEqual(rows["all-other"]["cleared"], list(range(5, 14)))
            self.assertEqual(rows["mixed"]["cleared"], [5, 7])
            self.assertEqual(rows["factory"]["post"], [])
        self.assertEqual(self.rows["chatroom/ticket110"]["all-other"]["cleared"], [5, 6, 7, 8])

    def test_keyword_and_other_item_precedence(self):
        rows = self.rows[m.SINK]
        self.assertEqual(rows["silent"]["selection"], [[4, 1], None])
        for index in (1, 2, 3):
            for mode in ("single", "late"):
                row = rows[f"{mode}-{index}"]
                self.assertEqual(row["selection"], [[index, 1]] * 3)
                self.assertEqual(row["post"], [[5, 2708 + index]])
            self.assertFalse(rows[f"removed-{index}"]["requested"])
        for i in range(2709, 2719):
            row = rows[f"excluded-{i}"]
            self.assertEqual(row["selection"], [[0, i - 2708]] * 3)
            self.assertEqual((row["writes"], row["requested"], row["post"]), ([1248], [], [[6, i]]))

    def test_certificate_exchange_is_distinct_from_first_issue(self):
        for path, (old, new) in m.SWAPS.items():
            rows = self.rows[path]
            self.assertEqual(rows["empty"]["selection"], [[0, 1]] * 3)
            self.assertEqual(rows["other"]["selection"], [[1, 1]] * 3)
            self.assertEqual(rows["removed"]["selection"], [[1, 1], [1, 1], [0, 1]])
            self.assertEqual(rows["other"]["post"], [[5, new]])
            self.assertEqual(rows["full"]["cleared"], list(range(5, 20)))
            self.assertEqual(rows["both"]["post"], [[5, old], [6, new]])
            self.assertEqual(rows["arrives"]["requested"], [])
            self.assertEqual(rows["reverse"]["stop"], "_rand")

    def test_centre_only_and_alternative_branch(self):
        boy, mary = self.rows[m.BOY], self.rows[m.MARY]
        for n in range(2248, 2254):
            self.assertEqual(boy[str(n)]["selection"], [[0, n - 2247]] * 3)
        self.assertEqual(boy["mixed"]["cleared"], [6, 7, 5, 8])
        self.assertEqual(boy["mixed"]["post"], [[5, 2414]])
        self.assertEqual(mary["18562"]["requested"], [18558, 18558])
        self.assertEqual(mary["18561"]["requested"], [18558])
        self.assertEqual(mary["last-space"]["check"], 0)
        self.assertEqual(mary["reverse"]["cleared"], [6])
        self.assertTrue(all(not r["sites"] for r in self.data["sections"] if r["path"].startswith("poru/")))

    def test_partial_multi_grant_when_one_slot_short(self):
        rows = self.rows[m.MULTI]
        for n, award in [(2434, [2437, 11872, 11872, 11863]), (2433, [2436, 11873, 11863]),
                         (2432, [2435, 11874, 11863])]:
            self.assertEqual(rows[str(n)]["requested"], award)
            self.assertFalse(rows[str(n)]["cleared"])
            count = 16 - len(award)
            short = rows[f"size-{n}-{count}"]
            self.assertEqual((short["check"], short["grant"], short["outer"]), (1, 0, 1))
            self.assertEqual(short["inserted"], list(range(count + 5, 20)))
            self.assertEqual(rows[f"size-{n}-{count-1}"]["grant"], 1)
            self.assertEqual(rows[f"size-{n}-{count+1}"]["check"], 0)
        self.assertEqual(rows["changed"]["selection"], [[2, 1], [2, 1], [0, 1]])

    def test_only_complete_canonical_samples(self):
        pairs = m.replay_candidates()
        self.assertEqual(Counter(k for _, k in pairs), {0: 25, 1: 2, 2: 2, 3: 2})
        self.assertEqual(len({(s.path, s.ids, k) for s, k in pairs}), 28)
        self.assertTrue(all(s.ids and s.outcome.grant == 1 and s.outcome.branch == 1 for s, _ in pairs))
        self.assertFalse(any(s.path in (m.BOY, m.MARY, m.MULTI) for s, _ in pairs))
        path = m.SINK
        inp = next(v for v in m.vectors(path) if v.tag == "single-1")
        row = self.rows[path][inp.tag]
        for edit in [dict(level=2), dict(keyword=2), dict(late_word=3), dict(gold=98), dict(failure="insert")]:
            self.assertFalse(m._eligible(path, replace(inp, **edit), row))

    def test_reject_modified_inputs_scans_and_receipt(self):
        for k, value in (("requested", [2598]), ("gold", 0), ("grant", True), ("selection", [[0, 1]])):
            edited = deepcopy(self.data)
            edited["windows"][0]["rows"][0][m.COLUMNS.index(k)] = value
            with self.assertRaisesRegex(ValueError, "projection drift"):
                m.verify(edited)
        for field in ("inputs_sha256", "trace_sha256"):
            edited = deepcopy(self.data)
            edited["windows"][0][field] = "0" * 64
            with self.assertRaises(ValueError):
                m.verify(edited)
        edited = deepcopy(self.data)
        edited["sections"][0]["decision"] = m.REPLAY
        with self.assertRaisesRegex(ValueError, "decision"):
            m.verify(edited)
        with TemporaryDirectory() as tmp, patch.object(probe, "symbols") as disassembly:
            (Path(tmp) / "gmsv.exe").write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "identity"):
                probe.sources(tmp, {})
            disassembly.assert_not_called()


if __name__ == "__main__":
    unittest.main()
