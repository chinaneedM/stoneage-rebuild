from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tools import stoneage_quest_request_minus_exceptions as audit


class MinusExceptions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(audit, "sources", side_effect=AssertionError("private input")), \
                patch.object(audit, "symbols", side_effect=AssertionError("private probe")):
            cls.doc = audit.report()
        cls.index, cls.table = audit.index.collect()
        cls.rows = audit._scope(cls.table)
        cls.entries = {(e["script"], e["ordinal"]): e for e in cls.doc["entries"]}

    def test_exact_public_scope(self):
        self.assertEqual(self.doc["summary"], dict(
            sections=15, scripts=7, counts=dict(time_stop=9, prior_dr=5, malformed=1),
            checks=45, earlier_misses=36, prior_openings=5, new_openings=0, new_replays=0))
        self.assertEqual(self.entries.keys(), self.rows.keys())
        for key, entry in self.entries.items():
            self.assertEqual(entry["section"], self.rows[key]["section"])
            self.assertEqual(entry["condition"], self.rows[key]["condition"])
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(audit.git_blob((audit.serialize(self.doc) + "\n").encode()), audit.BLOB)

    def test_all_prior_misses_but_no_time_result_or_window(self):
        for n in range(9):
            current = self.entries[audit.TIME_PATH, n]
            self.assertEqual(current["status"], "time_stop")
            clock = current["clock"]
            self.assertEqual(clock["checks"], list(range(n+1)))
            self.assertEqual(clock["returns"], [-1]*n)
            self.assertEqual(clock["reads"], [["end", -1, 0]]*(n+1))
            self.assertEqual(clock["stop"], "_RealTimeToLSTime")
            self.assertFalse(clock["headers"] or clock["changes"])

    def test_ticket_neighbors_cannot_supply_a_dr_success_or_replay(self):
        for key in audit.index.DR_KEYS:
            row = self.entries[key]
            self.assertEqual(row["status"], "prior_dr")
            self.assertEqual(row["ticket"], dict(
                levels=[10, 11, 12], paid_lab_inputs=0,
                checks_and_choices=[[1, [0, 1]], [-1, [2, 1]], [-1, [2, 1]]]))
        damaged = self.entries[audit.index.DAMAGED]
        self.assertEqual(damaged["status"], "malformed")
        self.assertEqual(damaged["condition"], audit.index.DAMAGED_SHA256)
        self.assertEqual(set(damaged), {"script", "ordinal", "section", "condition", "status"})

    def test_raised_boundary_never_supplies_a_return(self):
        probe = SimpleNamespace(names={10: audit.STOP}, sp=1, allowed={2}, pending={3: audit.CHECK})
        cpu = Mock()
        cpu.mem_read.return_value = (2).to_bytes(4, "little")
        with self.assertRaises(audit._StoppedBeforeClock):
            audit._Probe.visit(probe, cpu, 10, 0, None)
        cpu.emu_stop.assert_called_once_with()
        cpu.reg_write.assert_not_called()
        probe.pending.clear()
        with self.assertRaises(ValueError):
            audit._Probe.visit(probe, cpu, 10, 0, None)
        other = Mock()
        other.start.return_value = ({}, {})
        other.step.side_effect = ValueError("unknown callback")
        with self.assertRaisesRegex(ValueError, "unknown callback"):
            audit._observe(other, b"", audit.Start())
        other.step.side_effect = None
        with self.assertRaisesRegex(ValueError, "not reached"):
            audit._observe(other, b"", audit.Start())

    def test_source_substitutions_rejected(self):
        part = list(self.rows.values())
        damaged = self.rows[audit.index.DAMAGED]
        for bad in (part[:-1], part + part[:1],
                    [dict(r, condition="0"*64) if r is damaged else r for r in part],
                    [dict(r, ordinal=False) if r is damaged else r for r in part]):
            with self.assertRaises(ValueError):
                audit._scope(bad)

    def test_target_return_and_invented_clock_value_rejected(self):
        previous = dict(carrier_sha256=self.doc["carrier_sha256"], sources=self.doc["sources"],
                        entries_sha256=self.doc["sources"]["prior_entries_sha256"])
        tickets = {k: self.entries[k]["ticket"] for k in audit.index.DR_KEYS}
        with patch.object(audit.prior, "report", return_value=previous), \
                patch.object(audit, "_dr", return_value=tickets):
            for extra in (dict(returns=[-1]), dict(value=0), dict(headers=[[0, 12, 235]]),
                          dict(checks=[False]), dict(stop="return"), dict(changes=[["remove"]])):
                clocks = [deepcopy(self.entries[audit.TIME_PATH, n]["clock"]) for n in range(9)]
                clocks[0].update(extra)
                with self.subTest(change=extra), self.assertRaisesRegex(ValueError, "clock stop"):
                    audit._build(self.index, self.rows, clocks)


if __name__ == "__main__":
    unittest.main()
