import unittest
from tools.stoneage_quest_courier_acquisition_probe import scan
class AcquisitionProbe(unittest.TestCase):
    def test_not_confuse_consumption_hint_and_grant(self):
        counts,rows=scan(b"FREE:ITEM=2622|DelItem:2622\nGetItem:2623*1\n#GetItem:2624\nFreeMsg:12879\nAddItem:126225\n")
        self.assertEqual([(x["item"],x["field"]) for x in rows],[(2623,"getitem")])
        self.assertEqual(counts[(2622,"delitem")],1)
        self.assertEqual(counts[(12879,"freemsg")],1)
        self.assertFalse(any("raw" in x for x in rows))
if __name__=="__main__":unittest.main()
