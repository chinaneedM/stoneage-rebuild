"""Declarations, previous controls and CREDIT writes stay independently addressed."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_minus_credits as audit


class MinusCredits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {op["index"]:op for op in cls.doc["entries"]}
        cls.parent = audit.positions.report()
        cls.prior = audit.adjacent.report()
        cls.operands = audit._load(audit.debit.NAME, audit.debit.BLOB)
        cls.receipt = audit.credit.load_report()
        cls.cases = list(audit.credit._cases())

    def test_all_other_getstone_sections_and_debit_locations(self):
        blocks = audit.frozen_catalogue()["source_event_blocks"]
        expected = [op for op in self.parent["entries"] if op["category"] == "other"
                    and "GetStone" in blocks[op["catalogue_index"]]["source_operations"]]
        self.assertEqual(list(self.rows), [op["index"] for op in expected])
        for original in expected:
            op = self.rows[original["index"]]
            self.assertTrue(all(audit._same(v,op[k]) for k,v in original.items()))
            block = blocks[op["catalogue_index"]]
            self.assertEqual([op["getstone"]], block["item_numeric_refs"]["GetStone"])
            d = op["debit"]
            raw = self.operands["rows"][d["position"][1]]
            self.assertEqual(raw, [op["catalogue_index"],d["line"],d["terms"]])
            self.assertEqual(d["trace"], audit.digest(raw))
        self.assertEqual(self.doc["summary"], dict(
            groups=87, sections=78, scripts=11, with_item=[163], debit_forms=dict(explicit=48, omitted=39),
            quantity_differences=[14], absent_ids=13, credit_rows=23, excluded=dict(item_exchange=3, notice=19),
            prior_links=30, distinct_addresses=53, compared_groups=24, additional_groups=0, same_input=0,
            credit_clears={"6":13,"7":10}, credit_differences=dict(slots=23,level=23,keyword=22)))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["sha256"], "26ec660c456238cdb217a6d63b8f63e0207d38b4ee64466864da8bda14593813")

    def test_declared_quantities_are_not_a_debit(self):
        op = self.rows[14]
        self.assertEqual(op["debit"]["quantity_differences"], [[20025,2,1]])
        self.assertEqual(op["debit"]["position"], ["rows",23])
        self.assertFalse(op["witnesses"] or op["adjacent"])
        self.assertEqual(sum(not (op["witnesses"] or op["adjacent"]) for op in self.rows.values()), 63)
        for i in range(163,177):
            d = self.rows[i]["debit"]
            self.assertFalse(d["quantity_differences"])
            self.assertTrue(all(n is None for item,n in d["terms"]))
            self.assertEqual(d["absent_ids"], [] if i == 165 else [2467])

    def test_every_credit_write_and_its_material_order(self):
        raw = self.receipt["rows"]
        paid = [i for i,row in enumerate(raw) if audit.credit.remaining._fields(row)["writes"]]
        bound = []
        for i in range(75,85):
            op = self.rows[i]
            same_order, reversed_order, *rest = op["witnesses"]
            first = 13 + 3*(i-75)
            self.assertEqual([w["position"][1] for w in op["witnesses"]],
                             [first,first+1]+([42,43,44] if i == 75 else []))
            for w in op["witnesses"]:
                j = w["position"][1]
                bound.append(j)
                self.assertEqual(w["trace"], audit.digest(raw[j]))
                self.assertEqual(w["input_trace"], audit.digest(vars(self.cases[j])))
                self.assertEqual(w["selection"], [op["selected"]]*3)
                self.assertEqual(w["unknown"], ["now","end","field17"])
                self.assertEqual(w["differences"], ["slots","level"]+([] if j == 42 else ["keyword"]))
                self.assertEqual(w["before"][1:], [None,None,31,None])
                self.assertEqual([w["initial_gold"],w["prices"],w["writes"],w["gold"]], [99,[1149],[1248],1248])
                self.assertEqual(w["removed"], [[w["cleared"][0],2708]])
                self.assertFalse(w["same_input"] or w["added"])
                self.assertIsNone(w["grant"])
            self.assertEqual(same_order["post_slots"], [[5,2414],[7,2708+op["group"]]])
            self.assertEqual(reversed_order["post_slots"], [[5,2414],[6,2708+op["group"]]])
            self.assertEqual([w["keyword"] for w in rest], [0,2,3] if i == 75 else [])
        self.assertEqual(sorted(bound), paid)
        self.assertEqual(len(raw), 45)

    def test_adjacent_links_are_not_new_observations(self):
        prior = {op["index"]:op for op in self.prior["entries"]}
        seen = set()
        for i,op in self.rows.items():
            refs = prior.get(i,{}).get("witnesses",[])
            self.assertEqual([w["trace"] for w in op["adjacent"]], [w["trace"] for w in refs])
            for w in op["adjacent"]+op["witnesses"]:
                key = w["source"], tuple(w["position"])
                self.assertNotIn(key, seen)
                seen.add(key)
                self.assertFalse(w["same_input"])
        self.assertEqual(len(seen), 53)
        prior75, = self.rows[75]["adjacent"]
        self.assertEqual(prior75["position"], ["windows",9,"rows",23])
        self.assertEqual(prior75["differences"], ["keyword"])
        prior163, = self.rows[163]["adjacent"]
        self.assertEqual(prior163["differences"], ["end","level"])
        self.assertEqual([prior163["position"],prior163["writes"],prior163["added"]],
                         [["observations","count_14"],[20099],[[5,2481]]])
        self.assertEqual(len(prior163["cleared"]), 15)

    def test_reject_wrong_group_bad_write_or_slot_shift(self):
        op = self.rows[75]
        for field, value in [("selection",[[0,2]]*3),("declined",1),("writes",[1149]),
                             ("grant",1),("cleared",[7]),("post",[[5,2414],[6,2709]])]:
            raw = deepcopy(self.receipt["rows"][13])
            raw[self.receipt["columns"].index(field)] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit._credit(op, 13, self.cases[13], raw)
        with self.assertRaises(ValueError):
            audit._credit(self.rows[76], 13, self.cases[13], self.receipt["rows"][13])

    def test_reject_relabelled_archive_or_invented_quantity(self):
        prior = deepcopy(self.prior)
        row = next(op for op in prior["entries"] if op["index"] == 75)
        row["witnesses"][0]["keyword"] = 0
        prior["sha256"] = audit.digest(prior["entries"])
        with self.assertRaises(ValueError):
            audit._join(self.parent,self.operands,prior,self.receipt)
        operands = deepcopy(self.operands)
        operands["rows"][154][2][0][1] = 1
        with self.assertRaises(ValueError):
            audit._targets(self.parent, operands)


if __name__ == "__main__":
    unittest.main()
