import unittest
from copy import deepcopy

from tools import stoneage_quest_lifecycle_frontier as audit


class QuestLifecycleFrontier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=audit.report()

    def test_partition_by_original_section(self):
        rows=self.doc["entries"]
        self.assertEqual(len(rows),1349)
        self.assertEqual(len({(r["script"],r["ordinal"]) for r in rows}),1349)
        self.assertEqual(len({r["script"] for r in rows}),295)
        self.assertEqual(self.doc["summary"]["groups"],2732)

    def test_group_coverage(self):
        roles=self.doc["summary"]["roles"]
        for role in audit.ROLES:
            self.assertEqual(roles[role]["sections"],audit.ROLES[role])
            self.assertEqual(roles[role]["groups"],audit.GROUPS[role])
        self.assertEqual(roles["ACCEPT"]["exceptions"],15)
        self.assertEqual(roles["MESSAGE"]["exceptions"],5)
        for r in self.doc["entries"]:
            self.assertEqual([g["group"] for g in r["groups"]],list(range(1,len(r["groups"])+1)))
            self.assertTrue(all(g["observations"] for g in r["groups"]))

    def test_accept_statuses_preserved(self):
        self.assertEqual(self.doc["summary"]["roles"]["ACCEPT"]["states"],
            {"returned":135,"service_stop":141,"declined":4,"comparison_only":93,
             "opening_only":240,"masked":23,"redirected":16,"before_open":2})

    def test_request_and_joint_not_promoted(self):
        rows=[r for r in self.doc["entries"] if r["role"]=="REQUEST"]
        self.assertEqual(sum(len(r["joint"]) for r in rows),11)
        self.assertEqual(self.doc["summary"]["roles"]["REQUEST"]["states"]["different_input_only"],10)
        self.assertTrue(all(j["status"]=="joint_opening_only" for r in rows for j in r["joint"]))

    def test_message_replies_are_independent(self):
        groups=[g for r in self.doc["entries"] if r["role"]=="MESSAGE" for g in r["groups"]]
        self.assertTrue(any(g["comparisons"] for g in groups))
        self.assertTrue(all(v["status"] in ("independent_reply","independent_silent")
                            for g in groups for v in g["comparisons"]))
        self.assertTrue(all(g["status"]!="returned" for g in groups))

    def test_cleanup_controlled_only(self):
        self.assertEqual(self.doc["summary"]["roles"]["CLEAN"]["states"],{"controlled_return":7})

    def test_source_exception_retained(self):
        rows=[r for r in self.doc["entries"] if r["holds"] or not r["closed"] or r["number"] is None]
        self.assertTrue(all(r["next"]=="source_exception" for r in rows))

    def test_runtime_contracts_separate(self):
        s=self.doc["summary"]
        self.assertEqual(s["fixture_sections"],22)
        self.assertEqual(s["exchangeman_gameplay_enabled_sections"],0)
        self.assertEqual(s["courier_recipient_sites"],4)
        self.assertEqual(s["courier_grant_sites"],4)
        self.assertEqual(s["courier_recipient_stages"],12)
        self.assertFalse(self.doc["runtime"]["courier"]["genuine_birth_to_delivery"])
        self.assertTrue(all(r["runtime"] in ("not_enabled","isolated_fixture_only","observed_bag_replay_only") for r in self.doc["entries"]))
        self.assertEqual(s["observed_replay_sections"],14)
        fixtures=self.doc["runtime"]["exchangeman_fixtures"]
        observed=self.doc["runtime"]["exchange_observed_replay_sections"]
        self.assertEqual({r["decision"] for r in observed},{"observed_bag_only"})
        self.assertEqual(len({(r["script"],r["ordinal"]) for r in fixtures}&{(r["script"],r["ordinal"]) for r in observed}),0)
        self.assertEqual(s["exchange_decisions"],{"observed_bag_only":14,"debit_conflict":21,"no_accept":1,"ack_only":3,"centre_only":3,"currency":4,"unresolved_dr":5})

    def test_foreign_group_and_duplicate_primary_rejected(self):
        row=next(r for r in self.doc["entries"] if r["role"]=="ACCEPT" and r["groups"])
        rows={(row["script"],row["ordinal"]):deepcopy(row)}
        fake=dict(script=row["script"],ordinal=row["ordinal"],group=1,section=row["section"])
        with self.assertRaises(ValueError):
            audit._group(rows,"MESSAGE",fake)
        with self.assertRaises(ValueError):
            audit._group(rows,"ACCEPT",dict(fake,section="invalid"))
        with self.assertRaises(ValueError):
            audit._primary(rows,"ACCEPT",fake,"bad",0,"returned")

    def test_never_authorize_write(self):
        self.assertTrue(all(not v for v in self.doc["limits"].values()))
