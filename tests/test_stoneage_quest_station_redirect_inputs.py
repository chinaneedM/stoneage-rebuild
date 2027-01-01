from collections import Counter
import unittest

from tools import stoneage_quest_station_message_inputs as messages
from tools import stoneage_quest_station_redirect_inputs as redirects
from tools import stoneage_quest_station_two_team_inputs as teams
from tools import stoneage_quest_station_switched_inputs as changed


class RemainingDecisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.targets, _, _ = redirects.targets()
        cls.unpaired = teams.targets()

    def test_original_address_not_promoted(self):
        self.assertEqual(len(self.targets),16)
        self.assertEqual(len({v[0]["actual"]["index"] for v in self.targets.values()}),13)
        for i,(entry,target) in self.targets.items():
            self.assertEqual(i,entry["index"])
            self.assertNotEqual(i,target[0]["index"])
            self.assertEqual(entry["selected_section"],target[0]["section"])
            self.assertEqual(entry["before"],target[0]["before"])
            self.assertEqual(entry["physical_selected"],target[0]["physical_selected"])

    def test_same_actor_only_once(self):
        self.assertEqual([i for i,(e,_) in self.targets.items() if e["actual"]["same_input"]],
                         [63,106,117,128,224,284])
        self.assertEqual(self.targets[66][1][0]["before"],[[],[29,30],[4],1,20])

    def test_quantities_by_source_order(self):
        groups = Counter()
        for i,(entry,(ref,actor,*_)) in self.targets.items():
            if entry["quantity"]:
                self.assertEqual(ref["before"][0],[[k,n] for k,n in enumerate(actor.ids,5)])
                groups[len(actor.ids)]+=1
        self.assertEqual(groups,{10:3,12:3,13:3})

    def test_other_number_owners(self):
        self.assertEqual(set(self.unpaired),{17,27})
        for i,ref in self.unpaired.items():
            self.assertEqual((ref["script"],ref["ordinal"],ref["number"]), teams.EXPECTED[i])
            self.assertEqual(ref["selected"],[ref["ordinal"],1])
            self.assertEqual(len(ref["roster"]),1)
            self.assertEqual(ref["status"],"decline_only")


class ChangedConditions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.refs = changed.targets()

    def test_only_outstanding_inputs(self):
        self.assertEqual(list(self.refs),[6,17,116,119,255,271,281,282])
        self.assertEqual(Counter(r["role"] for r in self.refs.values()),{"REQUEST":6,"ACCEPT":2})
        self.assertEqual([r["number"] for r in self.refs.values()],[-1,-1,-1,-1,15,32,33,32])
        for i, r in self.refs.items():
            self.assertEqual(r["opening"][0],[r["ordinal"],r["group"]])
            self.assertEqual(r["opening"][1::2],["return",False])

    def test_same_selection_other_bag_or_flags(self):
        self.assertEqual(self.refs[116]["opening"],self.refs[119]["opening"])
        self.assertEqual(self.refs[116]["before"],[[],[],[27],30,20])
        self.assertEqual(self.refs[119]["before"],[[[5,2393]],[],[27],1,20])
        self.assertEqual(self.refs[271]["before"][2],[4,33])
        self.assertEqual(self.refs[282]["before"][2],[4,33,34])

    def test_different_delivery_inputs_remain_separate(self):
        mail = changed.ordinary.targets()[0][34]
        cash = changed.credit.targets()[0][59]
        for i, standard, expected in ((6,mail,[[[5,2687]],[],[],50,20]),(17,cash,[[[5,2786]],[],[4],30,20])):
            ref, actor, *_ = changed._bind(self.refs[i],standard)
            self.assertEqual(ref["before"],expected)
            self.assertEqual(actor.level,expected[3])
            self.assertNotEqual(standard[0]["before"],expected)
        with self.assertRaises(ValueError):
            changed._bind(self.refs[6],cash)


class MessageSelections(unittest.TestCase):
    def test_distinguish_early_changes_from_replies(self):
        refs = messages.targets()
        self.assertEqual([i for i,(r,*_) in refs.items() if r["early_change"]],[39,70,138])
        self.assertEqual([i for i,(r,*_) in refs.items() if not r["header"]],[146,149,150])
        for i in (39,70):
            r = refs[i][0]
            self.assertEqual(r["early_change"][-1],r["before"])
            self.assertTrue(r["early_change"][0])
        self.assertEqual(refs[138][0]["before"][0],[[5,2593]])
        self.assertEqual(refs[138][0]["early_change"][-1][0],[])

    def test_same_input_keeps_multiple_addresses(self):
        refs = messages.targets()
        inputs = Counter((r["script"],messages.digest(r["before"])) for r,*_ in refs.values())
        self.assertEqual(Counter(inputs.values()),{1:51,2:1,3:1})
        for positions in ([113,120],[163,167,171]):
            self.assertEqual(len({messages.digest(refs[i][2]) for i in positions}),1)


class OfferedPages(unittest.TestCase):
    def test_require_actual_turn_and_same_selection(self):
        ref = dict(selected=[3,1],header=[0,12,235])
        def step(reply,header,stop="return"):
            return [reply,[3],{"ExChangeManEventCheck":[1]},header,stop,[],[],[]]
        first = step(None,ref["header"])
        decline = [8,[],{},None,"return",[],[],[]]
        end = step(1,None,teams.decisions.TEAM)
        direct = [first,decline,step(4,teams.decisions.FINAL),end]
        paged = [first,decline,step(4,[0,32,430]),step(32,teams.decisions.FINAL),end]
        teams.check_path(ref,direct)
        teams.check_path(ref,paged)
        with self.assertRaises(ValueError):
            teams.check_path(ref,paged[:3]+[end])
        paged[3][1]=[2]
        with self.assertRaises(ValueError):
            teams.check_path(ref,paged)
