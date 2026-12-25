from dataclasses import replace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_first_lab as f

t = f.travel


def proceed(trial):
    step = trial.next
    if isinstance(step, t._Move):
        return trial.travel(*step.ticket)
    token, button = f.seq._ready(trial, step)
    result = trial.respond(step.path, token, button)
    for reply in step.replies[step.commit_index+1:]:
        result = trial.respond(step.path, result, reply)
    return result in ("closed", "committed")


class FirstLab(unittest.TestCase):
    def test_birth_identity_reaches_completed_task_at_level_one(self):
        doc = f.lab_report()
        self.assertFalse(any(doc["limits"].values()))
        profiles = doc["profiles"]
        for n, length in ((3,1472),(4,2066)):
            r = profiles[f"birth{n}"]
            self.assertEqual(r["start_birth"], n)
            self.assertEqual((r["walked"], r["placements"]), (length,22))
            self.assertEqual((r["confirmed"],r["interrupted"],r["saved"],r["aborted"]), (3,9,7,4))
            self.assertEqual((r["items"], r["now"], r["end"]), ([2427],[],[1]))
            self.assertEqual(r["stop"], list(f.home.STARTS[n-1]))

    def test_nonbirth_capacity_profiles(self):
        with f._Trial("last") as trial:
            for step in trial.steps:
                self.assertTrue(proceed(trial))
            self.assertEqual(trial.snapshot.session.player_state.inventory[f.seq._slot(19)].template_id.value, 2427)
        full = f._exercise("full")
        self.assertEqual((full["items"], full["now"], full["end"]), ([],[1],[]))
        self.assertEqual((full["walked"], full["stop"]), (336,[20105,15,20]))
        self.assertIsNone(full["start_birth"])
        self.assertEqual(f._exercise("empty")["walked"], 672)

    def test_same_station_after_different_birth_is_not_same_save(self):
        with f._Trial("birth3") as left, f._Trial("birth4") as right:
            self.assertNotIn("facing", left.snapshot.session.player_state.character.fields)
            self.assertFalse(left.travel(*right.next.ticket))
            self.assertFalse(right.travel(*left.next.ticket))
            for trial in (left, right):
                self.assertTrue(proceed(trial))
                self.assertTrue(proceed(trial))
                self.assertTrue(proceed(trial))
            self.assertEqual(left.snapshot.session.player_position, right.snapshot.session.player_position)
            token, reply = f.seq._ready(left, left.next)
            left.store.save(t.SLOT, right.store.load(t.SLOT))
            self.assertEqual(left.respond(left.next.path, token, reply), "stale")
            with self.assertRaises(ValueError):
                left.reopen()

    def test_six_responses_and_two_final_responses_are_not_interchangeable(self):
        with f._Trial("birth3") as trial:
            for _ in range(3):
                self.assertTrue(proceed(trial))
            step = trial.next
            before = trial.store.load(t.SLOT)
            token = trial.open(step.path)
            self.assertEqual(step.replies, (32,4,32,32,32,1))
            for index, button in enumerate(step.replies):
                self.assertEqual(token.index, index)
                self.assertFalse(trial.snapshot.session.player_state.inventory)
                self.assertEqual(trial.store.load(t.SLOT), before)
                token = trial.respond(step.path, token, button)
            self.assertEqual(token, "committed")
            trial.reopen()
            self.assertEqual(trial.snapshot.session.player_state.inventory[f.seq._slot(5)].template_id.value, 2401)
            self.assertTrue(proceed(trial))
            final = trial.next
            token, button = f.seq._ready(trial, final)
            trial.snapshot.session.player_state.inventory.clear()
            self.assertEqual(trial.respond(final.path, token, button), "stale")
            trial.reopen()
            self.assertTrue(proceed(trial))
            self.assertTrue(trial.clean())

    def test_changed_position_or_item_prevents_early_grant(self):
        for change in ("position","item"):
            with f._Trial("empty") as trial:
                self.assertTrue(proceed(trial))
                self.assertTrue(proceed(trial))
                step = trial.next
                old = trial.store.load(t.SLOT)
                page, reply = f.seq._ready(trial, step)
                session = trial.snapshot.session
                if change == "position":
                    moved = replace(session, player_position=f.seq.MapPosition(20105,16,20))
                    trial.snapshot = replace(trial.snapshot, session=moved)
                else:
                    slot = f.seq._slot(5)
                    session.player_state.inventory[slot] = replace(f.seq.base._reward(2401), slot=slot)
                self.assertEqual(trial.respond(step.path, page, reply), "stale")
                trial.reopen()
                self.assertEqual(trial.store.load(t.SLOT), old)
                self.assertTrue(proceed(trial))

    def test_each_replacement_can_fail_and_retry_without_crossing_a_step(self):
        for name in f.HOMETOWNS:
            with f._Trial(name) as trial:
                for step in trial.steps:
                    saved = trial.store.load(t.SLOT)
                    with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                        if isinstance(step, t._Move):
                            self.assertFalse(trial.travel(*step.ticket))
                        else:
                            page, reply = f.seq._ready(trial, step)
                            self.assertEqual(trial.respond(step.path, page, reply), "rejected")
                    trial.reopen()
                    self.assertEqual(trial.store.load(t.SLOT), saved)
                    self.assertIs(trial.next, step)
                    self.assertTrue(proceed(trial))
                    trial.reopen()

    def test_no_swapped_or_reversed_birth_routes(self):
        obs = f.events.load_report()["observations"]
        outbound = f.births.source_scope()["routes"]
        inbound = f.returns.source_scope()["routes"]
        between = f.walk.source_scope()["routes"]
        invalid = dict(inbound[0], placements=outbound[0]["placements"][::-1])
        with self.assertRaises(ValueError):
            f._plan("birth3", obs, between, outbound, [invalid, inbound[1]])
        with self.assertRaises(ValueError):
            f._plan("birth4", obs, between, outbound, [inbound[0], dict(inbound[1], stand=outbound[0]["start"])])
        with self.assertRaises(ValueError):
            f._plan("birth3", obs, between, [dict(outbound[0], placements=outbound[1]["placements"])], inbound)
