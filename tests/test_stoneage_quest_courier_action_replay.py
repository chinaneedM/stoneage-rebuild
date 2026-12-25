import unittest
from tools.stoneage_quest_courier_action_replay import contract,PINS,DISPATCH

class ActionReplay(unittest.TestCase):
    def test_scope(self):
        self.assertEqual(len(contract()),4)
        self.assertEqual(len(PINS[DISPATCH]),64)

if __name__=="__main__":unittest.main()
