from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_jaruga_lab as j

t = j.travel


def advance(trial):
    step = trial.next
    if isinstance(step, t._Move):
        return trial.travel(*step.ticket)
    token, reply = j.seq._ready(trial, step)
    result = trial.respond(step.path, token, reply)
    for ack in step.replies[step.commit_index+1:]:
        result = trial.respond(step.path, result, ack)
    return result in ("closed", "committed")


class JarugaLab(unittest.TestCase):
    def test_journeys_reopen_or_stop_on_first_incomplete_grant(self):
        data = j.lab_report()
        self.assertFalse(any(data["limits"].values()))
        rows = data["trials"]
        self.assertEqual([r["commits"] for r in rows], [5,5,5,2,1,0])
        self.assertEqual([r["reopens"] for r in rows], [9,9,9,4,2,0])
        self.assertEqual([r["aborts"] for r in rows], [12,12,12,4,2,0])
        for r in rows[:3]:
            self.assertTrue(r["completed"])
            self.assertEqual(r["stop"], [3300,59,75])
            self.assertEqual(r["remaining_items"], [2465,2467,2484])
            self.assertEqual((r["moves"], r["placements"]), (4558,31))
        self.assertEqual([r["stop"][0] for r in rows[3:]], [20507,20508,3300])
        self.assertFalse(any(r["completed"] for r in rows[3:]))

    def test_final_capacity_treats_partial_grant_as_unsaved(self):
        empty, partial, both = j._capacity()
        self.assertFalse(empty["observed_done"] or empty["saved"])
        self.assertTrue(partial["observed_done"] and partial["retained_before"])
        self.assertFalse(partial["saved"])
        self.assertTrue(both["saved"])
        self.assertEqual([r["observed_slots"] for r in (empty, partial, both)], [[],[19],[18,19]])

    def test_actual_replace_failure_at_all_nine_transitions(self):
        with j._Trial("12") as trial:
            for step in trial.steps:
                before = trial.store.load(t.SLOT)
                with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                    if isinstance(step, t._Move):
                        self.assertFalse(trial.travel(*step.ticket))
                    else:
                        page, reply = j.seq._ready(trial, step)
                        self.assertEqual(trial.respond(step.path, page, reply), "rejected")
                trial.reload()
                self.assertEqual(trial.store.load(t.SLOT), before)
                self.assertTrue(advance(trial))
                trial.reload()
            self.assertEqual(len(trial.snapshot.session.player_state.inventory), 15)
            self.assertIsNone(trial.next)

    def test_no_foreign_profile_or_shortcut(self):
        with j._Trial("0") as trial, t._Trial("23") as foreign:
            first = trial.store.load(t.SLOT)
            trial.store.save(t.SLOT, foreign.store.load(t.SLOT))
            with self.assertRaises(ValueError):
                trial.reload()
            trial.store.save(t.SLOT, first)
            trial.reload()
            self.assertFalse(trial.travel(*trial.steps[1].ticket))
            self.assertTrue(advance(trial))
            self.assertEqual(trial.open(j.events.PATHS[2]), "held")
            self.assertFalse(trial.travel(*trial.steps[3].ticket))
            site, refs, steps, digest = trial.next.ticket
            self.assertFalse(trial.travel(True, refs, steps, digest))
            self.assertFalse(trial.travel(site, refs[::-1], steps, digest))
            self.assertTrue(trial.clean())

    def test_second_fault_clone_preserves_first_grant_but_never_the_file(self):
        with j._Trial("0") as trial:
            for _ in range(8):
                self.assertTrue(advance(trial))
            step = trial.next
            old = trial.store.load(t.SLOT)
            draft = trial._draft(step, ("factory", 1))
            self.assertEqual(len(draft.session.player_state.inventory), 2)
            self.assertFalse(trial._publish(draft))
            trial.reload()
            self.assertEqual(trial.store.load(t.SLOT), old)
            self.assertTrue(advance(trial))
            self.assertEqual(len(trial.snapshot.session.player_state.inventory), 3)

    def test_forged_route_and_unmeasured_fill(self):
        observed = j.events.load_report()["observations"]
        routes = deepcopy(j.walk.source_scope())
        routes["routes"][0]["placements"].reverse()
        with self.assertRaises(ValueError):
            j._plan(0, observed, routes)
        for name in ("1", "10", 12, "23", False):
            with self.assertRaises(ValueError):
                j._Trial(name)
