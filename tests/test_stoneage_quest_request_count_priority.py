from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_count_priority as audit


class CountPriority(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bound = audit._sections()
        cls.doc,cls.rows = audit.collect()
        cls.keys = [tuple(k) for k in cls.doc["targets"]]
        cls.observed = cls.doc["observations"]

    def test_layout_counts_do_not_inflate_coverage(self):
        self.assertEqual(self.doc["summary"],dict(scripts=3,sections=15,targets=9,controls=189,
            layouts=dict(unit=48,single=48,filled=45,split_left=24,split_right=24),
            offers=144,messages=39,random_stops=6,new_selections=0))
        self.assertEqual(len({(r["script"],audit.serialize(r["slots"])) for r in self.rows}),189)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_zero_field_is_distinct_from_absence(self):
        zero = [r for r in self.rows if r["parameter"] == 0]
        self.assertEqual(len(zero),9)
        for r in zero:
            if r["layout"] == "single":
                self.assertEqual(r["selected"],[4,4])
                self.assertEqual(r["read_field8"],[19])
                self.assertEqual(r["slots"][0][-1],0)
            else:
                self.assertIsNone(r["selected"])
                self.assertEqual(r["stop"],"_rand")
                self.assertEqual(r["read_field8"],[])

    def test_nine_targets_never_win_in_tested_states(self):
        targets = {(p,i,j) for p,i,j,_ in self.keys}
        self.assertEqual(len(targets),9)
        for row in self.rows:
            if row["selected"] is not None:
                self.assertNotIn((row["script"],*row["selected"]),targets)
            if row["parameter"] in (9,10):
                self.assertEqual(row["selected"],[2,1])
            if row["parameter"] in (11,12,13):
                self.assertEqual(row["selected"],[1,1])

    def test_order_and_filler_reads(self):
        for row in self.rows:
            slots = row["slots"]
            if row["layout"] == "filled":
                self.assertEqual(row["read_id"],list(range(5,20)))
                self.assertEqual(row["read_field8"],[i for i,n,_ in slots if n != audit.FILLER])
            if row["parameter"] == 15 and row["layout"] in ("unit","split_left"):
                self.assertNotIn(19,row["read_id"])
            if row["parameter"] == 15 and row["layout"] == "split_right":
                self.assertEqual(row["read_id"],[5,19])

    def test_reject_crossed_scans_slots_and_wrong_targets(self):
        for field,value in ((0,[]),(1,[1]),(2,[0,12,235]),(3,"return"),(4,[5]),(5,[5])):
            changed = deepcopy(self.observed)
            changed[0][field] = value
            with self.assertRaises(ValueError):
                audit._join(self.bound,self.keys,changed)
        for tape in (self.observed[:-1],self.observed+self.observed[:1]):
            with self.assertRaises(ValueError):
                audit._join(self.bound,self.keys,tape)
        with self.assertRaises(ValueError):
            audit._join(self.bound,self.keys[::-1],self.observed)

    def test_reject_missing_private_source(self):
        with TemporaryDirectory() as root:
            with self.assertRaises((FileNotFoundError,ValueError)):
                audit.collect(Path(root))


if __name__ == "__main__":
    unittest.main()
