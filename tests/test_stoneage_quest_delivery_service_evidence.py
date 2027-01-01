import unittest
from copy import deepcopy
from collections import Counter

from tools import stoneage_quest_delivery_service_evidence as audit


class ServiceControls(unittest.TestCase):
    def setUp(self):
        self.owner=dict(script="unit",ordinal=3,group=2,section="digest")
        service=audit.transfers.inputs.SERVICE
        self.raw=dict(self.owner,witnesses=[dict(verdict="stopped",stop=service)])
        self.doc=dict(others=dict(entries=[self.raw]))
        self.old=dict(self.owner,result="service_stop",source="ordinary",references=[
            dict(source="minus",offset=0,result="opening_only"),
            dict(source="others",offset=0,result="service_stop",trace=audit.digest(self.raw))])
        self.row=dict(self.owner,index=20,stop=service)
        self.group=dict(group=2,status="service_stop",earlier="service_stop",
                        transfer=dict(index=20,trace=audit.digest(self.row)))
        self.current=[dict(role="ACCEPT",script="unit",ordinal=3,section="digest",groups=[self.group])]

    def bind(self):
        return audit._bind(self.current,[self.old],self.doc,dict(transfer=[self.row]))

    def test_repeat_is_one_target(self):
        r,=self.bind()
        self.assertEqual(r["service"],"transfer")
        self.assertEqual(len(r["observations"]),2)

    def test_reject_different_service_despite_matching_trace(self):
        self.raw["witnesses"][0]["stop"]=audit.services.TEAM
        self.old["references"][-1]["trace"]=audit.digest(self.raw)
        with self.assertRaisesRegex(ValueError,"incompatible services"):
            self.bind()

    def test_reject_moved_section(self):
        self.row["section"]="moved"
        self.group["transfer"]["trace"]=audit.digest(self.row)
        with self.assertRaisesRegex(ValueError,"different current target"):
            self.bind()

    def test_reject_lost_and_repeated_targets(self):
        self.current[0]["groups"].append(deepcopy(self.group))
        with self.assertRaisesRegex(ValueError,"repeated group"):
            self.bind()
        self.current[0]["groups"].clear()
        with self.assertRaisesRegex(ValueError,"unconsumed"):
            self.bind()

    def test_exclude_changed_inputs_and_declines(self):
        sources=dict(evidence=[dict(kind="service_stop",stop=audit.services.PET),
                               dict(kind="transfer_stop",stop=audit.transfers.inputs.SERVICE),
                               dict(kind="service_stop",stop=audit.services.TEAM)])
        link=dict(fault=None,differences=[],changed=False)
        row=dict(comparisons=[dict(link,evidence_index=0,changed=True),dict(link,evidence_index=1),
                              dict(link,evidence_index=2),dict(link,evidence_index=0,fault="forced")])
        self.assertEqual(audit._stops("nonpairs",row,sources),[audit.services.TEAM])
        with self.assertRaisesRegex(ValueError,"confirmed roster"):
            audit._stops("rosters",dict(reply_reference=dict(scope="decline_only")),{})


class ServiceEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=audit.report()

    def test_complete_scope(self):
        report=self.report
        rows=report["entries"]
        summary=report["summary"]
        print("DELIVERY_SERVICE_SUMMARY "+audit.serialize(summary))
        self.assertEqual(len(rows),241)
        self.assertEqual(len({audit._key(r) for r in rows}),241)
        self.assertEqual((summary["earlier"],summary["repeated"]),(141,5))
        self.assertEqual(summary["sources"],dict(transfer=69,response=34,alternative=2,
                         outcomes=12,supplements=3,nonpairs=6,minus=77,rosters=38))
        self.assertEqual(Counter(r["category"] for r in rows),dict(paired=15,other_number=8,ordinary=146,roster=72))
        self.assertEqual(summary["services"],dict(transfer=70,random_item=76,add_pet=17,roster_check=78))
        self.assertEqual(summary["by_category"],dict(
            paired=dict(transfer=1,random_item=1,add_pet=10,roster_check=3),
            other_number=dict(random_item=1,add_pet=4,roster_check=3),
            ordinary=dict(transfer=69,random_item=74,add_pet=3),
            roster=dict(roster_check=72)))
        self.assertFalse(any(report["limits"].values()))

    def test_no_service_is_inferred_from_a_redirect_or_prefix(self):
        for row in self.report["entries"]:
            calls=row["observations"]
            self.assertTrue(calls)
            self.assertEqual({audit.KINDS[s] for c in calls for s in c["stops"]},{row["service"]})
            if calls[-1]["source"]=="transfer":
                self.assertEqual(row["service"],"transfer")
            if calls[-1]["source"] in ("response","alternative"):
                self.assertEqual(row["service"],"roster_check")
            self.assertNotIn(row["prior"],("masked","redirected","before_open"))
