from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_station_message_replies as batch


class MessageFlow(unittest.TestCase):
    def setUp(self):
        original = [[0,0],[1,1],[0,32,231],"return",None]
        state = batch.ordinary.Start()
        self.target = dict(header=original[2]),state,original
        first = dict(checks=original[0],returns=dict(ExChangeManEventCheck=original[1]),header=original[2],
                     stop="return",response=None,state=batch.ordinary._post(state),
                     ops=[],requested=[],inserted=[],cleared=[],retired=[],deletion_flags=[],prices=[],writes=[])
        second = dict(first,header=[0,4,231],response=32,checks=[],returns={})
        self.phases = [first,second,dict(second,header=None,response=4)]

    def test_page_then_acknowledgement(self):
        self.assertEqual(batch._flow(self.target,self.phases),[32,4])
        with self.assertRaises(ValueError):
            batch._flow(self.target,self.phases[:-1])

    def test_unsupported_reply_and_mutation(self):
        for change in (dict(response=8),dict(writes=[0]),dict(cleared=[5]),dict(ops=[["remove"]]),
                       dict(header=[0,12,235]),dict(checks=[0]),dict(stop="blocked")):
            sample = deepcopy(self.phases)
            sample[-1].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                batch._flow(self.target,sample)


class MessageScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.silent = batch.targets()

    def test_no_reply_for_silence_or_redirect(self):
        self.assertEqual(len(self.cases),982)
        self.assertEqual(Counter(k for k,_ in self.silent),dict(base=42,alternate=13))
        self.assertFalse(set(self.cases).intersection(self.silent))
        self.assertNotIn(("base",177),self.cases)
        for ref, _, raw in self.cases.values():
            self.assertEqual(ref["status"],"selected")
            self.assertEqual(ref["selected"],[ref["ordinal"],ref["group"]])
            self.assertEqual(ref["header"],raw[2])
            self.assertIsNone(raw[-1])

    def test_two_page_starts_and_distinct_sources(self):
        self.assertEqual([key for key,(r,_,_) in self.cases.items() if r["header"][1]==32],
                         [("base",716),("base",717)])
        self.assertEqual(Counter(k for k,_ in self.cases),dict(base=948,alternate=34))
