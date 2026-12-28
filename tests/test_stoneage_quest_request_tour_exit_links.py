import unittest

from tools import stoneage_quest_request_tour_exit_links as audit


class TourExitLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=audit.report()

    def test_four_starts_and_source_population(self):
        self.assertEqual(self.d["summary"]["starts"],4)
        self.assertEqual(self.d["summary"]["carried_steps"],48)
        self.assertEqual(self.d["summary"]["existing_alternatives"],144)
        self.assertEqual(self.d["summary"]["evidence_levels"],{"raw_trial":72,"marked_digest":72})

    def test_each_step_has_exact_carried_input(self):
        for h in self.d["histories"]:
            prior=h["initial"]
            for s in h["steps"]:
                self.assertEqual(s["before"],prior)
                self.assertEqual(len(s["alternatives"]),3)
                self.assertTrue(all(r["before"]==prior for r in s["alternatives"]))
                prior=s["post"]
            self.assertEqual(h["terminal"]["before"],prior)

    def test_stop_is_not_return(self):
        self.assertEqual(self.d["summary"]["returned"],60)
        self.assertEqual(self.d["summary"]["stopped"],84)
        for h in self.d["histories"]:
            for s in h["steps"]:
                for r in s["alternatives"]:
                    self.assertEqual("post" in r,r["returned"])
                    self.assertEqual("partial_snapshot" in r,not r["returned"])
                    self.assertEqual(r["stop"],"return" if r["returned"] else "_NPC_RandItemGet")

    def test_four_first_withdrawals_preserve_original_flags(self):
        self.assertEqual(self.d["summary"]["withdrawal_levels"],{"raw_trial":2,"marked_digest":2})
        for w in self.d["withdrawals"]:
            r=w["withdrawal"]
            self.assertTrue(r["returned"])
            self.assertEqual(r["post"],[[],*r["before"][1:]])
            self.assertEqual(w["standard_differences"],["end"] if w["start"][1]==5 else [])
            self.assertEqual(w["independent_standard_result"],"unmatched" if w["start"][1]==5 else "confirmed_remove")
            self.assertFalse(w["continuous"])
            self.assertFalse(w["reissued"])

    def test_marked_reference_does_not_claim_raw_phase(self):
        for w in self.d["withdrawals"]:
            r=w["withdrawal"]
            self.assertEqual(r["position"][0],"marked_sha256" if r["level"]=="marked_digest" else "trials")
        self.assertFalse(self.d["limits"]["marked_raw_phases"])

    def test_terminal_service_still_unresolved(self):
        self.assertEqual(self.d["summary"]["terminal_stops"],4)
        for h in self.d["histories"]:
            self.assertEqual(h["terminal"]["stop"],"_NPC_EventAddPet")
            self.assertNotIn("post",h["terminal"])

    def test_cleanup_crosslinks_remain_independent(self):
        self.assertTrue(self.d["cleanup_links"])
        self.assertTrue(all(r["same_input_only"] and r["start"][0]=="jaruga/event/oev_0"
                            for r in self.d["cleanup_links"]))
        self.assertEqual(self.d["summary"]["continuous_withdrawal_reissues"],0)
        self.assertEqual(self.d["summary"]["new_callbacks"],0)
