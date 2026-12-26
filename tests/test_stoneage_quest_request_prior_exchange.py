from collections import Counter
from copy import deepcopy
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_prior_exchange as bridge


class PriorExchange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = bridge.report()
        cls.entries = cls.doc["entries"]
        cls.by_key = {(r["script"], r["ordinal"]): r for r in cls.entries}
        _, cls.table = bridge.accept.collect()
        cls.ledger = bridge.pending.catalogue()
        cls.sites = bridge.audit_sites()

    def test_rebinds_exactly_the_prior_subset(self):
        subset = {(r["script"], r["ordinal"]): r["section"] for r in self.table
                  if r["number"] == -1 and r["classification"] == bridge.CLASSIFICATION}
        self.assertEqual(len(self.by_key), 51)
        self.assertEqual({k: r["section"] for k, r in self.by_key.items()}, subset)
        self.assertEqual(Counter(r["evidence"] for r in self.entries),
                         dict(site_checks=22, handoff=5, remaining=24))
        self.assertEqual(self.doc["summary"], dict(
            sections=51, scripts=27, opened=51, confirmed=48, accepted=47, full_grant=44,
            counts=dict(ack_only=3, no_accept=1, observed_bag_only=14, debit_conflict=21,
                        currency=4, unresolved_dr=5, centre_only=3),
            parsed_groups=69, opened_groups=60, missing_groups=9,
            replay_inputs=46, site_replays=55, paid_lab_inputs=36))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc, json.loads(json.dumps(self.doc)))
        self.assertEqual(bridge.digest(self.entries), self.doc["entries_sha256"])
        self.assertEqual(self.doc["entries_sha256"],
                         "c6b4b072c3beb4cdeae9403bb2a63e0ab28cb6db474cfe2b1d12fdf7663443b3")

    def test_branches_are_section_local_and_dr_is_not_interpreted(self):
        missing = {(f"sainasu/event/nevent03_{i}", n): list(range(n+1, 4))
                   for i in (1, 2, 3) for n in (1, 2)}
        self.assertEqual({k: r["missing_groups"] for k, r in self.by_key.items()
                          if r["missing_groups"]}, missing)
        self.assertEqual(self.by_key["poru/boy05", 0]["opened_groups"], list(range(1, 7)))
        for row in self.entries:
            self.assertEqual(not row["opened_groups"], row["status"] == "unresolved_dr")

    def test_final_confirmation_does_not_prove_acceptance_or_grant(self):
        for n in (6, 7, 8):
            row = self.by_key["jaruga/event/bait_03c2", n]
            self.assertTrue(row["opened"])
            self.assertFalse(row["confirmed"] or row["accepted"] or row["full_grant"])
        row = self.by_key["jaruga/event/bait_03b2", 7]
        self.assertTrue(row["confirmed"])
        self.assertFalse(row["accepted"] or row["full_grant"])
        self.assertEqual(row["review"], "final_without_acceptance")
        self.assertEqual({k for k, r in self.by_key.items() if r["accepted"] and not r["full_grant"]},
                         {(f"sainasu/event/nevent03_{i}", 0) for i in (1, 2, 3)})

    def test_grant_and_paid_lab_do_not_extend_bag_replay(self):
        for row in self.entries:
            self.assertEqual(bool(row["replay_inputs"]), row["status"] == "observed_bag_only")
            self.assertEqual(row["site_replays"], row["replay_inputs"] * len(row["sites"]))
            self.assertEqual(row["paid_lab_inputs"], 9 if row["status"] == "currency" else 0)
            if row["status"] == "centre_only":
                self.assertFalse(row["sites"])
                self.assertTrue(row["full_grant"])
                self.assertEqual(row["review"], "single_cell_missing_delay_and_presence")

    def test_duplicate_section_digest_swap_and_site_drift_fail_closed(self):
        part = [r for r in self.table if r["classification"] == bridge.CLASSIFICATION]
        for change in (dict(script=part[1]["script"], ordinal=part[1]["ordinal"]),
                       dict(ordinal=False), dict(section="0" * 64), dict(group="paired"), dict(fixed=[])):
            bad = [dict(part[0], **change)] + part[1:]
            with self.subTest(change=change), self.assertRaises(ValueError):
                bridge._join(bad, self.ledger, self.sites)
        for field, value in (("evidence", "site_checks"), ("decision", "observed_bag_only")):
            bad = deepcopy(self.ledger)
            next(r for r in bad["rows"] if r["decision"] == "unresolved_dr")[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                bridge._join(self.table, bad, self.sites)

    def test_replay_rejects_duplicated_site_keyword_or_paid_input(self):
        indexed, previous = bridge._join(self.table, self.ledger, self.sites)
        old = [(s, 0) for s in bridge.legacy.sample_index().values() if s.decision == bridge.legacy.REPLAY]
        pairs = old + list(bridge.remaining.replay_candidates())
        sample, keyword = pairs[-1]
        for invalid in (pairs + pairs[-1:], pairs[:-1], pairs[:-1] + [(sample, keyword + 1)],
                        pairs[:-1] + [(replace(sample, path="other"), keyword)]):
            with self.assertRaises(ValueError):
                bridge._replays(indexed, previous, invalid)
        paid = bridge.ticket.replay_candidates()
        with patch.object(bridge.ticket, "replay_candidates", return_value=paid + paid[:1]):
            with self.assertRaises(ValueError):
                bridge._replays(indexed, previous, pairs)


if __name__ == "__main__":
    unittest.main()
