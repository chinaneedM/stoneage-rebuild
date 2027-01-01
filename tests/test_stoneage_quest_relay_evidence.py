"""Reject transfers between archived relay fixtures that look similar."""
import unittest
from tools import stoneage_quest_relay_evidence as relay


class RelayEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalogue = relay.evidence.pinned(*relay.evidence.PINS["catalogue"])

    def setUp(self):
        self.data = relay.records()
        self.chains = self.data["sequence"]["observation"]["entrance"]["chains"]

    def inspect(self):
        return relay.inspect(self.data,self.catalogue)

    def test_later_trial_preserves_every_predecessor(self):
        observed = relay.renewal_summary(self.data, relay.renewal_receipt())
        self.assertEqual(observed["carried_slots"],dict(relay=8,before_interlock=8,
                                                     relay_first=9,interlock_first=9))
        self.assertTrue(observed["issuer_opening_removed"])
        self.assertFalse(observed["recipient_service_return"])

    def test_different_prior_slot_order_not_interchangeable(self):
        result = relay.renewal_receipt()
        a = relay.evidence.one(result["rows"],case="relay_first")
        b = relay.evidence.one(result["rows"],case="interlock_first")
        a["accepted"] = b["accepted"]
        with self.assertRaisesRegex(ValueError,"renewal slot"):
            relay.renewal_summary(self.data,result)

    def test_debit_and_interruption_are_distinct_branches(self):
        for change in (dict(issuer_open_removed=[]),dict(recipient_successor=True),
                       dict(recipient_stopped=False),dict(recipient_confirm_removed=[5]),
                       dict(decline_unchanged=False)):
            with self.subTest(change=change):
                result = relay.renewal_receipt()
                relay.evidence.one(result["rows"],case="relay").update(change)
                with self.assertRaises(ValueError):
                    relay.renewal_summary(self.data,result)

    def test_no_inferred_sentinel_or_service_result(self):
        for key in ("sentinel_semantics_proven","travel_verified","reward_granted","random_service_executed"):
            with self.subTest(key=key):
                result = relay.renewal_receipt()
                result[key] = True
                with self.assertRaisesRegex(ValueError,"renewal scope"):
                    relay.renewal_summary(self.data,result)

    def test_same_end_flags_do_not_prove_same_bag(self):
        result = self.inspect()
        first,last = result["observed_level_30_orders"]
        self.assertNotEqual(first,last)
        self.assertEqual(sorted(r[1] for r in first),sorted(r[1] for r in last))
        self.assertEqual(result["fixed"]["archived_end"], [4])
        self.assertEqual(result["fixed"]["lab_active"], [4])
        self.assertFalse(result["fourth_voucher_obtained"])

    def test_full_bag_attempt_is_not_receipt(self):
        self.chains["full_relay"][2]["inserted"] = [5]
        with self.assertRaisesRegex(ValueError,"fixed full bag"):
            self.inspect()

    def test_archived_completion_cannot_replace_lab_state(self):
        self.data["lab"]["lab"]["retained"].update(now=[],end=[4])
        with self.assertRaisesRegex(ValueError,"isolated stop"):
            self.inspect()

    def test_same_flag_set_with_reordered_bag_rejected(self):
        self.chains["relay_first"][-1]["post"][0] = self.chains["interlock_first"][-1]["post"][0]
        with self.assertRaisesRegex(ValueError,"slot order"):
            self.inspect()

    def test_numbered_reward_cannot_be_a_repeat_voucher(self):
        self.chains["relay_first"][6]["post"][0][-1][1] = 2603
        with self.assertRaisesRegex(ValueError,"relay reward"):
            self.inspect()

    def test_no_grant_when_offer_declined(self):
        self.data["relay"]["observation"]["controls"]["later-branch"]["requested"] = [2603]
        with self.assertRaisesRegex(ValueError,"declined reissue"):
            self.inspect()

    def test_opening_inputs_do_not_share_scan_indices(self):
        rows = self.data["offers"]["scans"]
        rows[414] = rows[408]
        with self.assertRaisesRegex(ValueError,"independent offer"):
            self.inspect()

    def test_source_floor_is_not_a_live_visit(self):
        self.data["sequence"]["limits"]["live_alternate_position"] = True
        with self.assertRaisesRegex(ValueError,"natural route"):
            self.inspect()


if __name__ == "__main__":
    unittest.main()
