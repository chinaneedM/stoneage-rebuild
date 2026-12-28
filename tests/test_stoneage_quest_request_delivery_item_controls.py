"""Cross-check input identity and failed single-item returns without replay."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_delivery_item_controls as audit


class DeliveryItemControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.groups = cls.doc["entries"]
        cls.table = {(r["source"], audit.serialize(r["position"])): r
                     for r in audit.finish.report()["entries"]}
        cls.trials = audit._load(audit.supplied.NAME, audit.supplied.BLOB)["trials"]
        cls.poru = audit._load(audit.poru.NAME, audit.poru.BLOB)

    def test_separate_addresses_and_denominators(self):
        self.assertEqual(self.doc["summary"], dict(
            finish_positions=136, successful_anchors=9, repeated_requests=8, reset_inputs=1,
            different_inputs=2, anchor_removals=29, fault_positions=18, fault_removals=58,
            fault_creates=18, fault_insert_calls=9, fault_insertions=0, fault_finishes=18))
        self.assertEqual(self.doc["sha256"], audit.digest(self.groups))
        self.assertFalse(any(self.doc["limits"].values()))
        outside = set()
        for group in self.groups:
            complete = group["complete"]
            self.assertIn((group["source"], audit.serialize(complete["position"])), self.table)
            self.assertEqual(complete["added"], [[5, complete["requested"][0]]])
            self.assertEqual(set(group["faults"]), {"factory", "insert"})
            for key, r in group["faults"].items():
                outside.add((group["source"], audit.serialize(r["position"])))
                self.assertEqual((r["creates"], r["insert_calls"], r["added"]), (1, int(key == "insert"), []))
                for field in ("before", "removed", "requested", "now_removed", "end_added", "field17_delta"):
                    self.assertEqual(r[field], complete[field])
                self.assertEqual(r["post"], [[], *complete["post"][1:]])
                phase, offset, number = complete["finish_call"]
                self.assertEqual(r["finish_call"], [phase, offset - int(key == "factory"), number])
        self.assertEqual(len(outside), 18)
        self.assertTrue(outside.isdisjoint(self.table))

    def test_request_permutations_and_late_finish(self):
        orders = set()
        for g in self.groups:
            if g["number"] == 65:
                continue
            self.assertEqual(g["input_basis"], "repeated_request")
            for key, r in g["faults"].items():
                self.assertEqual(r["previous_position"], ["trials", g["profile"], key, 0, "result"])
                self.assertEqual(r["previous_trace"], g["complete"]["previous_trace"])
                self.assertEqual(r["finish_call"][0], 4 if g["number"] == 39 else 2)
                self.assertEqual(r["field17_delta"], int(g["number"] in (39, 40)))
                if g["number"] == 13:
                    self.assertEqual([i for _, i in r["removed"]], [2428, 2429, 2430, 2431])
                    orders.add(tuple(s for s, _ in r["removed"]))
        self.assertEqual(len(orders), 6)

    def test_independent_controls_and_two_different_actors(self):
        g, = [r for r in self.groups if r["number"] == 65]
        self.assertEqual(g["input_basis"], "independent_reset")
        self.assertTrue(g["complete"]["side_decline"])
        for f in g["faults"].values():
            self.assertFalse(f["side_decline"])
            self.assertNotIn("previous_position", f)
            self.assertEqual(f["post"][1:3], [[64], [63, 65]])
        other = g["contrasts"]["only_now65"]
        full = g["contrasts"]["full_delivery"]
        self.assertEqual(other["differences"], ["now", "end"])
        self.assertTrue(other["opening_witness"])
        self.assertEqual(other["post"][1:3], [[], [65]])
        self.assertEqual(full["differences"], ["slots"])
        self.assertFalse(full["opening_witness"])
        self.assertEqual(full["removed"], [[18, 18551], [19, 18552]])
        self.assertEqual(full["added"], [[18, 18553]])
        self.assertEqual(full["before"][0][:13], full["post"][0][:13])

    def test_supplied_trial_cannot_borrow_a_similar_request_or_rollback(self):
        for case in ("borrow", "order", "phase", "insert", "rollback", "credit", "end", "field"):
            trials = deepcopy(self.trials)
            first, last = trials["supplied-13-1"]["factory"]
            r = last["result"]
            if case == "borrow":
                first.update(trials["supplied-13-0"]["factory"][0])
            elif case == "order":
                r["cleared"].sort()
            elif case == "phase":
                r["changes"][0][0] = True
            elif case == "insert":
                r["changes"][0][1].insert(5, ["insert"])
            elif case == "rollback":
                r["post"][0] = last["before"][0]
            elif case == "credit":
                r.update(inserted=[5], post=trials["supplied-13-1"]["complete"][1]["result"]["post"])
            elif case == "end":
                r["post"][2].clear()
            else:
                trials["supplied-39"]["insert"][1]["result"]["post"][4] = 20
            with self.subTest(case=case), self.assertRaises(ValueError):
                list(audit._supplied(self.table, trials))

    def test_poru_rejects_reset_drift_and_borrowed_returns(self):
        for case in ("spec", "side", "input", "swap", "prior", "finish", "contrast"):
            doc = deepcopy(self.poru)
            data = doc["observations"]["65"]
            c = data["controls"]
            if case == "spec":
                doc["controls_sha256"] = "0" * 64
            elif case == "side":
                c["insert"]["decline"] = True
            elif case == "input":
                data["preloaded"]["post"][1] = [65]
            elif case == "swap":
                c["factory"] = c["insert"]
            elif case == "prior":
                c["factory"]["post"][2].remove(63)
            elif case == "finish":
                c["insert"]["changes"][0][1][-1][1] = 64
            else:
                c["full_delivery"] = c["only_now65"]
            with self.subTest(case=case), self.assertRaises(ValueError):
                audit._poru(self.table, doc)


if __name__ == "__main__":
    unittest.main()
