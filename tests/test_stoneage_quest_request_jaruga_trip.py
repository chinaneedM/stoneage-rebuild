from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_jaruga_trip as t
from tests.test_stoneage_quest_request_jaruga_lab import advance


class JarugaTrip(unittest.TestCase):
    def test_same_profile_six_confirmations_including_the_visit(self):
        report = t.lab_report()
        self.assertFalse(any(report["limits"].values()))
        a, b, full = report["profiles"]
        for row in (a, b, full):
            self.assertEqual((row["steps"], row["placements"]), (6484,39))
            self.assertNotIn(2485, row["items"])
        for row in (a,b):
            self.assertEqual(row["items"], [2465,2467,2478,2484])
            self.assertEqual((row["reopens"], row["commits"]), (12,6))
        self.assertEqual(full["items"], [2465,2467,2484])
        self.assertTrue(full["held_full"])
        self.assertEqual((full["reopens"], full["commits"]), (11,5))

    def test_held_if_full_or_on_wrong_side(self):
        with t._Trip("12") as trial:
            for _ in range(9):
                self.assertTrue(advance(trial))
            self.assertEqual(trial.open(t.follow.PATHS[5]), "held")
            self.assertTrue(advance(trial))
            self.assertEqual(trial.open(t.follow.PATHS[5]), "held")
            self.assertTrue(advance(trial))
            self.assertIsNone(trial.next)
            trial.reload()
            self.assertEqual(len(trial.snapshot.session.player_state.inventory), 15)

    def test_last_free_slot_retry_keeps_both_task_flags(self):
        with t._Trip("11") as trial:
            for _ in range(10):
                self.assertTrue(advance(trial))
            saved = trial.store.load(t.travel.SLOT)
            flags = trial.snapshot.session.world_flags
            step = trial.next
            self.assertEqual(step.incoming, ((19,2478),))
            for fault in (("factory",0), ("insert",0)):
                token, reply = t.seq._ready(trial, step)
                self.assertEqual(trial.respond(step.path, token, reply, fault=fault), "aborted")
                trial.reload()
                self.assertEqual(trial.store.load(t.travel.SLOT), saved)
            with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                token, reply = t.seq._ready(trial, step)
                self.assertEqual(trial.respond(step.path, token, reply), "rejected")
            trial.reload()
            self.assertTrue(advance(trial))
            self.assertEqual(trial.snapshot.session.world_flags, flags)
            self.assertEqual(trial.open(step.path), "held")
            self.assertTrue(advance(trial))
            self.assertTrue(trial.clean())

    def test_station_identity_and_one_way_proof(self):
        a, b = t.visit.source_scope()["routes"]
        with self.assertRaises(ValueError):
            t._link(a, 5, 3)
        bad = deepcopy(b)
        bad["placements"] = a["placements"][::-1]
        with self.assertRaises(ValueError):
            t._link(bad, 5, 3)
        with self.assertRaises(ValueError):
            t._Trip("13")
