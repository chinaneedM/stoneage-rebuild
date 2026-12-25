"""State continuity, cross-profile isolation and real atomic replacement failures."""
from collections import Counter
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_sequence_lab as lab


class SequenceLab(unittest.TestCase):
    def test_only_commits_write_and_both_orders_preserve_actual_slot_order(self):
        writes = Counter()
        save = lab.LocalFilesystemPersistenceStore.save

        def count(store, slot, payload):
            save(store, slot, payload)
            writes[store.root] += 1

        with patch.object(lab.LocalFilesystemPersistenceStore, "save", count):
            report = lab.lab_report()
        self.assertEqual(report, json.loads(json.dumps(report)))
        self.assertTrue(report["limits"]["script_identifiers_only"])
        self.assertFalse(report["limits"]["actual_presence"] or report["limits"]["player_write"])
        rows = report["sequences"]
        self.assertEqual(Counter(writes.values()), {12: 2, 7: 2})
        self.assertTrue(all(not path.exists() for path in writes))
        for name, row in rows.items():
            adult = name in ("relay_first", "interlock_first")
            steps, grants = (11, 8) if adult else (6, 5)
            self.assertEqual([row[k] for k in ("cancelled", "stale_after_reload", "committed_and_reopened")],
                             [steps] * 3)
            self.assertEqual(row["changed_terms"], 3 * steps)
            self.assertEqual(row["failed_attempts"], dict(prepublish=steps, factory=grants, insert=grants))
            if adult:
                self.assertEqual((row["level"], row["field17"], row["now"]), (30, 22, []))
                self.assertEqual(row["end"], [4, 32, 33, 34, 41, 42])
                ids = [2735, 2606, 2605, 2604] if name == "interlock_first" else [2606, 2605, 2604, 2735]
                self.assertEqual(row["slots"], [[i, n] for i, n in enumerate(ids, 5)])
            else:
                self.assertEqual((row["level"], row["field17"], row["end"]), (31, 20, [7, 8]))
                self.assertEqual(row["now"], [int(name[-2:])])
                self.assertEqual(row["slots"], [[5, 2414], [6, 1206]])

    def test_numeric_binding_rejects_wrong_carrier_state_or_pages(self):
        from tools.stoneage_quest_request_sequence import replay_steps

        name = "interlock_first"
        rows = replay_steps(name)
        for i, bad in ((0, {"ordinal": False}), (0, {"level": 1}), (0, {"post_end": ()}),
                       (3, {"post_field17": 20}), (4, {"slots": ((6, 2736),)}),
                       (5, {"before": ()}), (5, {"end": (4,)}), (5, {"commit_index": True}),
                       (5, {"replies": (4, 1)}), (6, {"post_slots": ((5, 2606), (6, 2735))})):
            with self.subTest(step=i, bad=bad), self.assertRaises(ValueError):
                lab._bind(name, rows[:i] + ({**rows[i], **bad},) + rows[i+1:])
        with self.assertRaises(ValueError):
            lab._bind("relay_first", rows)
        for name in (None, "other", 23):
            with self.assertRaises(ValueError):
                lab._Trial(name)

    def test_physical_slot_mapping_and_empty_presence(self):
        for invalid in (4, 20, 5.0, True):
            with self.assertRaises(ValueError):
                lab._slot(invalid)
        self.assertEqual([lab._slot(p).value for p in range(5, 20)], list(range(15)))
        for name in lab.ORDER:
            state = replace(lab._legs(name)[0].before, ids=(2479, 2479))
            slots = ((5, 2479), (19, 2479))
            image = lab._fixture(name, state, slots)
            restored = lab._decode(name, lab.encode_local_runtime_save(image))
            self.assertEqual(set(restored.session.player_state.inventory),
                             {lab.InventorySlot(0), lab.InventorySlot(14)})
            self.assertFalse(restored.occupancy.upserts)
            with self.assertRaises(ValueError):
                lab._fixture(name, state, slots * 2)

    def test_identical_start_different_profiles_and_tokens_cannot_cross(self):
        for a, b in (("interlock_first", "relay_first"), ("from23", "from24")):
            with lab._Trial(a) as left, lab._Trial(b) as right:
                self.assertNotEqual(left.store.root, right.store.root)
                pa, pb = lab._legs(a)[0].path, lab._legs(b)[0].path
                mine, theirs = left.open(pa), right.open(pb)
                self.assertEqual(left.respond(pa, theirs, 4), "stale")
                self.assertEqual(left.respond(pa, mine, 4), "stale")
                initial = left.store.load(lab.SLOT)
                left.store.save(lab.SLOT, right.store.load(lab.SLOT))
                self.assertEqual(left.open(pa), "stale")
                with self.assertRaises(ValueError):
                    left.reload()
                left.store.save(lab.SLOT, initial)
                left.reload()
                self.assertTrue(left.clean() and right.clean())

    def test_actual_commit_pages_reopen_before_receipt_and_keep_unrelated_state(self):
        for name in lab.ORDER:
            with self.subTest(name=name), lab._Trial(name) as trial:
                for leg in lab._legs(name):
                    path = leg.path
                    initial = trial.store.load(lab.SLOT)
                    page = trial.open(path)
                    for i, button in enumerate(leg.replies):
                        self.assertEqual(page.index, i)
                        self.assertEqual(trial.store.load(lab.SLOT), initial)
                        page = trial.respond(path, page, button)
                        if i == leg.commit_index:
                            break
                    saved = trial.store.load(lab.SLOT)
                    self.assertNotEqual(initial, saved)
                    trial.reload()
                    self.assertEqual(trial.respond(path, page, 1), "stale")
                    self.assertEqual(trial.store.load(lab.SLOT), saved)
                    self.assertEqual(trial.snapshot, lab._fixture(name, leg.after, leg.post_slots))
                    session = trial.snapshot.session
                    self.assertIn("other:unchanged", session.world_flags)
                    self.assertEqual(session.player_state.character.fields,
                                     {"level": leg.after.level, "gold": 99, "field17": leg.after.field17})
                    self.assertEqual(tuple((k.value + 5, v.template_id.value)
                                           for k, v in sorted(session.player_state.inventory.items())), leg.post_slots)

    def test_disk_replace_failure_at_each_commit_restores_and_retries(self):
        for name in lab.ORDER:
            with self.subTest(name=name), lab._Trial(name) as trial:
                for leg in lab._legs(name):
                    path, = trial.store.root.iterdir()
                    original, raw = trial.snapshot, path.read_bytes()
                    page, button = lab._ready(trial, leg)
                    with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                        self.assertEqual(trial.respond(leg.path, page, button), "rejected")
                    self.assertEqual(list(trial.store.root.iterdir()), [path])
                    self.assertEqual(path.read_bytes(), raw)
                    self.assertIs(trial.snapshot, original)
                    self.assertEqual(trial.respond(leg.path, page, button), "stale")
                    trial.reload()
                    page, button = lab._ready(trial, leg)
                    trial.respond(leg.path, page, button)
                    trial.reload()
                    self.assertEqual(trial.snapshot, lab._fixture(name, leg.after, leg.post_slots))

    def test_intervening_save_and_unrelated_flag_change_win(self):
        name = "interlock_first"
        leg = lab._legs(name)[0]
        with lab._Trial(name) as trial:
            session = replace(trial.snapshot.session, world_flags=lab.KEEP)
            payload = lab.encode_local_runtime_save(replace(trial.snapshot, session=session))
            stage = lab._stage

            def intervene(*args):
                draft = stage(*args)
                trial.store.save(lab.SLOT, payload)
                return draft

            page, button = lab._ready(trial, leg)
            with patch.object(lab, "_stage", intervene):
                self.assertEqual(trial.respond(leg.path, page, button), "rejected")
            self.assertEqual(trial.store.load(lab.SLOT), payload)
            trial.reload()
            self.assertEqual(trial.open(leg.path), "stale")

    def test_script_identity_bad_reply_wrong_award_and_occupied_slot(self):
        with patch.object(lab.LocalFilesystemPersistenceStore, "load", return_value="occupied"), \
                patch.object(lab.LocalFilesystemPersistenceStore, "save") as save:
            with self.assertRaisesRegex(ValueError, "occupied"):
                lab._Trial("from23")
            save.assert_not_called()
        first, second = lab._legs("from23")[:2]
        with lab._Trial("from23") as trial:
            self.assertEqual(trial.open(second.path), "held")
            self.assertEqual(trial.open((first.path, 0)), "stale")
            self.assertEqual(trial.respond(second.path, trial.open(first.path), 4), "stale")
            self.assertEqual(trial.respond(first.path, trial.open(first.path), True), "stale")
            self.assertEqual(trial.respond(first.path, trial.open(first.path), 1), "invalid_response")
            with patch.object(lab.base, "_reward", return_value=lab.base._reward(2425)):
                self.assertEqual(trial.respond(first.path, trial.open(first.path), 4), "rejected")
            self.assertTrue(trial.clean())
