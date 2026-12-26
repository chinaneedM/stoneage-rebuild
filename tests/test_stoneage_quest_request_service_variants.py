from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_service_variants as v


class DebitOrderChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc,cls.entries = v.collect()
        cls.cases = list(v._variants(v.base.cases(),v.base.report()["entries"]))
        cls.obs = v.codec._expand(cls.doc)

    def test_material_position_is_observed_and_control_is_retained(self):
        examples = Counter()
        for row in self.entries:
            tag = row["control"]
            if tag not in ("later","earlier","two"):
                continue
            self.assertEqual(row["selection"],[row["ordinal"],row["group"]])
            self.assertEqual(row["cleared"],dict(later=[6],earlier=[5],two=[5,6])[tag])
            remaining = dict(later=[[5,v.CONTROL_ITEM]],earlier=[[6,v.CONTROL_ITEM]],two=[])
            self.assertEqual(row["observed_remaining"],remaining[tag])
            examples[tag]+=1
        self.assertEqual(examples,dict(later=26,earlier=26,two=26))
        self.assertEqual(self.doc["summary"]["slots_cleared"],104)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_permutations_do_not_change_the_debit_result(self):
        groups = Counter()
        for row in self.entries:
            if row["control"] == "permutation":
                groups[row["script"],row["ordinal"],row["group"]] += 1
                self.assertFalse(row["cleared"])
                self.assertEqual(row["before"][0],row["observed_remaining"])
        self.assertEqual(sorted(groups.values()),[2,2,2,2,24])

    def test_supplied_letter_uses_its_own_prior_state(self):
        row, = [r for r in self.entries if r["control"] == "supplied_38"]
        self.assertEqual(row["before"],[[[5,2697]],[38],[37],50,20])
        self.assertEqual(row["selection"],[1,1])
        self.assertEqual(row["observed_remaining"],[[5,2697]])
        self.assertNotEqual(row["before"],self.cases[-1][1]["before"])

    def test_wrong_slot_omitted_copy_and_invented_return_rejected(self):
        for i,field,value in ((0,6,[5]),(1,7,[1006]),(2,5,[["remove"]]),(-1,4,"return")):
            obs = deepcopy(self.obs[i])
            obs[0][-1][field] = value
            with self.assertRaises(ValueError):
                v._verify(*self.cases[i],obs)
        with self.assertRaises(ValueError):
            v._package(self.cases,self.obs[:-1])
        with self.assertRaises(ValueError):
            v._package(self.cases[:-1]+self.cases[:1],self.obs[:-1]+self.obs[:1])

    def test_missing_private_evidence(self):
        with TemporaryDirectory() as root, self.assertRaises((FileNotFoundError,ValueError)):
            v.base._measure(Path(root),[t[0] for t in self.cases])


if __name__ == "__main__":
    unittest.main()
