from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_handoff_recovery as lab
from tools import stoneage_quest_request_carried_stops as services
from tools import stoneage_quest_request_carried_teams as teams
from tools import stoneage_quest_request_uncertain as regional


class HandoffRecovery(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = lab.disk.LocalFilesystemPersistenceStore(Path(self.temp.name))

    def test_mail_conflict_cannot_be_encoded_or_staged(self):
        first, second = regional.load_report()["observations"]["prefix"]
        self.assertEqual(second["post"][1:3], [[37], [37]])
        valid = regional.LETTER
        slots = tuple(map(tuple, first["post"][0]))
        original = lab.disk._image("letter", valid, slots, {})
        snap = lab.disk.seq._decode("letter", original)
        bad_slots = tuple(map(tuple, second["post"][0]))
        invalid = replace(valid, ids=(2697,), end=(37,))
        self.assertEqual(regional._post(invalid), second["post"])
        with self.assertRaisesRegex(ValueError, "conflicting"):
            lab.disk._image("letter", invalid, bad_slots, {})
        for state in (replace(valid, now=(37, 37)), replace(valid, end=(True,))):
            with self.assertRaises(ValueError):
                lab.disk._image("letter", state, slots, {})
        step = lab._plan("supplied-39").steps[0]
        with patch.object(lab.disk, "clone_transaction_state", side_effect=AssertionError("draft created")):
            for before, after in ((valid, invalid), (invalid, valid)):
                with self.assertRaisesRegex(ValueError, "conflicting"):
                    lab.disk._stage(snap, replace(step, before=before, after=after), 1)
        self.assertEqual(lab.disk.encode(snap), original)

    def test_carried_service_observations_cannot_replace_a_complete_step(self):
        trials = services._verify(services._load(services.NAME, services.BLOB))["trials"]
        rows = [r["boundary"] for r in trials.values()] + teams.report()["entries"]
        self.assertEqual(len(rows), 24)
        plan = lab._plan("supplied-65")
        self.store.save(lab.SLOT, plan.images[1])
        with patch.object(lab.disk, "_stage", side_effect=AssertionError("partial draft")), \
                patch.object(type(self.store), "save", side_effect=AssertionError("write")):
            for row in rows:
                with self.assertRaisesRegex(ValueError, "incomplete handoff"):
                    lab._publish(self.store, plan, 1, row)
        fresh = lab.disk.LocalFilesystemPersistenceStore(Path(self.temp.name))
        self.assertEqual(fresh.load(lab.SLOT), plan.images[1])
        self.assertTrue(lab._publish(fresh, plan, 1, plan.steps[1]))
        self.assertEqual(lab._read(fresh, plan), (2, 3))

    def test_all_callbacks_and_fault_retries(self):
        result = lab.summary()
        self.assertEqual(result["counts"], dict(profiles=44, contacts=174, pages=371,
                                               commits=157, unchanged=17, rejections=104,
                                               factory=52, insert=52, second_item=4))
        self.assertFalse(any(result["limits"].values()))

    def test_identical_bags_different_field_or_order_cannot_be_substituted(self):
        for a, b in (("field-1", "field-8"), ("field-2", "field-4"),
                     ("route-10", "route-11"), ("declined-10", "route-10")):
            source, target = lab._plan(a), lab._plan(b)
            # After the extra unchanged contact the synthetic issue index differs.
            for i in ((0, 4) if a.startswith("declined") else (0, -1)):
                left = source.images[i]
                self.store.save(lab.SLOT, left)
                self.assertEqual(json.loads(left)["session"]["player_state"],
                                 json.loads(target.images[i])["session"]["player_state"])
                with self.assertRaises(ValueError):
                    lab._read(self.store, target)

    def test_noop_does_not_create_a_progress_marker(self):
        for name, i in (("declined-10", 4), ("declined-11", 4), ("loaded-13", 6),
                        ("loaded-14", 3), ("loaded-15", 3)):
            plan = lab._plan(name)
            self.store.save(lab.SLOT, plan.images[i])
            self.assertEqual(lab._read(self.store, plan), (i, i+1))
            with patch.object(type(self.store), "save", side_effect=AssertionError("no-op write")):
                with self.assertRaises(ValueError):
                    lab._publish(self.store, plan, i, plan.steps[i])
            if name.startswith("declined"):
                self.assertTrue(lab._publish(self.store, plan, i+1, plan.steps[i+1]))
                self.assertEqual(lab._read(self.store, plan), (i+2,))

    def test_first_two_credits_or_neither_and_keep_prefix(self):
        plan = lab._plan("loaded-13")
        for i in (3, 4, 5, 6, 7):
            bag = json.loads(plan.images[i])["session"]["player_state"]["inventory"]
            self.assertEqual([(x["slot"], x["template_id"], x["view"]["origin"]["source_slot"],
                               x["view"]["origin"]["step"]) for x in bag[:13]],
                             [(k, 2479, k+5, 0) for k in range(13)])
            tail = {3: [], 4: [(2419, 4), (2420, 4)], 5: [(2419, 4), (1052, 5)],
                    6: [(2421, 6), (1052, 5)], 7: [(2421, 6), (1052, 5)]}
            self.assertEqual([(x["template_id"], x["view"]["origin"]["step"]) for x in bag[13:]], tail[i])
        self.assertEqual(plan.steps[-1].after.now, (9,))

    def test_failure_draft_keeps_the_hole_and_is_never_saved(self):
        for name, i, _, _, failed in lab.quartet.failed() + lab.pair.failed() + lab.origin.failed():
            plan = lab._plan(name)
            self.store.save(lab.SLOT, plan.images[i])
            draft = lab._successor(plan.profile, plan.images[i], failed, i+1)
            if failed.site == 10:
                row, = json.loads(draft)["session"]["player_state"]["inventory"]
                self.assertEqual((row["slot"], row["template_id"], row["view"]["origin"]["step"]),
                                 (1, 1052, 5))
            with patch.object(type(self.store), "save", side_effect=AssertionError("partial write")):
                self.assertFalse(lab._publish(self.store, plan, i, failed))
            self.assertEqual(self.store.load(lab.SLOT), plan.images[i])

    def test_silent_no_write_never_acknowledges_a_changed_checkpoint(self):
        # Real temporary input files, with only the final save suppressed.
        count = 0
        for source in lab.SOURCES:
            for name in source.names():
                plan = lab._plan(name)
                for i, step in enumerate(plan.steps):
                    if step.commit_index < 0:
                        continue
                    with self.subTest(name=name, index=i):
                        self.store.save(lab.SLOT, plan.images[i])
                        with patch.object(type(self.store), "save", return_value=None) as save, \
                                self.assertRaisesRegex(ValueError, "unconfirmed quest checkpoint"):
                            lab._publish(self.store, plan, i, step)
                        save.assert_called_once_with(lab.SLOT, plan.images[i+1])
                        self.assertEqual(self.store.load(lab.SLOT), plan.images[i])
                    count += 1
        self.assertEqual(count, 157)

    def test_rollback_preserves_valid_retry_and_rejects_stale_attempt(self):
        for name in ("route-10", "route-11", "field-1", "field-4", "cancelled-11", "loaded-12"):
            plan = lab._plan(name)
            self.store.save(lab.SLOT, plan.images[0])
            for i, step in enumerate(plan.steps):
                with patch("os.replace", side_effect=OSError("write interrupted")), self.assertRaises(OSError):
                    lab._publish(self.store, plan, i, step)
                self.assertEqual(self.store.load(lab.SLOT), plan.images[i])
                self.assertTrue(lab._publish(self.store, plan, i, step))
                with self.assertRaises(ValueError):
                    lab._publish(self.store, plan, i, step)
                self.assertEqual(self.store.load(lab.SLOT), plan.images[i+1])

    def test_ambiguous_scope_and_forged_page_rejected(self):
        plan = lab._plan("route-10")
        self.store.save(lab.SLOT, plan.images[0])
        with self.assertRaises(ValueError):
            lab._read(self.store, replace(plan, images=plan.images + plan.images[:1]))
        for index in (False, -1, 0.0, len(plan.steps)):
            with self.assertRaises(ValueError):
                lab._publish(self.store, plan, index, plan.steps[0])
        for step in (replace(plan.steps[0], replies=(4, True)), lab._plan("route-11").steps[0]):
            with self.assertRaises(ValueError):
                lab._publish(self.store, plan, 0, step)
        self.assertEqual(self.store.load(lab.SLOT), plan.images[0])

    def test_test_only_provenance_cannot_invent_progress(self):
        name = "relay"
        work = lab.linked.route(name)
        first = work[0]
        # A synthetic reissue changes the marker but no observed actor field.
        echo = replace(first, before=first.after, slots=first.post_slots, cleared=(5,))
        lab._plan.cache_clear()
        try:
            with patch.object(lab.linked, "route", return_value=(first, echo)):
                with self.assertRaisesRegex(ValueError, "repeat in original actor"):
                    lab._plan(name)
        finally:
            lab._plan.cache_clear()

    def test_reopen_retains_slot_identity_through_cancellation(self):
        for n in (23, 24):
            plan = lab._plan(f"origin-{n}")
            self.store.save(lab.SLOT, plan.images[6])
            self.assertEqual(lab._read(self.store, plan), (6, 7, 8))
            self.assertTrue(lab._publish(self.store, plan, 8, plan.steps[8]))
            cancelled = json.loads(self.store.load(lab.SLOT))["session"]["player_state"]
            self.assertEqual(cancelled["character"]["field17"], 19)
            slots = [x["slot"] for x in cancelled["inventory"]]
            self.assertEqual(slots, [0, 1] if n == 23 else [1])
            self.assertTrue(lab._publish(self.store, plan, 9, plan.steps[9]))
            new = json.loads(self.store.load(lab.SLOT))["session"]["player_state"]
            self.assertEqual(new["character"]["field17"], 19)
            self.assertEqual([(x["slot"], x["view"]["origin"]["step"]) for x in new["inventory"]
                              if x["template_id"] == 2414], [(0, 1), (2, 10)] if n == 23 else [(0, 10)])
            self.assertEqual(lab._read(self.store, plan), (10,))
            if n == 24:
                self.assertEqual(plan.steps[5].post_slots, plan.steps[-1].post_slots)
                self.assertEqual(plan.steps[5].after.now, plan.steps[-1].after.now)
                self.assertNotEqual(plan.steps[5].after.field17, plan.steps[-1].after.field17)
                # Neither mixing the two values nor reusing the original provenance is valid.
                for old, key, value in ((6, 20, 19), (10, 19, 20)):
                    self.store.save(lab.SLOT, plan.images[old].replace(f'"field17":{key}', f'"field17":{value}'))
                    with self.assertRaises(ValueError):
                        lab._read(self.store, plan)

    def test_reloading_19_does_not_pack_survivors_into_the_two_holes(self):
        for space in range(3):
            plan = lab._plan(f"space-{space}")
            self.store.save(lab.SLOT, plan.images[0])
            self.assertTrue(lab._publish(self.store, plan, 0, plan.steps[0]))
            bag = json.loads(self.store.load(lab.SLOT))["session"]["player_state"]["inventory"]
            self.assertEqual([(x["slot"] + 5, x["template_id"]) for x in bag],
                             [(5, 2465)] + [(k, 2479) for k in range(8, 20-space)])
            self.assertTrue(all(x["view"]["origin"] == lab.disk._origin(x["slot"] + 5, 0)["origin"]
                                for x in bag[1:]))
            self.store.save(lab.SLOT, plan.images[1].replace('"slot":3', '"slot":1'))
            with self.assertRaises(ValueError):
                lab._read(self.store, plan)

    def test_substituted_plan_and_observation_cannot_approve_each_other(self):
        plan = lab._plan("field-1")
        peer = lab._plan("field-8")
        self.assertEqual(peer.steps, plan.steps)
        self.assertIsNot(peer.steps[0], plan.steps[0])
        self.store.save(lab.SLOT, plan.images[0])
        forged = replace(plan, steps=peer.steps)
        with patch.object(type(self.store), "save", side_effect=AssertionError("foreign write")):
            with self.assertRaises(ValueError):
                lab._publish(self.store, forged, 0, peer.steps[0])
        self.assertEqual(lab._read(self.store, plan), (0,))

    def test_fault_rejects_same_values_from_wrong_source_or_attempt(self):
        trace = lab._faults()["field-1", 0, "factory", 1]
        for key in (("field-8", 0, "factory", 1), ("field-1", 0, "insert", 1),
                    ("field-1", 0, "factory", 2), ("field-1", False, "factory", 1),
                    ("field-1", 0, "factory", True)):
            with self.assertRaisesRegex(ValueError, "unbound fault trace"):
                lab._fault(*key, trace)

    def test_retry_can_be_followed_by_a_read_only_revisit(self):
        for name, i, fault, target, observed in lab.poru.failed():
            self.assertEqual((name, i), ("supplied-65", 1))
            lab._fault(name, i, fault, target, observed)
            plan = lab._plan(name)
            self.store.save(lab.SLOT, plan.images[i])
            self.assertFalse(lab._publish(self.store, plan, i, observed))
            self.assertEqual(lab._read(self.store, plan), (1,))
            self.assertTrue(lab._publish(self.store, plan, i, plan.steps[i]))
            self.assertEqual(lab._read(self.store, plan), (2, 3))
            with self.assertRaises(ValueError):
                lab._publish(self.store, plan, i, plan.steps[i])
            with self.assertRaises(ValueError):
                lab._publish(self.store, plan, i+1, plan.steps[i+1])
