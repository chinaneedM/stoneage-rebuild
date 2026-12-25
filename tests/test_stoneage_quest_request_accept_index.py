from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_accept_index as audit


class AcceptIdentity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt,cls.rows = audit.collect()
        cls.catalogue = audit.frozen_catalogue()
        cls.sources,cls.prior = audit._sources(cls.catalogue)
        cls.groups = audit.request_index()["groups"]

    def test_partition_and_no_runtime_promotion(self):
        self.assertEqual(len(self.rows),494)
        self.assertEqual(len({(r["script"],r["ordinal"]) for r in self.rows}),494)
        self.assertEqual(len({r["script"] for r in self.rows}),191)
        self.assertEqual(Counter(r["group"] for r in self.rows),
                         dict(paired=134,minus_one=350,other_number=10))
        self.assertEqual({r["number"] for r in self.rows if r["group"]=="other_number"},{12,22,47,53,55,56,57})
        self.assertEqual(len(self.prior),221)
        self.assertFalse(any(self.receipt["limits"].values()))
        self.assertEqual(self.receipt["table_sha256"],audit.digest(self.rows))
        self.assertEqual(self.receipt["table_sha256"],"1a64a4ec9fa9e66aa386937fcafcc2c962bf68a63a1c769f83a45c8136af3dd1")

    def test_no_deduplication_by_condition_or_owner(self):
        self.assertEqual(self.receipt["distinct_conditions"],348)
        self.assertEqual(self.receipt["cross_script"],50)
        self.assertEqual(len([r for r in self.rows if r["same_condition"]>1]),198)
        self.assertEqual(Counter((len(r["owners"]),len(r["fixed"])) for r in self.rows),
                         {(1,0):42,(1,1):414,(2,2):38})
        group = [r for r in self.rows if r["number"]==28]
        self.assertEqual((len(group),sum(len(r["group_sizes"]) for r in group)),(70,93))
        prior = [r for r in self.rows if r["classification"]=="ITEM_ONLY_ACCEPT_REVIEW"]
        self.assertEqual(len(prior),51)
        self.assertTrue(all(r["number"]==-1 for r in prior))

    def test_syntax_and_operand_exceptions_are_separate(self):
        self.assertEqual(Counter(r["syntax"] for r in self.rows),dict(parsed=479,time=9,dr=5,malformed=1))
        self.assertEqual(sum(len(r["group_sizes"]) for r in self.rows),654)
        unknown = [r for r in self.rows if r["declared_debit"] and not r["numeric_debit"]]
        self.assertEqual(len(unknown),6)
        self.assertTrue(all(r["number"]==-1 and "DelItem" in r["noninteger"] for r in unknown))
        self.assertEqual(sum("DelItem" in r["noninteger"] for r in self.rows),11)
        with self.assertRaises(ValueError):
            audit._shape(audit.DAMAGED,"LV>0")
        with self.assertRaises(ValueError):
            audit._shape(("test",0),"TIME!=1")

    def test_shape_changes_do_not_rebind_a_section(self):
        for index in (0, next(i for i,r in enumerate(self.rows) if r["syntax"]=="malformed")):
            doc = deepcopy(self.receipt)
            doc["shapes"][index] = ["parsed",[True]]
            with patch.object(audit,"_load",return_value=doc), self.assertRaises(ValueError):
                audit.collect()
        doc = deepcopy(self.receipt)
        doc["limits"]["transaction"] = True
        with patch.object(audit,"_load",return_value=doc), self.assertRaises(ValueError):
            audit.collect()

    def test_request_group_cannot_borrow_another_accept_section(self):
        for wrong in (self.groups[:-1], self.groups+self.groups[:1]):
            with self.assertRaises(ValueError):
                audit._check_groups(self.sources,wrong)
        groups = deepcopy(self.groups)
        next(g for g in groups if not g["accept_keys"])["event_number"] = 99999
        with self.assertRaises(ValueError):
            audit._check_groups(self.sources,groups)
        for substitute in (True,0.0):
            groups = deepcopy(self.groups)
            groups[0]["accept_keys"][0][1] = substitute
            with self.assertRaises(ValueError):
                audit._check_groups(self.sources,groups)
        groups = deepcopy(self.groups)
        groups[0]["accept_keys"],groups[1]["accept_keys"] = groups[1]["accept_keys"],groups[0]["accept_keys"]
        with self.assertRaises(ValueError):
            audit._check_groups(self.sources,groups)

    def test_private_reader_requires_the_exact_type_and_ordinal(self):
        with patch.object(audit,"checked",return_value=b"TYPE:REQUEST\nEVENT:LV>0\n"):
            with self.assertRaises(ValueError):
                audit._read(None,self.catalogue,self.sources)


if __name__ == "__main__":
    unittest.main()
