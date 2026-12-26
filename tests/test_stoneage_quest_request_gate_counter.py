import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_counter as counter


class CounterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = counter.report()

    def test_unpopulated_local_path_is_not_a_service_response(self):
        self.assertEqual(len(self.doc["rows"]), 16)
        self.assertEqual(self.doc["field_reads"], ["player_work_80", "npc_4"])
        self.assertEqual(self.doc["empty_records"], 4)
        self.assertFalse(any(self.doc["limits"].values()))
        for floor, reads in ((4000, 4), (1100, 0)):
            rows = [v for v in self.doc["rows"] if v["floor"] == floor]
            self.assertEqual([v["case"] for v in rows],
                             [[i, 0, n, s] for i in (3, 4) for n, s in ((1, 24), (2, 24), (1, 8), (2, 9))])
            self.assertEqual([v["field9_reads"] for v in rows], [reads]*8)
        self.assertEqual([r[2] for r in self.doc["ordinary_offer_errors"]],
                         ["non_ascii_key", "missing_separator"])

    def test_compare_purchase_and_tax_amounts(self):
        rows = [v for v in self.doc["rows"] if v["result"]]
        self.assertEqual(len(rows), 8)
        for r in rows:
            count = r["case"][2]
            self.assertEqual(r["tax_input"], 80*count)
            self.assertEqual(r["gold"], 1000000-200*count)
            self.assertEqual(r["debit"], [1])
            self.assertEqual(r["added"], [[12+j, 9+j, 2422] for j in range(count)])

    def test_registration_errors_keep_their_partial_record(self):
        rows = [v for v in self.doc["rows"] if not v["result"]]
        self.assertEqual(len(rows), 8)
        self.assertEqual(sum(bool(v["added"]) for v in rows), 4)
        for r in rows:
            self.assertEqual(r["created"][-1], -1)
            self.assertEqual((r["debit"], r["status"], r["gold"]), ([], 0, 1000000))
            self.assertEqual(r["added"], [[12, 1, 2422]] if r["case"][3] == 9 else [])

    def test_scope_and_receipt_must_match(self):
        earlier = counter.joint.report()
        earlier["limits"]["live_services"] = True
        with patch.object(counter.joint, "report", return_value=earlier), self.assertRaises(ValueError):
            counter.report()
        for key, changed in (("floor", 1100), ("tax_input", 200), ("field9_reads", 3), ("result", True)):
            rows = counter._expected()
            rows[0][key] = changed
            with patch.object(counter, "_measure", return_value=rows), self.assertRaises(ValueError):
                counter.report("unused")


if __name__ == "__main__":
    unittest.main()
