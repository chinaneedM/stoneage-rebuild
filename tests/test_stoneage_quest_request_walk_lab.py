"""Receipt-bound arrivals and dialogue changes share one isolated save."""
from collections import Counter
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_walk_lab as lab
from tools.stoneage_quest_request_walk import replay_walk


class WalkLab(unittest.TestCase):
    def test_only_arrival_and_dialogue_commits_write(self):
        writes = Counter()
        save = lab.LocalFilesystemPersistenceStore.save

        def count(store, slot, payload):
            save(store, slot, payload)
            writes[store.root] += 1

        with patch.object(lab.LocalFilesystemPersistenceStore, "save", count):
            report = lab.lab_report()
        self.assertEqual(list(writes.values()), [11])
        self.assertTrue(all(not root.exists() for root in writes))
        self.assertEqual(json.loads(json.dumps(report)), report)
        self.assertEqual([report[k] for k in ("steps", "warps", "distinct_stands", "zero_step")], [536, 10, 4, 1])
        self.assertEqual([report[k] for k in ("arrivals_reopened", "dialogues_reopened", "cancelled",
                                              "east_fixtures_rejected", "modified_receipts_rejected")], [5, 5, 5, 5, 10])
        self.assertEqual(report["rollback_retried"], dict(factory=4, insert=4, prepublish=5))
        self.assertEqual(report["limits"], dict(input_2414_supplied=True, aggregate_position_updates=True,
                                                live_actor_verified=False, per_tile_runtime=False, player_write=False))

    def test_exact_order_boundaries_crossings_and_dialogue_required(self):
        rows = replay_walk()
        for i, bad in ((0, dict(start=(20401, 30, 49))), (0, dict(facing=True)),
                       (0, dict(walk_sha256="0" * 64)), (1, dict(warps=rows[1]["warps"][::-1])),
                       (1, dict(start=rows[0]["start"])), (2, dict(stand=rows[1]["stand"])),
                       (3, dict(steps=False)), (3, dict(event=7)), (4, dict(post_end=(7,)))):
            with self.subTest(index=i, bad=bad), self.assertRaises(ValueError):
                lab._bind(rows[:i] + ({**rows[i], **bad},) + rows[i+1:])
        with self.assertRaises(ValueError):
            lab._bind(rows[:-1])

    def test_same_actor_and_zero_steps_still_require_new_evidence(self):
        visits = lab._visits()
        with lab._Trial() as trial:
            self.assertEqual(trial.snapshot.session.player_position, lab.MapPosition(20401, 29, 49))
            for v in visits:
                key, old = v.site.key, trial.snapshot.session
                self.assertEqual(trial.open(key), "held")
                self.assertFalse(trial.walk(list(key), v.digest))
                for other in visits:
                    if v is not other:
                        self.assertFalse(trial.walk(key, other.digest))
                self.assertTrue(trial.walk(key, v.digest))
                trial.reload()
                here = trial.snapshot.session
                self.assertEqual(old.player_position == here.player_position, v.index == 3)
                self.assertEqual(here.player_position, v.stand)
                self.assertEqual(here.world_flags, old.world_flags)
                self.assertEqual(here.player_state.inventory, old.player_state.inventory)
                self.assertEqual(here.player_state.character.fields, dict(level=1, gold=99, field17=20,
                                                                          facing=v.facing, walk_sha256=v.digest))
                page, button = lab._ready(trial, v)
                receipt = trial.respond(key, page, button)
                trial.reload()
                self.assertEqual(trial.respond(key, receipt, 1), "stale")
                self.assertEqual(trial.snapshot, lab._at(v, done=True))
            session = trial.snapshot.session
            self.assertEqual([(k.value, u.template_id.value) for k, u in sorted(session.player_state.inventory.items())],
                             [(0, 2414), (1, 1206)])
            self.assertEqual(session.world_flags, {"fixture:keep", "other:unchanged",
                                                   *(f"{lab.base.CONTRACT}:ENDEV:{n}" for n in (7, 8))})

    def test_wrong_arrival_draft_never_writes_or_unblocks_a_dialogue(self):
        v = lab._visits()[0]
        key, here = v.site.key, lab._at(v)
        wrong = replace(here.session, player_position=lab.base._adjacent(v.site))
        with lab._Trial() as trial:
            original = trial.store.load(lab.SLOT)
            with patch.object(lab, "_travel", return_value=replace(here, session=wrong)):
                self.assertFalse(trial.walk(key, v.digest))
            trial.reload()
            self.assertEqual(trial.store.load(lab.SLOT), original)
            self.assertEqual(trial.open(key), "held")
            self.assertTrue(trial.walk(key, v.digest))

    def test_old_east_cell_and_missing_replaced_or_overlapping_actor(self):
        for v in lab._visits():
            here = lab._at(v)
            old = replace(here.session, player_position=lab.base._adjacent(v.site))
            self.assertFalse(lab._local(replace(here, session=old), v))
            actors = here.occupancy.upserts
            actor, = (a for a in actors if a.position == lab.occupancy._position(v.site))
            extra = replace(actor, object_id="other")
            for objects in ((), (replace(actor, provenance="other"),), (actor, extra),
                            (actor, replace(extra, position=v.stand))):
                delta = replace(here.occupancy, upserts=tuple(sorted(objects, key=lambda a: a.object_id)))
                self.assertFalse(lab._local(replace(here, occupancy=delta), v))

    def test_disk_failure_before_every_arrival_and_dialogue_retries(self):
        with lab._Trial() as trial:
            path, = trial.store.root.iterdir()
            for v in lab._visits():
                key = v.site.key
                for moving in (True, False):
                    if not moving:
                        page, button = lab._ready(trial, v)
                    original, raw = trial.snapshot, path.read_bytes()
                    with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                        if moving:
                            self.assertFalse(trial.walk(key, v.digest))
                        else:
                            self.assertEqual(trial.respond(key, page, button), "rejected")
                            self.assertEqual(trial.respond(key, page, button), "stale")
                    self.assertIs(trial.snapshot, original)
                    self.assertEqual(list(trial.store.root.iterdir()), [path])
                    self.assertEqual(path.read_bytes(), raw)
                    trial.reload()
                    if moving:
                        self.assertTrue(trial.walk(key, v.digest))
                    else:
                        trial.respond(key, *lab._ready(trial, v))
                    trial.reload()
                    self.assertEqual(trial.snapshot, lab._at(v, done=not moving))

    def test_foreign_token_wrong_actor_and_profile(self):
        v, second = lab._visits()[:2]
        key = v.site.key
        with lab._Trial() as a, lab._Trial() as b:
            self.assertNotEqual(a.store.root, b.store.root)
            self.assertTrue(a.walk(key, v.digest) and b.walk(key, v.digest))
            mine = a.open(key)
            self.assertEqual(a.respond(key, b.open(key), 4), "stale")
            self.assertEqual(a.respond(key, mine, 4), "stale")
            self.assertEqual(a.respond(second.site.key, a.open(key), 4), "stale")
            self.assertEqual(a.respond(key, a.open(key), True), "stale")
            self.assertEqual(a.respond(key, a.open(key), 1), "invalid_response")
            self.assertTrue(a.clean() and b.clean())
            legacy = lab.routes._fixture("transfer", v.effect.before, v.site)
            with self.assertRaises(ValueError):
                lab._decode(lab.encode_local_runtime_save(legacy))

    def test_intervening_save_or_wrong_reward_prevents_publication(self):
        v = lab._visits()[0]
        key = v.site.key
        with lab._Trial() as trial:
            self.assertTrue(trial.walk(key, v.digest))
            with patch.object(lab.base, "_reward", return_value=lab.base._reward(1206)):
                self.assertEqual(trial.respond(key, *lab._ready(trial, v)), "rejected")
            self.assertTrue(trial.clean())
            changed = replace(trial.snapshot.session, player_position=lab.base._adjacent(v.site))
            payload = lab.encode_local_runtime_save(replace(trial.snapshot, session=changed))
            stage = lab.seq._stage

            def intervene(*args):
                draft = stage(*args)
                trial.store.save(lab.SLOT, payload)
                return draft

            with patch.object(lab.seq, "_stage", intervene):
                self.assertEqual(trial.respond(key, *lab._ready(trial, v)), "rejected")
            self.assertEqual(trial.store.load(lab.SLOT), payload)
            trial.reload()
            self.assertEqual(trial.open(key), "stale")
            self.assertFalse(trial.walk(key, v.digest))
