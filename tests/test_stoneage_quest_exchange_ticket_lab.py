"""Check the paid ticket lab at the prompt, staging and file replacement boundaries."""
from collections import Counter
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_ticket_lab as lab


class PaidTicketLab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, _ = lab._catalogue()
        cls.index, cls.case = next((i, c) for i, c in enumerate(cls.cases)
                                   if (c.level, c.gold, c.before) == (11, 33, (2521,)))
        cls.key = cls.case.site.key

    def test_all_samples_and_exact_publish_counts(self):
        writes = Counter()
        save = lab.LocalFilesystemPersistenceStore.save

        def count(store, slot, payload):
            save(store, slot, payload)
            writes[store.root] += 1

        with patch.object(lab.LocalFilesystemPersistenceStore, "save", count):
            report = lab.lab_report()
        n = len(self.cases)
        self.assertEqual(n, 36)
        self.assertEqual(report, json.loads(json.dumps(report)))
        self.assertEqual(report["samples"], n)
        self.assertEqual(set(report["by_path"]), set(lab.OFFICES))
        self.assertEqual(report["controls"], {"already_held": 4, "insufficient": 4})
        self.assertEqual(report["rolled_back"], {"factory": n, "insert": n})
        self.assertEqual(report["committed_and_reopened"], 3 * n)
        self.assertEqual(report["retried_successfully"], 2 * n)
        self.assertEqual(report["changed_terms"], 6 * n)
        self.assertEqual(report["funded_twice"], 4)
        self.assertFalse(any(report["limits"].values()))
        self.assertEqual(Counter(writes.values()), {1: 8, 2: 3 * n})
        self.assertTrue(all(not path.exists() for path in writes))
        for path in lab.OFFICES:
            rows = [c for c in self.cases if c.path == path]
            self.assertTrue({(11, 33, 0), (11, 34, 1), (12, 36, 0)}
                            <= {(c.level, c.gold, c.gold - c.price) for c in rows})
            self.assertTrue(any(not c.before for c in rows))

    def test_funds_for_two_purchases_only_one_ticket_after_reopen(self):
        offices = set()
        for index, case in enumerate(self.cases):
            if (case.level, case.gold, case.before) != (11, 66, (2521,)):
                continue
            offices.add(case.path)
            key = case.site.key
            with self.subTest(path=case.path), lab._Trial(index) as trial:
                initial = trial.store.load(lab.SLOT)
                last = lab._confirm(trial, case)
                self.assertEqual(trial.respond(key, last, 1), "committed")
                saved = trial.store.load(lab.SLOT)
                for _ in range(2):
                    trial.reload()
                    self.assertEqual(trial.open(key), "already_held")
                    self.assertEqual(trial.respond(key, last, 1), "stale")
                    player = trial.snapshot.session.player_state
                    self.assertEqual(player.character.fields, {"gold": 33, "level": 11})
                    self.assertEqual(player.inventory, {lab.InventorySlot(0): lab._unit(0, case.item)})
                    self.assertEqual(trial.store.load(lab.SLOT), saved)
                player.inventory.clear()
                self.assertEqual(trial.open(key), "stale")
                trial.reload()
                trial.snapshot.session.player_state.character = lab.PlayerState({"gold": 66, "level": 11})
                self.assertEqual(trial.open(key), "stale")
                self.assertEqual(trial.store.load(lab.SLOT), saved)
                trial.store.save(lab.SLOT, initial)
                trial.reload()
                self.assertEqual(trial.open(key), "stale")
        self.assertEqual(offices, set(lab.OFFICES))

    def test_rejects_bad_identity_and_non_ticket_units(self):
        from tools.stoneage_quest_exchange_ticket import replay_candidates

        rows = replay_candidates()
        row = rows[self.index]
        self.enterContext(patch.object(lab, "audit_sites", return_value=lab.audit_sites()))
        for bad in ({"path": "chatroom/ticket110"}, {"map": 110}, {"x": row["x"] + 1},
                    {"level": True}, {"price": 32}, {"gold": 32}, {"before": (row["item"],)},
                    {"before": (2521,) * 16}, {"before": (7,)}, {"after": (row["item"],) * 2},
                    {"gold": 65}, {"before": (2523,)},
                    {"item": 2602, "after": (2602,)}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                lab._bind(({**row, **bad},) + rows[:self.index] + rows[self.index+1:])
        with self.assertRaises(ValueError):
            lab._bind(rows + rows[:1])
        with self.assertRaises(ValueError):
            lab._bind(rows[:-1])
        for bad in (False, 1.0, -1, len(rows), row):
            with self.assertRaises(ValueError):
                lab._Trial(bad)
        with patch.object(lab.LocalFilesystemPersistenceStore, "load", return_value="occupied"), \
                patch.object(lab.LocalFilesystemPersistenceStore, "save") as save:
            with self.assertRaisesRegex(ValueError, "occupied"):
                lab._Trial(self.index)
            save.assert_not_called()

    def test_wrong_office_forged_quote_button_and_foreign_token(self):
        key = self.key
        with lab._Trial(self.index) as trial, lab._Trial(self.index) as other:
            foreign = lab._confirm(other, self.case)
            for attr in ("store", "snapshot"):
                with self.assertRaises(AttributeError):
                    setattr(trial, attr, getattr(other, attr))
            for bad in (list(key), (key[0], float(key[1])), (key[0], True), (key[0], key[1]+1)):
                first = trial.open(key)
                self.assertEqual(trial.respond(bad, first, 4), "stale")
                self.assertEqual(trial.respond(key, first, 4), "stale")
            for wrong in (foreign, replace(foreign, price=1), replace(foreign, item=9), None):
                last = lab._confirm(trial, self.case)
                self.assertEqual(trial.respond(key, wrong, 1), "stale")
                self.assertEqual(trial.respond(key, last, 1), "stale")
            first = trial.open(key)
            self.assertEqual(trial.respond(key, first, 1), "invalid_response")
            self.assertEqual(trial.respond(key, first, 4), "stale")
            for value, status in ((True, "stale"), (4, "invalid_response"), (8, "invalid_response")):
                last = lab._confirm(trial, self.case)
                self.assertEqual(trial.respond(key, last, value), status)
                self.assertEqual(trial.respond(key, last, 1), "stale")
            self.assertTrue(trial.unchanged() and other.unchanged())

    def test_wrong_tile_or_occupancy_and_broken_reload(self):
        with lab._Trial(self.index) as trial:
            first = trial.open(self.key)
            original = trial.snapshot
            session = replace(original.session, player_position=lab.MapPosition(self.case.site.floor, 1, 1))
            moved = replace(original, session=session)
            absent = replace(original, occupancy=replace(original.occupancy, upserts=()))
            for changed in (moved, absent):
                trial.store.save(lab.SLOT, lab.encode_local_runtime_save(changed))
                trial.reload()
                self.assertEqual(trial.open(self.key), "stale")
                self.assertEqual(trial.respond(self.key, first, 4), "stale")
            trial.store.save(lab.SLOT, lab.encode_local_runtime_save(original))
            trial.reload()
            last = lab._confirm(trial, self.case)
            trial.store.save(lab.SLOT, "{}")
            with self.assertRaises(ValueError):
                trial.reload()
            trial.store.save(lab.SLOT, lab.encode_local_runtime_save(original))
            self.assertEqual(trial.respond(self.key, last, 1), "stale")

    def test_failures_after_debits_bad_awards_and_changed_balance(self):
        with lab._Trial(self.index) as trial:
            for fault in ("factory", "insert"):
                with patch.object(lab, "_reward", wraps=lab._reward) as reward:
                    draft = lab._stage(trial.snapshot, self.case, fault)
                self.assertEqual(reward.call_count, int(fault == "insert"))
                player = draft.session.player_state
                self.assertEqual(player.character.fields, {"gold": 0, "level": 11})
                self.assertFalse(player.inventory)
                self.assertTrue(trial.unchanged())
            with patch.object(lab, "_reward", return_value=lab._unit(0, 2602)):
                self.assertEqual(trial.respond(self.key, lab._confirm(trial, self.case), 1), "rejected")
            with patch.object(lab, "_reward", side_effect=RuntimeError):
                last = lab._confirm(trial, self.case)
                with self.assertRaises(RuntimeError):
                    trial.respond(self.key, last, 1)
                self.assertEqual(trial.respond(self.key, last, 1), "stale")
            self.assertTrue(trial.unchanged())
            stage = lab._stage

            def overcharge(*args):
                draft = stage(*args)
                draft.session.player_state.character = lab.PlayerState({"gold": -1, "level": 11})
                return draft

            with patch.object(lab, "_stage", overcharge):
                self.assertEqual(trial.respond(self.key, lab._confirm(trial, self.case), 1), "rejected")
            self.assertTrue(trial.unchanged())

    def test_intervening_disk_change_blocks_publication(self):
        with lab._Trial(self.index) as trial, lab._Trial(self.index, control="short") as changed:
            replacement = changed.store.load(lab.SLOT)
            stage = lab._stage

            def intervene(*args):
                draft = stage(*args)
                trial.store.save(lab.SLOT, replacement)
                return draft

            with patch.object(lab, "_stage", intervene):
                self.assertEqual(trial.respond(self.key, lab._confirm(trial, self.case), 1), "stale")
            self.assertEqual(trial.store.load(lab.SLOT), replacement)
            trial.reload()
            self.assertEqual(trial.open(self.key), "stale")

    def test_atomic_replace_failure_then_reopen_and_retry(self):
        with lab._Trial(self.index) as trial:
            path, = trial.store.root.iterdir()
            initial = path.read_bytes()
            last = lab._confirm(trial, self.case)
            with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                with self.assertRaises(OSError):
                    trial.respond(self.key, last, 1)
            self.assertEqual(list(trial.store.root.iterdir()), [path])
            self.assertEqual(path.read_bytes(), initial)
            self.assertTrue(trial.unchanged())
            self.assertEqual(trial.respond(self.key, last, 1), "stale")
            trial.reload()
            self.assertEqual(trial.respond(self.key, lab._confirm(trial, self.case), 1), "committed")
            trial.reload()
            player = trial.snapshot.session.player_state
            self.assertEqual(player.character.fields, {"gold": 0, "level": 11})
            self.assertEqual(player.inventory, {lab.InventorySlot(0): lab._unit(0, self.case.item)})
