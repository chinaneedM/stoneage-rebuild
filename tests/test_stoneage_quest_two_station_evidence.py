"""The public receipts must agree without merging their different fixtures."""
import unittest
from unittest.mock import patch

from tools import stoneage_quest_two_station_evidence as evidence


class TwoStationEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = evidence.frozen_catalogue()
        cls.npc = evidence.read(evidence.NPC)
        cls.source = evidence._load(*evidence.Q26)
        cls.branches = evidence.branch.load_report()
        cls.drafts = evidence.birth.report()
        cls.contacts = evidence.inputs.report()
        cls.prior = evidence.windows.report()
        cls.restored = evidence.readback.report()
        cls.observed = cls.branches["observations"]["2"]

    def check_documents(self):
        return evidence._audit(self.cat, self.npc, self.source, self.branches, self.drafts,
                               self.contacts, self.prior, self.restored)

    def reject(self, row, **changes):
        with self.subTest(changes=changes), patch.dict(row, changes), self.assertRaises(ValueError):
            self.check_documents()

    def test_only_two_local_empty_bags_are_reported(self):
        result = evidence.audit()
        self.assertEqual(result["rows"], [
            dict(birth=1, start=[1006, 15, 22], field30=1, sp=0, origin=22, target=21, issued=2415, returned=2414),
            dict(birth=2, start=[2006, 20, 16], field30=2, sp=1, origin=21, target=22, issued=2414, returned=2415)])
        self.assertEqual([(s["site"], s["position"], s["request_sp"]) for s in result["sites"]],
                         [(21, [2000, 55, 92], [1, 2]), (22, [1000, 57, 124], [0, 3])])
        self.assertEqual((result["configured_gold"], result["draft_gold"], result["fixture_gold"]),
                         (10_000_000, 1_000_000, 99))
        self.assertEqual((result["empty_slot"], result["after_event1_slot"], result["readback_items"]), (5, 6, 6))
        for field in ("configured_gold_observed", "gold_read", "gold_action", "flag_reads_verified",
                      "empty_readback", "gameplay_verified"):
            self.assertIs(result[field], False)
        with self.assertRaises(TypeError):
            evidence.audit(root=None)

    def test_source_must_bind_create_script_condition_actions_and_catalogue(self):
        script = self.source["source_scripts"][0]
        clean, delivery, request = script["events"]
        create = self.source["source_creates"][0]
        section, = [s for s in self.cat["source_event_blocks"]
                    if s["script_path"] == script["path"] and s["script_block_ordinal"] == 1]
        self.reject(create, script_path=self.source["source_scripts"][1]["path"])
        self.reject(create, create_ordinal=False)
        self.reject(create, borncorner=[55, 91, 55, 91])
        self.reject(script, sha256="0"*64)
        self.reject(clean, commands={})
        self.reject(request, source_SP_literals_in_order=[2, 1])
        self.reject(request, condition_literal="LV>0")
        self.reject(delivery, commands=dict(delivery["commands"], DelItem=["2414"]))
        self.reject(section, end_set_flags=[])
        self.reject(section, source_End_found=1)
        self.reject(self.branches["sources"], sites=self.branches["sources"]["sites"][1:])

    def test_draft_balance_and_field30_are_distinct_from_setup_and_elder(self):
        self.reject(self.drafts["setup"], GOLD=1_000_000)
        for draft in self.drafts["drafts"][:2]:
            self.reject(draft, gold=10_000_000)
            self.reject(draft, field30=draft["elder"])
            self.reject(draft, level=True)
            self.reject(draft, field17=20)
        self.reject(self.contacts, actor_sha256="0"*64)
        self.reject(self.prior, balance=10_000_000)
        self.reject(self.branches, balance=1_000_000)
        self.reject(self.restored, event_sha256="0"*64)

    def test_sp_bits_use_ordered_groups_and_omission_blocks_the_control(self):
        matrix = self.observed["matrix"]
        for key, swap in (("0", "1"), ("1", "2"), ("6", "4"), ("9", "8")):
            self.reject(matrix, **{key: matrix[swap]})
        self.reject(self.restored, getter_columns=[4, 5, 6, 8, 9, 17, 59, 30])
        self.reject(self.restored["limits"], live_save=True)
        original, _, missing = self.restored["rows"][:3]
        self.reject(original, bag=[])
        self.reject(original, openings=[[21, 1]])
        self.reject(missing, openings=original["openings"])
        self.reject(missing, fields=original["fields"])

    def test_empty_draft_rejects_wrong_station_fields_headers_or_reply(self):
        for case in self.contacts["cases"][:4:2]:
            self.reject(case, origin=case["target"])
            self.reject(case, bag="six")
            request, delivery = case["pair"]
            self.reject(request, fields=[[8, 9, 30], [8, 30], []])
            self.reject(request, selected=[[2, True], [2, 1], None])
            self.reject(request, headers=[[12, 232], [1, 231]])
            self.reject(delivery, replies=[4, 1.0])
            self.reject(delivery, decline=1)
            self.reject(delivery, fields=[[], [30], []])
            self.reject(delivery, stop="_rand")

    def test_physical_effects_and_flags_cannot_be_inferred_from_final_item(self):
        request, delivery = self.observed["routes"]["1"]
        self.reject(request, fields=[[], [], []])
        self.reject(request, changes=[[1, [["take", 2], ["create"], ["insert"]]]])
        self.reject(request, post=[[[5, 2415]], [], [], 1, 20])
        self.reject(delivery, requested=[2415])
        self.reject(delivery, cleared=[6])
        self.reject(delivery, inserted=[])
        self.reject(delivery, changes=[[1, delivery["changes"][0][1]]])
        self.reject(delivery, post=[[[5, 2414]], [2], [2], 1, 20])

    def test_post_event1_control_cannot_substitute_for_the_empty_pair(self):
        prior, = [r for r in self.prior["cases"] if r["field30"] == 2 and "delivery" in r]
        self.reject(self.prior, initial=[[], [], [], 1, 20])
        self.reject(prior, origin=22)
        self.reject(prior["request"], fields=[[8, 30], [8, 17, 30], []])
        self.reject(prior["delivery"], inserted=[5])
        self.reject(prior["delivery"], post=[[[5, 2427], [6, 2415]], [], [2], 1, 20])
        self.reject(prior, revisit=prior["faults"]["factory"]["revisit"])
