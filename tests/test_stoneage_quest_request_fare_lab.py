"""No charge may survive without its exact candidate destination."""
from collections import Counter
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_fare_lab as lab
from tools import stoneage_quest_request_timed as timed


class FareTests(unittest.TestCase):
    def test_public_matrix_only_joint_success_writes(self):
        writes = Counter()
        save = lab.LocalFilesystemPersistenceStore.save

        def count(store, slot, payload):
            save(store, slot, payload)
            writes[store.root] += 1

        with patch.object(lab.LocalFilesystemPersistenceStore, "save", count):
            report = lab.lab_report()
        self.assertEqual(report, json.loads(json.dumps(report)))
        self.assertEqual(Counter(writes.values()), {1: 10, 2: 10})
        self.assertTrue(all(not path.exists() for path in writes))
        self.assertEqual(report["price"], 300)
        self.assertEqual(report["balances"], [99, 299, 300, 301])
        self.assertEqual(report["outcomes"], dict(insufficient=10, committed=10))
        self.assertEqual(report["landing_failure_retried"], 10)
        self.assertEqual([report[k] for k in ("cancelled", "switched", "stale_after_reload")], [20] * 3)
        self.assertEqual({k for k, v in report["limits"].items() if v}, {"synthetic_adjacent", "supplied_balance"})

    def test_only_two_paid_sources_and_strict_initial_values(self):
        rows = timed.source_scope()["paid"]
        for changes in (dict(money=299), dict(money=300.0), dict(confirmation_required=1), dict(free_empty=False),
                        dict(target=[31301, 10, 104]), dict(source=[40, 13, 1]), dict(template=21),
                        dict(key=["genout/40npc.create", False]), dict(time=1), dict(path=rows[0]["path"])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                lab._bind([rows[0], {**rows[1], **changes}])
        for rows2 in (rows[:1], rows[::-1], rows + rows[:1]):
            with self.assertRaises(ValueError):
                lab._bind(rows2)
        for i, gold in ((True, 300), (-1, 300), (5, 300), (0, True), (0, 300.0), (0, -1), (0, 302)):
            with self.assertRaises(ValueError):
                lab._Trial(i, gold)

    def test_only_gold_and_position_change_for_all_five_carried_states(self):
        self.assertEqual([c.state.level for c in lab._cases()], [31, 31, 30, 69, 70])
        for i, c in enumerate(lab._cases()):
            args = c.site.key, lab.FACING
            with lab._Trial(i, 301) as trial:
                old = trial.snapshot.session
                self.assertEqual(old.player_position, lab.MapPosition(40, 13, 18) if i < 2 else lab.MapPosition(40, 2, 8))
                self.assertEqual(trial.respond(*args, trial.open(*args), True), "committed")
                trial.reload()
                new = trial.snapshot.session
                self.assertEqual(new.player_position,
                                 lab.MapPosition(31501, 32, 2) if i < 2 else lab.MapPosition(31401, 92, 27))
                self.assertEqual(old.player_state.character.fields["gold"], 301)
                self.assertEqual(new.player_state.character.fields, dict(gold=1, field17=20, level=c.state.level))
                self.assertEqual(new.player_state.inventory, old.player_state.inventory)
                bag = [(k.value, v.template_id.value) for k, v in sorted(new.player_state.inventory.items())]
                self.assertEqual(bag, [(0, 2414)] if i < 2 else [(0, 2606), (1, 2605), (2, 2604)])
                flags = [f"NOWEV:{23+i}"] if i < 2 else [f"ENDEV:{n}" for n in (4, 32, 33, 34)]
                self.assertEqual(new.world_flags, old.world_flags)
                self.assertEqual(new.world_flags, {"other:unchanged", "fixture:keep"} |
                                 {f"{lab.CONTRACT}:{flag}" for flag in flags})

    def test_real_disk_replace_failure_keeps_source_and_balance_then_retries(self):
        for i, c in enumerate(lab._cases()):
            for gold in (300, 301):
                args = c.site.key, lab.FACING
                with lab._Trial(i, gold) as trial:
                    path, = trial.store.root.iterdir()
                    raw, start = path.read_bytes(), trial.snapshot
                    quote = trial.open(*args)
                    with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                        self.assertEqual(trial.respond(*args, quote, True), "rejected")
                    self.assertIs(trial.snapshot, start)
                    self.assertEqual(path.read_bytes(), raw)
                    self.assertEqual(list(trial.store.root.iterdir()), [path])
                    self.assertEqual(trial.respond(*args, quote, True), "stale")
                    trial.reload()
                    self.assertEqual(trial.respond(*args, trial.open(*args), True), "committed")
                    trial.reload()
                    self.assertEqual(trial.snapshot, lab._fixture(c, gold - 300, landed=True))

    def test_foreign_same_site_tokens_invalid_buttons_and_profile_mismatch(self):
        args = lab._cases()[0].site.key, lab.FACING
        with lab._Trial(0, 300) as a, lab._Trial(1, 300) as b:
            mine, theirs = a.open(*args), b.open(*args)
            self.assertEqual(a.respond(*args, theirs, True), "stale")
            self.assertEqual(a.respond(*args, mine, True), "stale")
            self.assertEqual(a.respond(*args, a.open(*args), 1), "stale")
            self.assertEqual(a.respond(*args, replace(a.open(*args), price=1), True), "stale")
            self.assertEqual(a.open(args[0], (-1, False)), "stale")
            self.assertTrue(a.clean() and b.clean())
            a.store.save(lab.SLOT, b.store.load(lab.SLOT))
            with self.assertRaises(ValueError):
                a.reload()
            self.assertTrue(b.clean())

    def test_intervening_change_to_balance_inventory_or_flags_invalidates_quote(self):
        c = lab._cases()[0]
        args = c.site.key, lab.FACING
        for change in ("gold", "items", "flags", "position", "occupancy"):
            with self.subTest(change=change), lab._Trial(0, 301) as trial:
                quote = trial.open(*args)
                edited = lab._fixture(c, 300 if change == "gold" else 301)
                session = edited.session
                if change == "items":
                    session.player_state.inventory.clear()
                elif change == "flags":
                    edited = replace(edited, session=replace(session, world_flags=lab.seq.KEEP))
                elif change == "position":
                    edited = replace(edited, session=replace(session, player_position=c.target))
                elif change == "occupancy":
                    edited = replace(edited, occupancy=lab.seq.EMPTY)
                payload = lab.encode_local_runtime_save(edited)
                trial.store.save(lab.SLOT, payload)
                self.assertEqual(trial.respond(*args, quote, True), "stale")
                trial.reload()
                self.assertEqual(trial.open(*args), "stale")
                self.assertEqual(trial.store.load(lab.SLOT), payload)

    def test_partial_or_wrong_landing_cannot_publish(self):
        c = lab._cases()[0]
        args = c.site.key, lab.FACING
        with lab._Trial(0, 301) as trial:
            paid = lab._fixture(c, 1)
            wrong = replace(paid, session=replace(paid.session, player_position=lab._cases()[-1].target))
            for invalid in (paid, wrong, lab._fixture(c, 301, landed=True), lab._fixture(c, 0, landed=True)):
                with patch.object(lab, "_draft", return_value=invalid):
                    self.assertEqual(trial.respond(*args, trial.open(*args), True), "rejected")
                self.assertTrue(trial.clean())

    def test_newer_write_during_draft_is_not_overwritten(self):
        c = lab._cases()[-1]
        args = c.site.key, lab.FACING
        draft = lab._draft
        payload = lab.encode_local_runtime_save(lab._fixture(c, 299))
        with lab._Trial(4, 300) as trial:
            def intervene(*args, **kwargs):
                trial.store.save(lab.SLOT, payload)
                return draft(*args, **kwargs)

            with patch.object(lab, "_draft", intervene):
                self.assertEqual(trial.respond(*args, trial.open(*args), True), "stale")
            self.assertEqual(trial.store.load(lab.SLOT), payload)
