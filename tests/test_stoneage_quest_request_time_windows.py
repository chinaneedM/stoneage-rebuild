from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_event_review as review
from tools import stoneage_quest_request_time_windows as w


class ClockWindowCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc,cls.entries = w.collect()
        cls.cases = w._inputs()
        cls.observed = w.codec._expand(cls.doc)

    def test_edges_cover_two_periods_and_all_phases(self):
        phases = [w.clock.phase(w.conversion.descendant_clock(w.clock.START+t)[2]) for t in w.TIMES]
        self.assertEqual(phases, [2,2,2,3,3,0,0,1,1,2]*2)
        self.assertEqual(self.doc["summary"]["clock_pairs"],585)
        self.assertEqual(sum(map(len,self.observed)),353)
        results = Counter((r["ordinal"],r["script"],r["outcome"]) for r in self.entries
                          if r["case"] == "open")
        self.assertEqual(Counter(results.values()),{16:10,4:10})
        self.assertFalse(any(self.doc["limits"].values()))

    def test_window_alone_does_not_authorize_credit(self):
        counts = Counter()
        for row in self.entries:
            if len(row["plan"]) != 3:
                continue
            _, choice, final = row["phases"]
            self.assertEqual(choice[3],w.CONFIRM)
            chosen = choice[2][w.CHECK][-1] == 1
            counts[chosen, row["outcome"]] += 1
            self.assertEqual(final[6],[])
            self.assertEqual(final[-1][0][:2],row["before"][0])
            if row["outcome"] == "credit_without_debit":
                self.assertEqual(final[-1][0][2],[7,row["credit"]])
                self.assertEqual(final[2]["EventDelItem"],[1])
            else:
                self.assertEqual(final[-1],row["before"])
        self.assertEqual(counts,{(True,"credit_without_debit"):18,(False,"credit_without_debit"):9,
                                 (True,"no_selection"):9,(False,"no_selection"):9})

    def test_changed_clock_or_inventory_rejected(self):
        for k,part,value in [(0,0,[1,1]),(5,4,"return"),(21,6,[5]),(21,8,[]),(21,9,[]) ,(22,3,w.CONFIRM)]:
            changed = deepcopy(self.observed)
            changed[k] = deepcopy(changed[k])
            changed[k][-1][part] = value
            with self.subTest(k=k,part=part), self.assertRaises(ValueError):
                w._package(self.cases,changed)
        with self.assertRaises(ValueError):
            w._package(self.cases,self.observed[1:])

    def test_every_section_added_only_once_and_unparsed_held(self):
        old = review.report()
        result = w.reconcile(old,self.entries)
        summary = result["summary"]
        self.assertEqual((summary["parsed"],summary["groups"],summary["selected_groups"]),(1339,2742,2373))
        self.assertEqual((summary["selected_sections"],summary["fully_selected_sections"]),(1304,1263))
        self.assertEqual(summary["unparsed"],dict(prior_dr=5,malformed=5))
        self.assertEqual(len(result["entries"]),86)
        self.assertEqual(sum(len(r["findings"]) for r in result["entries"]),369)
        self.assertEqual(old["summary"]["remaining_sections"],96)
        for changed in (self.entries[:-1],self.entries+self.entries[:1],
                        [dict(self.entries[0],section=""),*self.entries[1:]]):
            with self.assertRaises(ValueError):
                w.reconcile(old,changed)

    def test_missing_carrier_is_not_a_public_fallback(self):
        with TemporaryDirectory() as d, self.assertRaises((FileNotFoundError,ValueError)):
            w._measure(Path(d),self.cases)


if __name__ == "__main__":
    unittest.main()
