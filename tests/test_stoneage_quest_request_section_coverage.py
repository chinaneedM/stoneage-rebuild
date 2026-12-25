from copy import deepcopy
import unittest

from tools import stoneage_quest_request_section_coverage as section


class SectionCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = section.request_index()
        cls.samples = list(section._witnesses(cls.index))

    def test_each_source_with_its_section_and_receipt(self):
        doc = section._combine(self.index, reversed(self.samples))
        rows = doc["rows"]
        self.assertEqual(len(rows), 81)
        self.assertEqual(len({p for p,*_ in rows}), 59)
        self.assertEqual(len({v[2] for v in rows if v[2] > 0}), 52)
        self.assertEqual({v[2] for v in rows if v[3] == "multiple"},
                         {2,4,6,7,10,11,17,20,21,27,28,31,46})
        self.assertEqual([v[2] for v in rows if v[4] == "conflict"], [38])
        self.assertEqual(doc["outcomes"], dict(active=57, conflict=1, issued=18, no_issue=5))
        self.assertEqual(doc["nonstandard_end"], [["poru/titan", 7, 65]])
        self.assertFalse(any(doc["limits"].values()))
        self.assertEqual(doc["rows_sha256"], section.digest(rows))

    def test_catalogue_and_group_membership(self):
        for field in ("catalogue_blob","carrier_sha256"):
            with self.assertRaises(ValueError):
                section._combine(dict(self.index, **{field:"0"*len(self.index[field])}), self.samples)
        groups = self.index["groups"]
        for wrong in (groups + groups[:1], groups[:-1]):
            with self.assertRaises(ValueError):
                section._combine(dict(self.index, groups=wrong), self.samples)
        for i, field, value in ((0,"event_number",True), (-1,"request_keys",[]),
                                (0,"accept_keys",[]), (0,"status","multiple")):
            altered = deepcopy(self.index)
            altered["groups"][i][field] = value
            with self.assertRaises(ValueError):
                section._combine(altered, self.samples)

    def test_no_gaps_duplicates_or_aliases(self):
        rows = self.samples
        for wrong in (rows[1:], rows + rows[:1], rows[:-1] + rows[:1]):
            with self.assertRaises(ValueError):
                section._combine(self.index, wrong)
        for i, replacement in ((0,"unknown"), (1,True), (1,1.0), (2,True), (3,"0"*40), (3,"")):
            altered = list(rows[0])
            altered[i] = replacement
            with self.subTest(field=i), self.assertRaises(ValueError):
                section._combine(self.index, [altered] + rows[1:])

    def test_source_drift_and_false_success(self):
        for field, value in (("type","ACCEPT"), ("closed",False), ("section_sha256","0"*64)):
            index = deepcopy(self.index)
            index["requests"][0][field] = value
            with self.assertRaises(ValueError):
                section._combine(index, self.samples)
        index = deepcopy(self.index)
        next(r for r in index["requests"] if r["event_number"] == 65)["closed"] = True
        with self.assertRaises(ValueError):
            section._combine(index, self.samples)
        for n, label in ((38,"active"), (-1,"active"), (2,"completed")):
            with self.assertRaises(ValueError):
                section._combine(self.index, [(*r[:-1],label) if r[2]==n else r for r in self.samples])

    def test_cannot_swap_outcomes_while_preserving_totals(self):
        samples = list(self.samples)
        a, b = (next(i for i,r in enumerate(samples) if r[-1] == kind) for kind in ("issued","no_issue"))
        samples[a], samples[b] = (*samples[a][:-1],"no_issue"), (*samples[b][:-1],"issued")
        with self.assertRaises(ValueError):
            section._combine(self.index, samples)


if __name__ == "__main__":
    unittest.main()
