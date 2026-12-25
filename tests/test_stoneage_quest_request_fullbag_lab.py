"""Reject the observed incomplete delivery before publishing a save."""
from copy import deepcopy
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_fullbag_lab as lab
from tools import stoneage_quest_request_sequence_lab as sequence_lab


class FullBagTests(unittest.TestCase):
    def test_public_report_and_exactly_three_writes(self):
        writes = []
        save = lab.LocalFilesystemPersistenceStore.save

        def count(store, key, payload):
            save(store, key, payload)
            writes.append((store.root, sequence_lab._decode(lab.PROFILE, payload)))

        with patch.object(lab.LocalFilesystemPersistenceStore, "save", count):
            report = lab.lab_report()
        self.assertEqual(report, json.loads(json.dumps(report)))
        self.assertEqual(report["observed"], dict(cleared=0, requested=[2418], inserted=0, end=[4]))
        self.assertEqual(report["retained"], dict(items_2417=15, now=[4], end=[]))
        self.assertFalse(any(report["limits"].values()))
        self.assertEqual([len(s.session.player_state.inventory) for _, s in writes], [0, 0, 15])
        self.assertTrue(all(not p.exists() for p, _ in writes))
        self.assertEqual(len({p for p, _ in writes}), 1)
        session = writes[-1][1].session
        self.assertEqual(session.world_flags, writes[1][1].session.world_flags)
        self.assertEqual(session.player_state.character.fields, dict(level=1, field17=20, gold=99))
        self.assertEqual([(s.value, i.template_id.value) for s, i in sorted(session.player_state.inventory.items())],
                         [(i, 2417) for i in range(15)])

    def test_changed_delivery_report_cannot_create_a_success(self):
        report = lab.sequence.load_report()
        for field, value in (("requested", []), ("cleared", [5]), ("inserted", [5])):
            changed = deepcopy(report)
            for name in ("full_relay", "full_interlock"):
                changed["observation"]["entrance"]["chains"][name][2][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                lab._bind(changed)

    def test_commit_pages_cancel_reload_and_same_key_different_sections(self):
        first, load, finish = lab._windows()
        self.assertEqual(first.key, finish.key)
        self.assertEqual([w.leg.ordinal for w in (first, load, finish)], [1, 0, 0])
        with lab._Trial() as trial:
            self.assertEqual(trial.open(load.key), "held")
            page = trial.open(first.key)
            receipt = trial.respond(first.key, page, 4)
            self.assertEqual(trial.snapshot, lab._image(first.leg, True))
            trial.reload()
            self.assertEqual(trial.respond(first.key, receipt, 1), "stale")
            self.assertEqual(trial.open(first.key), "held")
            self.assertEqual(trial.respond(load.key, trial.open(load.key), 8), "cancelled")
            confirm = trial.respond(load.key, trial.open(load.key), 4)
            self.assertFalse(trial.snapshot.session.player_state.inventory)
            self.assertEqual(trial.respond(load.key, confirm, 1), "committed")
            self.assertEqual(trial.respond(load.key, confirm, 1), "stale")
            trial.reload()
            self.assertEqual(trial.open(load.key), "held")
            self.assertIs(trial.open(finish.key).leg, finish.leg)

    def test_incomplete_draft_is_discarded_without_factory_or_save(self):
        first, load, finish = lab._windows()
        with lab._Trial() as trial:
            lab._play(trial, first)
            lab._play(trial, load)
            path, = trial.store.root.iterdir()
            raw = path.read_bytes()
            with patch.object(sequence_lab.base, "_reward", side_effect=AssertionError("invented grant")), \
                    patch.object(lab.LocalFilesystemPersistenceStore, "save", side_effect=AssertionError("late veto")):
                self.assertEqual(trial._commit(replace(finish, debit=(), grant=())), "rejected")
                for _ in range(2):
                    page = trial.respond(finish.key, trial.open(finish.key), 4)
                    self.assertEqual(trial.respond(finish.key, page, 1), "incomplete_delivery")
                    self.assertEqual(trial.respond(finish.key, page, 1), "stale")
                    trial.reload()
                    self.assertEqual(path.read_bytes(), raw)
                    self.assertEqual(trial.snapshot, lab._image(finish.leg))
                    self.assertTrue(trial.clean())

    def test_external_completion_or_changed_inventory_invalidates_confirmation(self):
        first, load, finish = lab._windows()
        with lab._Trial() as trial:
            lab._play(trial, first)
            lab._play(trial, load)
            page = trial.respond(finish.key, trial.open(finish.key), 4)
            trial.snapshot.session.player_state.inventory.clear()
            self.assertEqual(trial.respond(finish.key, page, 1), "stale")
            trial.reload()
            page = trial.respond(finish.key, trial.open(finish.key), 4)
            trial.store.save(lab.SLOT, lab.encode(lab._image(finish.leg, True)))
            self.assertEqual(trial.respond(finish.key, page, 1), "stale")
            trial.reload()
            self.assertEqual(trial.open(finish.key), "stale")

    def test_replace_failures_preserve_previous_bytes_and_allow_retry(self):
        with lab._Trial() as trial:
            for w in lab._windows()[:2]:
                path, = trial.store.root.iterdir()
                raw = path.read_bytes()
                page = trial.open(w.key)
                if w.leg.commit_index:
                    page = trial.respond(w.key, page, 4)
                with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                    self.assertEqual(trial.respond(w.key, page, w.leg.replies[w.leg.commit_index]), "rejected")
                self.assertEqual(path.read_bytes(), raw)
                self.assertEqual(list(trial.store.root.iterdir()), [path])
                trial.reload()
                self.assertEqual(trial.snapshot, lab._image(w.leg))
                self.assertIn(lab._play(trial, w), ("closed", "committed"))
                trial.reload()
                self.assertEqual(trial.snapshot, lab._image(w.leg, True))
