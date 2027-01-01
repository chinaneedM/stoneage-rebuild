from copy import deepcopy
from unittest import TestCase

from tools import stoneage_quest_long_reply_evidence as audit
from tools import stoneage_quest_message_effect_evidence as effects


class LongReplyEvidence(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=audit._load(audit.NAME,audit.PIN)
        cls.cases=audit.lab.targets()
        cls.rows=audit.lab.previous.collect()[1]
        cls.report=audit.report()

    def test_each_group_has_one_owner_and_only_selected_targets_count(self):
        summary=self.report["summary"]
        self.assertEqual((summary["inputs"],summary["conditions"]),(722,786))
        self.assertEqual(summary["results"],dict(acknowledged=471,redirected=315))
        self.assertEqual(summary["redirects"],dict(other_section=307,other_group=8))
        observations=self.report["observations"]
        self.assertEqual(sorted(i for obs in observations for i in obs["positions"]),list(range(786)))
        for row in self.report["entries"]:
            obs=observations[row["actual_input"]]
            self.assertIn(row["index"],obs["positions"])
            self.assertEqual(obs["replies"],[4])
            self.assertEqual(row["status"]=="acknowledged",row["intended"]==obs["selected"])
        self.assertFalse(any(self.report["limits"].values()))

    def test_both_batches_use_disjoint_targets(self):
        self.assertEqual(self.report["coverage"],dict(
            groups=1979,reviewed=1832,outside=147,outside_targets=effects.report()["targets"],
            results=dict(acknowledged=1453,redirected=320,held=3,silent=55,service_stop=1),
            other_groups=dict(credit=31,debit=8,debit_credit=50,debit_services=4,
                              missing_number=1,no_item_operation=19,number_only=34)))

    def test_reject_rehashed_swaps_and_invalid_actions(self):
        for field,value in ((2,self.doc["records"][1][2]),(1,[4.0]),(1,[]),(0,False)):
            changed=deepcopy(self.doc)
            changed["records"][0][field]=value
            changed["sha256"]=audit.digest(changed["records"])
            with self.subTest(field=field,value=value), self.assertRaises(ValueError):
                audit._bind(changed,self.cases,self.rows)

    def test_reject_omitted_and_changed_limits(self):
        for name in ("service_return","player_write","repeat"):
            for value in (None,True):
                changed=dict(self.doc)
                if value is None:
                    del changed[name]
                else:
                    changed[name]=value
                with self.subTest(field=name,value=value), self.assertRaises((KeyError,ValueError)):
                    audit._bind(changed,self.cases,self.rows)

    def test_reject_changed_ownership_even_when_reply_is_unchanged(self):
        changed=deepcopy(self.rows)
        row=next(r for r in changed if r["status"]=="redirected")
        row.update(status="selected",reason=None)
        with self.assertRaisesRegex(ValueError,"wrong selected owner"):
            audit._bind(self.doc,self.cases,changed)
