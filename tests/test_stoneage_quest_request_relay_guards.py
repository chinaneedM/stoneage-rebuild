from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_relay_guards as guard


class RelayGuards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = guard.relay.load_report()
        guard.relay.verify(cls.doc)
        cls.main = cls.doc["observation"]["main"]
        cls.rows = cls.doc["observation"]["controls"]
        cls.cases = {c.tag: c for c in guard.relay.controls()}

    def test_observations_and_local_sites_have_separate_counts(self):
        report = guard.summary()
        self.assertEqual((report["controls"], report["paired_controls"]), (31, 30))
        self.assertEqual(report["observation_only"], ["last-slot"])
        self.assertEqual(report["local_only_full_end"], [[4, 32], [4, 32, 33]])
        self.assertEqual(report["local_held"], 18)
        self.assertEqual(len(report["held_by_control"]), 9)
        self.assertEqual(sum(map(len, report["held_by_control"].values())), 16)
        self.assertEqual(report["local_aborts"], {"factory": 6, "insert": 6})
        self.assertEqual((report["external_changes_rejected"], report["successful_retries"]), (4, 6))
        self.assertFalse(any(report["limits"].values()))

    def test_same_post_does_not_authorize_missing_flag_or_double_debit(self):
        writes = Counter()
        lab = guard.lab
        save = lab.LocalFilesystemPersistenceStore.save

        def count(store, slot, payload):
            writes[store.root] += 1
            save(store, slot, payload)

        with patch.object(lab.LocalFilesystemPersistenceStore, "save", count):
            _, _, contrasts = guard._held(self.cases, self.rows, self.main)
        self.assertEqual(list(writes.values()), [1] * 18)
        self.assertEqual(len(contrasts), 6)
        for index, event in enumerate((32, 33, 34)):
            missing, duplicate = contrasts[2*index:2*index+2]
            self.assertEqual(missing["active"], [])
            self.assertEqual(duplicate["active"], [event])
            self.assertEqual(missing["cleared"], [5+index])
            self.assertEqual(duplicate["cleared"], [5+index, 6+index])
            for row in (missing, duplicate):
                self.assertEqual(row["event"], event)
                self.assertEqual(row["grant"], [5+index, 2606-index])
                self.assertEqual(row["locally_held_at"], [41, 42])
                self.assertEqual(self.rows[row["tag"]]["post"], self.main[2*index+1]["post"])

    def test_relaxing_the_lab_guard_changes_the_result(self):
        with patch.object(guard.lab._Trial, "open", return_value="complete"):
            with self.assertRaises(ValueError):
                guard._held(self.cases, self.rows, self.main)

    def test_unverified_or_substituted_observations_rejected(self):
        for tag, field, value in (("1-duplicated", "cleared", [5]), ("3-missing-now", "inserted", []),
                                  ("5-factory", "cleared", []), ("1-removed", "stop", "_rand")):
            doc = deepcopy(self.doc)
            doc["observation"]["controls"][tag][field] = value
            with patch.object(guard.relay, "load_report", return_value=doc), self.assertRaises(ValueError):
                guard.summary()
        cases = dict(self.cases)
        cases["1-duplicated"] = cases["1-missing-now"]
        with self.assertRaises(ValueError):
            guard._held(cases, self.rows, self.main)

    def test_no_reward_on_interrupted_grant_and_no_external_debit(self):
        lab = guard.lab
        with lab._Trial() as trial:
            leg = lab._legs()[0]
            site = leg.sites[0]
            initial = trial.store.load(lab.SLOT)
            for tag in ("0-insert", "0-factory", "fills"):
                guard._attempt(trial, leg, site, self.cases[tag], self.rows[tag])
                self.assertEqual(trial.store.load(lab.SLOT), initial)
            with self.assertRaises(ValueError):
                guard._attempt(trial, leg, site, self.cases["fills"], dict(self.rows["fills"], cleared=[5]))
            self.assertTrue(trial.clean())
        for index in (1, 3, 5):
            lost = self.rows[f"{index}-removed"]
            self.assertEqual(lost["cleared"], [])
            self.assertEqual(lost["selected"][-1], [5, 1])
            for fault in ("factory", "insert"):
                row = self.rows[f"{index}-{fault}"]
                self.assertEqual(row["cleared"], self.main[index]["cleared"])
                self.assertEqual(row["inserted"], [])
                self.assertEqual(row["post"][1:], self.main[index]["post"][1:])

    def test_fault_draft_cannot_pass_with_the_completed_reward(self):
        lab = guard.lab
        leg = lab._legs()[1]
        draft = lab._stage(lab._fixture(leg.before, leg.sites[0]), leg, "factory")
        guard._compare(draft, self.rows["1-factory"]["post"])
        with self.assertRaises(ValueError):
            guard._compare(draft, self.main[1]["post"])
        with self.assertRaises(ValueError):
            guard._compare(draft, [[], [], [4, 32], 1, 21])


if __name__ == "__main__":
    unittest.main()
