"""Public event 1 controls and synthetic contradictions to the receipts."""
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_one_evidence as evidence


class OneEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = evidence._load(*evidence.Q28)
        cls.shard = json.loads(evidence.tables.read(evidence.tables.SHARD))
        cls.first = evidence.first.load_report()
        cls.obs = cls.first["observations"]
        cls.drafts = evidence.birth.report()
        cls.six = evidence.starter.report()
        home = evidence.birth.home
        cls.modern = evidence._load(home.BASE, home.PIN)["result"]

    def reject(self, record, **changes):
        with self.subTest(keys=list(changes)), patch.dict(record, changes), self.assertRaises(ValueError):
            evidence._audit(self.source, self.shard, self.first, self.drafts, self.six, self.modern)

    def test_three_distinct_contacts_and_no_claim_about_field_reads(self):
        doc = evidence.audit()
        self.assertEqual(doc["births"], [3, 4])
        self.assertEqual([(r["position"], r["ordinal"], r["replies"], r["change_page"],
                           r["change_reply"], r["decline_page"]) for r in doc["rows"]], [
            ([3110, 16, 15], 1, [4, 1], 1, 4, 1),
            ([20105, 16, 20], 3, [32, 4, 32, 32, 32, 1], 6, 1, 2),
            ([3110, 16, 15], 0, [4, 1], 2, 1, 1)])
        self.assertEqual([(r["item"], r["backup_type"], r["backup_level"]) for r in doc["items"]],
                         [(2401, 16, 0), (2427, 15, 10)])
        self.assertEqual((doc["fixture_gold"], doc["fixture_field17"], doc["empty_slot"]), (99, 20, 5))
        self.assertEqual((doc["draft_gold"], doc["draft_field17"], doc["draft_slot"]), (1_000_000, 60, 11))
        self.assertEqual((doc["modern_gold"], doc["controls"]), (10_000_000, 19))
        self.assertIsNone(doc["gold_read"])
        self.assertIsNone(doc["field17_read"])
        for key in ("field_reads_verified", "flag_reads_verified", "gold_action", "configured_gold_observed",
                    "gameplay_verified"):
            self.assertIs(doc[key], False)
        with self.assertRaises(TypeError):
            evidence.audit(root=None)

    def test_wrong_owner_order_and_rewriting_the_unnumbered_pickup_fail(self):
        script = self.source["source_scripts"][1]
        held, earlier, combine, pickup = script["events"]
        self.reject(self.source["source_creates"][1], create_ordinal=True)
        self.reject(script, events=[earlier, held, combine, pickup])
        self.reject(held, condition_literal="ITEM=1984")
        self.reject(combine, commands=dict(GetItem=["1984"], DelItem=["1983*1", "1982"]))
        self.reject(pickup, event_no=1)
        self.reject(pickup, condition_literal="NOWEV=1&ITEM!=2401")
        self.reject(pickup, section_sha256="0"*64)
        self.reject(self.first["sources"], sites=list(reversed(self.first["sources"]["sites"])))

    def test_wrong_decline_reply_and_early_writes_are_not_equivalent(self):
        take, pickup, delivery = self.obs["route"]
        self.reject(take, changes=[[2, [["take", 1]]]])
        self.reject(take, fields=[[], [], []])
        self.reject(take, post=[[], [True], [], 1, 20])
        self.reject(pickup, selected=[[3, 1]]*7)
        self.reject(pickup, headers=list(reversed(pickup["headers"])))
        self.reject(pickup, replies=[4, 32, 32, 32, 32, 1])
        self.reject(pickup, decline=1)
        self.reject(pickup, changes=[[2, [["create"], ["insert"]]]])
        self.reject(delivery, replies=[4, 1.0])
        self.reject(delivery, post=[[[5, 2427]], [1], [1], 1, 20])
        self.reject(delivery, changes=[[2, [["remove"], ["clear", 1], ["finish", 1]]]])

    def test_cannot_replace_occupied_slots_or_borrow_the_other_wallet(self):
        self.reject(self.first, balance=10_000_000)
        self.reject(self.first["limits"], field17_meaning=True)
        self.reject(self.six, draft_sha256="0"*64)
        self.reject(self.six["limits"], actual_inventory=True)
        self.reject(self.drafts["setup"], GOLD=1_000_000)
        self.reject(self.modern, native_execution_verified=True)
        self.reject(self.modern["trips"][4], balance=99)
        for birth, rows in self.six["contacts"]:
            draft = self.drafts["drafts"][birth-1]
            self.reject(draft, gold=10_000_000)
            self.reject(draft, field17=20)
            self.reject(rows[1], inserted=[5])
            self.reject(rows[2], cleared=[5])
            self.reject(rows[2], post=self.obs["route"][2]["post"])

    def test_alternatives_failed_grants_and_capacity_are_controls_only(self):
        controls = self.obs["controls"]
        self.reject(controls["missing_cancel"], changes=[])
        self.reject(controls["missing_keep"], post=[[], [], [], 1, 19])
        self.reject(controls["other_now"], selected=controls["both_now"]["selected"])
        self.reject(controls["other_end"], post=[[[5, 2401]], [1], [], 1, 20])
        self.reject(controls["held"], selected=[[3, 1]])
        self.reject(controls["earlier_message"], inserted=[5])
        self.reject(controls["double"], cleared=[5])
        self.reject(controls["lost"], changes=self.obs["route"][2]["changes"])
        self.reject(controls["arrives"], inserted=[5])
        self.reject(controls["1_insert"], requested=[])
        self.reject(controls["2_factory"], post=self.obs["route"][2]["post"])
        self.reject(self.obs["loaded"]["14"][2], inserted=[5])
        self.reject(self.obs["loaded"]["15"][1], inserted=[20])

    def test_both_item_tables_and_the_effect_boundary_must_agree(self):
        self.reject(self.shard, source_itemset0710_rows_sha256_provenance="0"*64)
        for n in (2401, 2427):
            item, = [r for r in self.source["source_items"] if r["item_ID"] == n]
            self.reject(item["source_rows"][0], row=True)
            self.reject(item["source_rows"][1], sha256="0"*64)
            control = next(r for r in self.source["source_item_control_columns"] if r["item_ID"] == n)
            self.reject(control, actual_item_effect_executed=True)
            for column, value in ((2, "0"*64), (4, 24130), (6, "1"), (7, "9"), (10, [1])):
                rows = list(self.shard["rows"])
                index = next(i for i, row in enumerate(rows) if row[0] == n)
                rows[index] = rows[index].copy()
                rows[index][column] = value
                self.reject(self.shard, rows=rows)
