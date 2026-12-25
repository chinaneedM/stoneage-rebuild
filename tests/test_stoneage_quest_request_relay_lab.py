"""Six measured transitions, two alternative delivery sites and no imported saves."""
from collections import Counter
from copy import deepcopy
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_relay_lab as lab


class RelayLab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.legs = lab._legs()

    def test_all_eight_site_combinations_and_write_boundaries(self):
        writes = Counter()
        save = lab.LocalFilesystemPersistenceStore.save

        def count(store, slot, payload):
            save(store, slot, payload)
            writes[store.root] += 1

        with patch.object(lab.LocalFilesystemPersistenceStore, "save", count):
            report = lab.lab_report()
        self.assertEqual(report, json.loads(json.dumps(report)))
        self.assertEqual((report["site_combinations"], report["completed_trials"]), (8, 10))
        self.assertEqual(report["held_controls"], dict(missing_4=1, unearned=2, missing_current=6,
                                                        duplicate_item=6, full=3))
        self.assertEqual(report["rollback_retried"], {"factory": 6, "insert": 6})
        self.assertEqual(report["terminal"], dict(items=[2606, 2605, 2604], now=[], end=[4, 32, 33, 34]))
        self.assertEqual((report["committed_and_reopened"], report["switched_desk_rejected"]), (60, 24))
        self.assertEqual(report["changed_bag"], 48)
        self.assertTrue(report["limits"]["event4_seed_only"])
        self.assertFalse(report["limits"]["route_verified"] or report["limits"]["player_write"])
        # Controls initialize once. Each complete run has six commits, eight
        # fixture moves and one initial write, plus six moves in switch trials.
        self.assertEqual(Counter(writes.values()), {1: 18, 15: 2, 21: 8})
        self.assertTrue(all(not root.exists() for root in writes))

    def test_rejects_reordered_awards_wrong_flags_and_ambiguous_sites(self):
        from tools.stoneage_quest_request_relay import replay_steps

        rows, report = replay_steps(), lab.site_report()
        for i, changes in ((0, {"end": ()}), (1, {"now": ()}), (2, {"ordinal": True}),
                           (4, {"before": (2605, 2606)}), (5, {"post_end": (4, 32, 34)})):
            with self.subTest(i=i), self.assertRaises(ValueError):
                lab._bind(rows[:i] + ({**rows[i], **changes},) + rows[i+1:], report)
        with self.assertRaises(ValueError):
            lab._bind(rows[:-1], report)
        for bad in ({"floor": 41}, {"qualification": "held"}, {"same_cell": [["other", 2]]}):
            copy = deepcopy(report)
            ref, = [s for s in copy["sites"] if s["path"] == lab.RECEIVER and s["floor"] == 42]
            ref.update(bad)
            with self.assertRaisesRegex(ValueError, "relay CREATE"):
                lab._bind(rows, copy)

    def test_missing_active_flag_blocks_both_desks_even_with_2603(self):
        for i, (name, state, site) in enumerate(lab._controls()):
            if name != "missing_current":
                continue
            self.assertFalse(state.now)
            self.assertEqual(state.ids[-1], 2603)
            with lab._Trial(control=i) as trial:
                initial = trial.store.load(lab.SLOT)
                leg, = [v for v in self.legs if v.pages == lab.GIVE and v.before.end == state.end]
                with self.assertRaisesRegex(ValueError, "inactive relay"):
                    lab._stage(trial.snapshot, leg, None)
                for _ in range(2):
                    self.assertEqual(trial.open(site.key), "held")
                    self.assertTrue(trial.clean())
                    trial.reload()
                self.assertEqual(trial.store.load(lab.SLOT), initial)
        for invalid in (True, 1.0, -1, 18):
            with self.assertRaises(ValueError):
                lab._Trial(control=invalid)

    def test_full_page_order_and_reopen_at_each_actual_mutation(self):
        with lab._Trial() as trial:
            for i, leg in enumerate(self.legs):
                site = leg.sites[0]
                self.assertTrue(trial.approach(site.key))
                before = trial.store.load(lab.SLOT)
                first = trial.open(site.key)
                self.assertIs(first.leg, leg)
                self.assertEqual(first.header, (0, 32, 235 if i % 2 else 234))
                menu = trial.respond(site.key, first, 32)
                self.assertEqual(menu.header, (0, 12, 235 if i % 2 else 234))
                self.assertEqual(trial.store.load(lab.SLOT), before)
                next_page = trial.respond(site.key, menu, 4)
                if i % 2:
                    self.assertEqual(next_page.header, (0, 1, 430))
                    self.assertEqual(trial.store.load(lab.SLOT), before)
                    self.assertEqual(trial.respond(site.key, next_page, 1), "committed")
                else:
                    self.assertEqual(next_page.header, (0, 32, 238))
                    saved = trial.store.load(lab.SLOT)
                    self.assertNotEqual(saved, before)
                    next_page = trial.respond(site.key, next_page, 32)
                    self.assertEqual(next_page.header, (0, 1, 238))
                    self.assertEqual(trial.store.load(lab.SLOT), saved)
                trial.reload()
                self.assertEqual(trial.respond(site.key, next_page, 1), "stale")
                self.assertEqual(trial.snapshot, lab._fixture(leg.after, site))
                self.assertTrue(trial.clean())
            self.assertEqual(trial.open(site.key), "complete")

    def test_duplicate_page_wrong_button_and_foreign_prompt(self):
        key = self.legs[0].sites[0].key
        with lab._Trial() as trial, lab._Trial() as peer:
            for wrong in (peer.open(key), replace(trial.open(key)), None):
                active = trial.open(key)
                self.assertEqual(trial.respond(key, wrong, 32), "stale")
                self.assertEqual(trial.respond(key, active, 32), "stale")
            for button in (True, 32.0, 4, 1, 8):
                self.assertIn(trial.respond(key, trial.open(key), button), ("invalid_response", "stale"))
            for invalid in (list(key), (key[0], float(key[1]))):
                self.assertFalse(trial.approach(invalid))
            self.assertTrue(trial.clean() and peer.clean())

    def test_same_xy_different_map_cannot_confirm_or_replay(self):
        ask, give = self.legs[:2]
        key = ask.sites[0].key
        with lab._Trial() as trial:
            page, button = lab._before_commit(trial, ask, ask.sites[0])
            trial.respond(key, page, button)
            trial.reload()
            a, b = give.sites
            self.assertEqual((a.x, a.y, b.x, b.y, a.floor, b.floor), (34, 25, 34, 25, 41, 42))
            self.assertTrue(trial.approach(a.key))
            token, button = lab._before_commit(trial, give, a)
            self.assertEqual(trial.respond(b.key, token, button), "stale")
            self.assertEqual(trial.respond(a.key, token, button), "stale")
            self.assertTrue(trial.approach(b.key))
            token, button = lab._before_commit(trial, give, b)
            self.assertEqual(trial.respond(b.key, token, button), "committed")
            trial.reload()
            self.assertTrue(trial.approach(a.key))
            self.assertEqual(trial.open(a.key), "held")
            self.assertEqual(trial.snapshot, lab._fixture(give.after, a))

    def test_factory_and_replace_failures_preserve_old_rewards_and_flags(self):
        with lab._Trial() as trial:
            for leg in self.legs:
                site = leg.sites[-1]
                self.assertTrue(trial.approach(site.key))
                original = trial.snapshot
                path, = trial.store.root.iterdir()
                initial = path.read_bytes()
                for fault in ("factory", "insert"):
                    with patch.object(lab.base, "_reward", wraps=lab.base._reward) as factory:
                        draft = lab._stage(original, leg, fault)
                    self.assertEqual(factory.call_count, int(fault == "insert"))
                    if leg.pages == lab.ASK:
                        self.assertEqual(draft, original)
                    else:
                        self.assertEqual(draft, lab._fixture(replace(leg.after, ids=leg.after.ids[:-1]), site))
                    self.assertTrue(trial.clean())
                page, button = lab._before_commit(trial, leg, site)
                with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                    with self.assertRaises(OSError):
                        trial.respond(site.key, page, button)
                self.assertEqual(trial.respond(site.key, page, button), "stale")
                self.assertEqual(list(trial.store.root.iterdir()), [path])
                self.assertEqual(path.read_bytes(), initial)
                self.assertIs(trial.snapshot, original)
                trial.reload()
                page, button = lab._before_commit(trial, leg, site)
                trial.respond(site.key, page, button)
                self.assertEqual(trial.snapshot, lab._fixture(leg.after, site))

    def test_wrong_award_and_intervening_store_change(self):
        ask = self.legs[0]
        site = ask.sites[0]
        with lab._Trial() as trial:
            page, button = lab._before_commit(trial, ask, site)
            with patch.object(lab.base, "_reward", return_value=lab.base._reward(2604)):
                self.assertEqual(trial.respond(site.key, page, button), "rejected")
            self.assertTrue(trial.clean())
            page, button = lab._before_commit(trial, ask, site)
            trial.store.save(lab.SLOT, "{}")
            self.assertEqual(trial.respond(site.key, page, button), "stale")
            self.assertEqual(trial.store.load(lab.SLOT), "{}")
            with self.assertRaises(ValueError):
                trial.reload()
