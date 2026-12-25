import unittest
from tools.stoneage_quest_courier_grant_action_probe import fields
class GrantActionProbe(unittest.TestCase):
    def test_exact_source_grant_fields(self):
        self.assertEqual({i for i,_ in fields()},{"2622","2623","2624","2625"})
        for i,f in fields():
            self.assertEqual(f["AddItem"],i)
            self.assertEqual(set(f),{"FREE","AddItem"})
if __name__=="__main__":unittest.main()
