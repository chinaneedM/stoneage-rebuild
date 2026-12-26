from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_message_long as audit


class LongAlternatives(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        _,table = audit.index.collect()
        cls.targets = audit._targets(table)
        cls.vectors = list(audit._vectors(cls.targets,cls.doc["supplement"]))
        cls.observations = audit._expand(cls.doc)

    def test_group_denominator_and_source_join(self):
        expected = {(p,i,j,r["section"]) for (p,i),r in self.targets.items()
                    for j in range(1,1+len(r["group_sizes"]))}
        self.assertEqual(len(self.rows),786)
        self.assertEqual(len(self.targets),62)
        self.assertEqual(len({p for p,i in self.targets}),50)
        self.assertEqual({(r["script"],r["ordinal"],r["group"],r["section"]) for r in self.rows},expected)
        self.assertEqual(audit.digest(self.rows),self.doc["entries_sha256"])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_input_sharing_does_not_merge_groups(self):
        self.assertEqual(len(self.observations),722)
        self.assertEqual(Counter(len(m) for p,i,j,s,m in self.vectors),{1:767,2:7,3:12})
        by_input = {}
        for (p,i,j,s,matched),row in zip(self.vectors,self.rows,strict=True):
            self.assertIn(j,matched)
            value = row["selected"],row["header"]
            self.assertEqual(value,by_input.setdefault((p,s),value))
        self.assertEqual(len(by_input),722)
        self.assertEqual(set(by_input),set(audit._unique(self.vectors)))

    def test_group_14_and_two_distinct_rechecks(self):
        last, = [r for r in self.rows if r["group"]==14]
        self.assertEqual((last["script"],last["ordinal"]),audit.SINK)
        self.assertEqual((last["selected"],last["header"]),([7,14],[0,4,231]))
        for row in self.rows:
            if row["status"]=="selected":
                self.assertEqual(row["selected"],[row["ordinal"],row["group"]])
                self.assertEqual(row["header"],[0,4,231])
        for group in (9,10,11,12,13,14):
            self.assertGreater(self.doc["summary"]["by_group"][str(group)]["selected"],0)

    def test_wrong_sample_identity_fails(self):
        supplement = deepcopy(self.doc["supplement"])
        supplement.reverse()
        with self.assertRaises(ValueError):
            list(audit._vectors(self.targets,supplement))
        with self.assertRaises(ValueError):
            audit._package(self.targets,self.doc["supplement"],self.observations[:-1])

    def test_invalid_template_reference_or_scope_fails(self):
        for key in ("indices","limits","patterns"):
            doc = deepcopy(self.doc)
            del doc["entries"]
            if key=="indices":
                doc[key][0] = False
            elif key=="limits":
                doc[key]["global_group_limit"] = True
            else:
                doc[key].append(doc[key][0])
            with patch.object(audit,"_load",return_value=doc),self.assertRaises(ValueError):
                audit.collect()

    def test_redirects_and_selected_groups_above_ten(self):
        self.assertEqual(self.doc["summary"]["statuses"],dict(selected=471,redirected=315))
        self.assertEqual(self.doc["summary"]["last_group"],dict(selected=38,redirected=24))
        self.assertEqual(Counter(r["status"] for r in self.rows if r["group"]>10),
                         dict(selected=94,redirected=72))
        self.assertEqual(len({(r["script"],r["ordinal"]) for r in self.rows if r["status"]=="selected"}),42)
        redirects = [r for r in self.rows if r["status"]=="redirected"]
        self.assertEqual(Counter(r["reason"] for r in redirects),dict(other_section=307,other_group=8))
        for r in redirects:
            self.assertLess(r["selected"],[r["ordinal"],r["group"]])

    def test_wrong_recheck_and_unverified_result_rejected(self):
        for bad in ([9,10],[0,0],[15,15],[True,True]):
            with self.assertRaises(ValueError):
                audit._classify([[0,0],bad,[0,4,231],"return",None],0,1)
        for idx,field in ((2,[0,12,235]),(4,[["remove"]])):
            rows = deepcopy(self.observations)
            rows[0][idx] = field
            with self.assertRaises(ValueError):
                audit._package(self.targets,self.doc["supplement"],rows)
        rows = deepcopy(self.observations)
        rows[0][1] = [2 if n==1 else n for n in rows[0][1]]
        with self.assertRaises(ValueError):
            audit._package(self.targets,self.doc["supplement"],rows)


if __name__=="__main__":
    unittest.main()
