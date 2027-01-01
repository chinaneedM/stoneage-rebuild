import unittest
from copy import deepcopy

from tools import stoneage_quest_lifecycle_frontier as audit
from tools import stoneage_quest_request_source_exceptions as exceptions


class QuestLifecycleFrontier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=audit.report()
        cls.view=exceptions.report(cls.doc)

    def test_partition_by_original_section(self):
        rows=self.doc["entries"]
        self.assertEqual(len(rows),1349)
        self.assertEqual(len({(r["script"],r["ordinal"]) for r in rows}),1349)
        self.assertEqual(len({r["script"] for r in rows}),294)
        self.assertEqual(self.doc["summary"]["scripts"],295)
        self.assertEqual(self.doc["summary"]["event_scripts"],294)
        self.assertEqual(self.doc["summary"]["source_only_scripts"],1)
        self.assertEqual(self.doc["summary"]["groups"],2732)

    def test_zero_event_script_preserved_without_synthetic_section(self):
        row,=self.doc["source_only"]
        self.assertEqual(row["script"],"genout/msg_1006_18_22")
        self.assertEqual(row["owners"],[["genout/shop_m.create",13]])
        self.assertEqual(row["reason"],"no_event_controls")
        self.assertEqual(row["runtime"],"not_enabled")
        self.assertNotIn(row["script"],{r["script"] for r in self.doc["entries"]})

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

    def test_source_totals_preserve_both_denominators(self):
        summary = self.view["summary"]
        self.assertEqual(summary, dict(
            sections=22, scripts=14, conditions=18, create_references=17,
            section_create_pairs=33, already_grouped=2, original_groups=2732,
            time_groups=10, ticket_groups=20, structural_groups=2762, unresolved_dr=15,
            defect_positions=8, kinds=dict(time=10, dr=5, malformed=5,
                                          missing_end=1, missing_number=1)))
        self.assertFalse(any(self.view["limits"].values()))
        self.assertEqual(self.view["sources"]["frontier"], self.doc["sha256"])
        self.assertEqual(audit.digest([self.doc[k] for k in ("entries", "source_only", "runtime")]),
                         self.doc["sha256"])

    def test_same_condition_does_not_resolve_either_missing_control(self):
        rows = {r["kind"]: r for r in self.view["entries"]}
        end = rows["missing_end"]
        self.assertEqual((end["script"], end["ordinal"], end["number"]), ("poru/titan", 7, 65))
        blocks = audit.frozen_catalogue()["source_event_blocks"]
        peers = [blocks[i] for i in end["equal_condition_indices"]]
        self.assertEqual(len(peers), 8)
        self.assertTrue(all(b["raw_type"] == "MESSAGE" and b["event_number"] == -1
                            and b[exceptions.CONDITION] == end["condition"] for b in peers))
        missing = rows["missing_number"]
        self.assertIsNone(missing["number"])
        self.assertEqual(missing["equal_condition_indices"], [])
        self.assertTrue(end["group_states"] and missing["group_states"])

    def test_exceptions_have_separate_witnesses(self):
        rows = self.view["entries"]
        clocks = [r for r in rows if r["kind"] == "time"]
        self.assertEqual(sorted(i for r in clocks for i in r["time_indices"]), list(range(254)))
        self.assertEqual(sum(r["outcomes"].get("credit_without_debit", 0) for r in clocks), 27)
        self.assertTrue(all(len(r["owners"]) == 2 and r["outcomes"]["opened"] == 16 for r in clocks))
        tickets = [r for r in rows if r["kind"] == "dr"]
        self.assertEqual(len({r["section"] for r in tickets}), 5)
        self.assertEqual(len({r["condition"] for r in tickets}), 1)
        self.assertTrue(all(r["level_hits"] == [1, 9, 10] and r["unresolved"] == [2, 3, 4]
                            for r in tickets))
        self.assertTrue(all(not r["group_states"] for r in rows if r["kind"] == "malformed"))

    def test_exception_join_rejects_loss_repair_and_cross_binding(self):
        rows = self.view["entries"]
        # Reconstruct the pre-join projection, excluding lifecycle-only fields.
        added = {"lifecycle_index", "number", "holds", "group_states"}
        index = {exceptions._key(r): {k: v for k, v in r.items() if k not in added} for r in rows}
        originals = [self.doc["entries"][r["lifecycle_index"]] for r in rows]
        missing = next(r for r in originals if r["number"] is None)
        ticket = next(r for r in originals if r["syntax"] == "dr")
        other = next(r for r in originals if r["syntax"] == "dr" and r != ticket)
        cat = audit.frozen_catalogue()
        self.assertEqual(len(exceptions._bind(originals, index, cat)), 22)
        for reason, broken in (
            ("missing lifecycle exception", originals[:-1]),
            ("unexpected lifecycle exception", originals + originals[:1]),
            ("lifecycle mismatch", [dict(r, number=-1) if r is missing else r for r in originals]),
            ("lifecycle mismatch", [dict(r, section=other["section"]) if r is ticket else r
                                    for r in originals]),
            ("lifecycle mismatch", [dict(r, owners=r["owners"][:1]) if r["syntax"] == "time" else r
                                    for r in originals]),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                exceptions._bind(broken, index, cat)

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
