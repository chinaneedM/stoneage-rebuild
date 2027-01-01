from collections import Counter
from copy import deepcopy
from types import SimpleNamespace
import unittest

from tools import stoneage_quest_station_quoted_fees as quotes
from tools import stoneage_quest_station_roster_inputs as roster


class RemainingInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fees, _, _ = quotes.targets()
        cls.members = roster.targets()

    def test_return_to_exact_price_inputs(self):
        self.assertEqual(list(self.fees),[0,2,4,6,8,334,335,336])
        self.assertEqual([(actor.level,scan[3]) for _,actor,scan,_ in self.fees.values()],
                         [(11,[33])]*5+[(50,[2000]),(30,[600]),(70,[2800])])
        for r,actor,scan,declared in self.fees.values():
            self.assertEqual(r["fixture_gold"],99)
            self.assertEqual(actor.ids,())
            self.assertEqual(declared["multiplier"]*actor.level,scan[3][0])
            self.assertEqual(declared["section"],r["section"])

    def test_same_price_different_items(self):
        self.assertEqual([r["item_refs"] for r,*_ in self.fees.values()],
                         [[2597],[2601],[2598],[2599],[2600],[2756],[2755],[2757]])

    def test_reject_changed_price_and_early_charge(self):
        def check(quote,after):
            def step(*args):
                probe.gold=after
                return dict(stop="return",cleared=[],prices=[quote],writes=[] if after==99 else [after]), {}, {}
            probe = SimpleNamespace(step=step,state=lambda bag:[],gold=99,price=33,ops=[])
            quotes.QuoteCheck.stage(probe,None,{},{})
        with self.assertRaisesRegex(ValueError,"unexpected quote"):
            check(36,99)
        with self.assertRaisesRegex(ValueError,"early payment"):
            check(33,66)

    def test_roster_scope(self):
        self.assertEqual(len(self.members),35)
        self.assertEqual(Counter(r["header"][2] for r in self.members.values()),{235:34,231:1})
        self.assertEqual(self.members[36]["header"],[0,1,231])
        self.assertEqual(self.members[71]["input"],[[],[35],[],1,20])
        self.assertEqual(self.members[74]["input"],[[],[],[35],1,20])
        self.assertEqual([i for i,r in self.members.items() if r["physical_selected"]!=r["selected"]],[15,16])
        for r in self.members.values():
            self.assertEqual(roster.openings._post(roster._state(r)),r["input"])

    def test_preserve_roster_slots(self):
        changed=deepcopy(self.members[0])
        changed["input"][0][0][0]+=1
        with self.assertRaisesRegex(ValueError,"shifted physical slot"):
            roster._state(changed)
