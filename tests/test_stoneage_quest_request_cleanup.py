from copy import deepcopy
import struct
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tools import stoneage_quest_request_cleanup as audit


class Cleanup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(audit, "sources", side_effect=AssertionError("private inputs")):
            cls.doc = audit.report()
        cls.rows = cls.doc["entries"]

    def test_exact_five_sections_and_seven_groups(self):
        self.assertEqual(self.doc["summary"], dict(
            sections=5, groups=7, prior_openings=4, openings=14, declines=14, clear_stops=14,
            without_flag=7, with_item=5, callbacks=78, early_changes=0))
        self.assertEqual({(r["script"], r["ordinal"]) for r in self.rows}, audit.TARGETS.keys())
        self.assertEqual(self.doc["entries_sha256"], audit.digest(self.rows))
        self.assertFalse(any(self.doc["limits"].values()))
        for row in self.rows:
            key = row["script"], row["ordinal"]
            flag, _, fields = audit.TARGETS[key]
            self.assertEqual(row["flag"], flag)
            self.assertEqual([(c["branch"], c["field30"], c["guarded"]) for c in row["cases"]],
                             [(n, v, g) for n, v in enumerate(fields, 1) for g in (False, True)])

    def test_clear_argument_does_not_certify_a_flag_write(self):
        for row in self.rows:
            self.assertEqual(row["status"], "clear_call_stop")
            for case in row["cases"]:
                phases = case["phases"]
                opening, confirm = phases["open"], phases["confirm"]
                self.assertEqual(opening[1:3], [confirm[1]*2, confirm[2]*2])
                self.assertEqual(opening[3:], [[0, 12, 237], "return", None, []])
                self.assertEqual(phases["decline"], [8, [], [], None, "return", None, []])
                self.assertEqual([confirm[0], confirm[1][-1], confirm[2][-1]],
                                 [4, row["ordinal"], case["branch"]])
                self.assertEqual(confirm[3:], [None, audit.CLEAR, row["flag"], []])
                self.assertTrue(all(not r[-1] for r in phases.values()))

    def test_lost_flag_and_item_arrival_force_new_selection(self):
        for row in self.rows:
            for case in row["cases"]:
                if not case["guarded"]:
                    continue
                phases = case["phases"]
                for label in ("without_flag", "with_item"):
                    if label not in phases:
                        continue
                    self.assertEqual(phases[label][3:], [[0, 1, 231], "return", None, []])
                    self.assertEqual(phases[label+"_close"], [1, [], [], None, "return", None, []])
                    fresh = phases[label+"_fresh"]
                    if row["flag"] == 19 and label == "with_item":
                        self.assertEqual(phases[label][1:3], [[0, 3], [-1, 1]])
                        self.assertEqual(fresh[1:4], [[0, 3]*2, [-1, 1]*2, [0, 4, 231]])
                    else:
                        self.assertEqual(set(phases[label][2]), {-1})
                        self.assertEqual(fresh[3:], [None, "_rand", None, []])

    def test_stop_before_callee_and_reject_wrong_actor(self):
        self.assertEqual(audit._Probe.native_functions, audit.prior.BranchProbe.native_functions)
        self.assertNotIn(audit.CLEAR, audit._Probe.native_functions)
        probe = SimpleNamespace(names={100: audit.CLEAR}, sp=2, allowed={4}, pending={})
        cpu = Mock()
        cpu.mem_read.return_value = struct.pack("<3I", 4, audit.PERSON, 18)
        with self.assertRaises(audit._ClearCall) as stop:
            audit._Probe.visit(probe, cpu, 100, 0, None)
        self.assertEqual(stop.exception.args, (18,))
        cpu.emu_stop.assert_called_once_with()
        cpu.reg_write.assert_not_called()
        cpu.mem_read.return_value = struct.pack("<3I", 4, audit.PERSON+1, 18)
        with self.assertRaisesRegex(ValueError, "unbound"):
            audit._Probe.visit(probe, cpu, 100, 0, None)

    def test_unknown_stop_or_early_operation_fails(self):
        p = Mock()
        p.start.return_value = ({}, {})
        p.step.side_effect = ValueError("unobserved callback")
        with self.assertRaisesRegex(ValueError, "unobserved callback"):
            audit._phase(p, b"", audit.Start())
        p.step.side_effect = audit._ClearCall(2)
        with self.assertRaisesRegex(ValueError, "affirmative"):
            audit._phase(p, b"", audit.Start())
        p.step.side_effect = None
        p.step.return_value = (dict(header=audit.OFFER, stop="return"), {}, {})
        p.gold = p.fixture_gold = 99
        p.ops = [["clear", 2]]
        with self.assertRaisesRegex(ValueError, "change before"):
            audit._phase(p, b"", audit.Start())

    def test_public_receipt_rejects_changed_owner_or_return(self):
        for field in ("ordinal", "clear", "operand"):
            doc = deepcopy(self.doc)
            row = doc["entries"][0]
            confirm = row["cases"][0]["phases"]["confirm"]
            if field == "ordinal":
                row["ordinal"] = 0
            elif field == "clear":
                confirm[4] = "return"
            else:
                confirm[5] = -1
            doc["entries_sha256"] = audit.digest(doc["entries"])
            with patch.object(audit, "_load", return_value=doc), self.assertRaises(ValueError):
                audit.report()


if __name__ == "__main__":
    unittest.main()
