"""Measured village directions, independent prompts and atomic local retries."""
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_villages_lab as lab


def commit(trial, step):
    return trial.respond(step.site.key, *lab._ready(trial, step))


class VillageTests(unittest.TestCase):
    def test_two_journeys_and_four_callbacks_use_one_slot(self):
        writes = []
        save = lab.LocalFilesystemPersistenceStore.save

        def count(store, key, payload):
            save(store, key, payload)
            writes.append((store.root, key, lab._decode(payload).session))

        with patch.object(lab.LocalFilesystemPersistenceStore, "save", count), \
                patch.object(lab.base, "_adjacent", side_effect=AssertionError("old placement")):
            result = lab.lab_report()
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertEqual(result["steps"], 818)
        self.assertEqual(result["rollback_retried"], dict(factory=3, insert=3))
        self.assertEqual(result["terminal"], dict(level=1, gold=99, field17=20, now=[], end=[3, 5], slots=[[5, 2448]]))
        self.assertEqual([result[k] for k in ("journeys_reopened", "same_stand_reopens", "dialogues_reopened",
                                              "cancelled", "stale_after_reload")], [2, 1, 4, 4, 4])
        self.assertEqual({k for k, v in result["limits"].items() if v}, {"aggregate_moves"})
        self.assertEqual(len({(p, k) for p, k, _ in writes}), 1)
        self.assertTrue(all(not p.exists() for p, _, _ in writes))
        a, b = lab.MapPosition(1400, 70, 89), lab.MapPosition(1300, 19, 42)
        self.assertEqual([s.player_position for _, _, s in writes], [a, a, b, b, b, a, a])
        self.assertEqual([s.player_state.character.fields["facing"] for _, _, s in writes], [6] * 7)
        self.assertEqual([[u.template_id.value for u in s.player_state.inventory.values()] for _, _, s in writes],
                         [[], [2416], [2416], [], [2423], [2423], [2448]])

    def test_directional_bindings_and_changed_evidence(self):
        from tools.stoneage_quest_request_villages import source_scope
        rows = source_scope()["routes"]
        a, b, c, d = lab._stops()
        self.assertEqual(a.site, d.site)
        self.assertIs(b, c)
        self.assertEqual((b.placements, d.placements), ((911, 892), (900, 908)))
        self.assertNotEqual(b.digest, d.digest)
        for bad in (dict(walk_sha256=d.digest), dict(facing=2), dict(steps=410),
                    dict(start=rows[1]["start"]), dict(placements=[900, 908])):
            with self.subTest(change=bad), self.assertRaises(ValueError):
                lab._bind([{**rows[0], **bad}, rows[1]])

    def test_missing_item_wrong_direction_changed_position_and_repeated_move(self):
        first, second, _, _ = lab.base._chain()
        start, out, _, back = lab._stops()
        with lab._Trial() as trial:
            self.assertFalse(trial.travel(*lab._trip(out)))
            commit(trial, first)
            trial.reload()
            self.assertEqual(trial.open(second.site.key), "held")
            self.assertFalse(trial.travel(*lab._trip(back)))
            self.assertFalse(trial.travel(out.site.key, out.placements, back.digest))
            self.assertFalse(trial.travel(out.site.key, back.placements, out.digest))
            self.assertFalse(trial.travel(out.site.key, list(out.placements), out.digest))
            trial.snapshot.session.player_state.inventory.clear()
            self.assertFalse(trial.travel(*lab._trip(out)))
            trial.reload()
            malformed = replace(trial.snapshot, session=replace(trial.snapshot.session, player_position=out.stand))
            with patch.object(lab.walk, "_travel", return_value=malformed):
                self.assertFalse(trial.travel(*lab._trip(out)))
            self.assertEqual(trial.snapshot.session.player_position, start.stand)
            self.assertTrue(trial.travel(*lab._trip(out)))
            trial.reload()
            self.assertFalse(trial.travel(*lab._trip(out)))
            self.assertFalse(trial.travel(*lab._trip(back)))

    def test_same_actor_needs_new_prompt_after_delivery(self):
        take, give, next_take, last = lab.base._chain()
        _, out, _, back = lab._stops()
        key = give.site.key
        with lab._Trial() as trial:
            receipt = commit(trial, take)
            self.assertEqual(receipt.header, lab.base.RECEIPT)
            self.assertTrue(trial.travel(*lab._trip(out)))
            self.assertEqual(trial.respond(take.site.key, receipt, 1), "stale")
            page, button = lab._ready(trial, give)
            self.assertEqual(trial.respond(key, page, button), "committed")
            trial.reload()
            here = trial.snapshot.session
            self.assertFalse(trial.travel(*lab._trip(back)))
            self.assertEqual(trial.respond(key, page, button), "stale")
            request = trial.open(key)
            self.assertIs(request.step, next_take)
            self.assertEqual(request.header, lab.base.REQUEST)
            self.assertEqual(trial.respond(key, request, 4).header, lab.base.RECEIPT)
            self.assertEqual(here.player_position, trial.snapshot.session.player_position)
            self.assertEqual(here.player_state.character, trial.snapshot.session.player_state.character)
            self.assertTrue(trial.travel(*lab._trip(back)))
            self.assertEqual(commit(trial, last), "committed")
            self.assertEqual(trial.open(take.site.key), "complete")
            self.assertFalse(trial.travel(*lab._trip(out)))

    def test_final_grant_failure_preserves_current_item_and_event(self):
        take, give, second, last = lab.base._chain()
        with lab._Trial() as trial:
            for step, stop in ((take, lab._stops()[1]), (second, lab._stops()[3])):
                commit(trial, step)
                trial.reload()
                self.assertTrue(trial.travel(*lab._trip(stop)))
                if step is take:
                    self.assertEqual(commit(trial, give), "committed")
            saved = trial.store.load(lab.SLOT)
            for fault in ("factory", "insert"):
                self.assertEqual(trial.respond(last.site.key, *lab._ready(trial, last), fault=fault), "aborted")
                trial.reload()
                self.assertEqual(trial.store.load(lab.SLOT), saved)
                self.assertEqual(trial.snapshot, lab._image(last.before, lab._stops()[3]))
            self.assertEqual(commit(trial, last), "committed")
            self.assertEqual(trial.open(last.site.key), "complete")

    def test_external_position_or_actor_change_blocks_delivery(self):
        take, give = lab.base._chain()[:2]
        out = lab._stops()[1]
        for change in ("position", "actor", "facing", "proof"):
            with self.subTest(change=change), lab._Trial() as trial:
                commit(trial, take)
                trial.travel(*lab._trip(out))
                page, button = lab._ready(trial, give)
                image = lab._image(give.before, out)
                if change == "actor":
                    image = replace(image, occupancy=replace(image.occupancy, upserts=()))
                elif change == "position":
                    image = replace(image, session=replace(image.session, player_position=lab._stops()[0].stand))
                else:
                    p = image.session.player_state
                    key, value = ("facing", 0) if change == "facing" else ("walk_sha256", lab._stops()[3].digest)
                    p.character = lab.PlayerState({**p.character.fields, key: value})
                payload = lab.encode(image)
                trial.store.save(lab.SLOT, payload)
                self.assertEqual(trial.respond(give.site.key, page, button), "stale")
                trial.reload()
                self.assertEqual(trial.open(give.site.key), "stale")
                self.assertEqual(trial.store.load(lab.SLOT), payload)

    def test_all_six_atomic_replace_failures_keep_prior_bytes_then_retry(self):
        with lab._Trial() as trial:
            path, = trial.store.root.iterdir()
            for i, (step, stop) in enumerate(zip(lab.base._chain(), lab._stops(), strict=True)):
                if i in (1, 3):
                    before = path.read_bytes()
                    with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                        self.assertFalse(trial.travel(*lab._trip(stop)))
                    self.assertEqual(path.read_bytes(), before)
                    trial.reload()
                    self.assertTrue(trial.travel(*lab._trip(stop)))
                before = path.read_bytes()
                with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                    self.assertEqual(commit(trial, step), "rejected")
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(list(trial.store.root.iterdir()), [path])
                trial.reload()
                self.assertEqual(trial.snapshot, lab._image(step.before, stop))
                commit(trial, step)
                trial.reload()
                self.assertEqual(trial.snapshot, lab._image(step.after, stop))
