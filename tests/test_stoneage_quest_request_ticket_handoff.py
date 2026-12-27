from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tools import stoneage_quest_request_ticket_handoff as lab


class TicketHandoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.moves = lab._corridors()
        cls.paid = lab.paid._expected()

    def test_two_distinct_checkpoints_per_birth(self):
        report = lab.report()
        self.assertFalse(any(report["limits"].values()))
        self.assertEqual([r["birth"] for r in report["rows"]], [3, 4])
        for r in report["rows"]:
            held, paid = r["return_copy"], r["separate_control"]
            self.assertEqual((held["legs"], held["steps"], held["stand"], held["end"]),
                             (4, 309, (10202, 21, 32), [1]))
            self.assertEqual((paid["legs"], paid["steps"], paid["stand"], paid["end"]),
                             (3, 117, (10202, 21, 28), []))
            self.assertEqual((held["gold"], paid["gold"]), (1000000, 999800))
            self.assertEqual(held["slots"], list(enumerate(lab.paid.prefix, 5)))
            self.assertEqual(paid["slots"], held["slots"]+[(12, 2422)])
            self.assertNotIn("landing", held)
            self.assertEqual(paid["landing"], [10202, 21, 33])

    def test_reject_wrong_birth_mode_and_unpaid_images(self):
        for key in (1, 2, 3.0, True, "3"):
            with self.assertRaises(ValueError):
                lab._select(self.paid, key)
        for change in (dict(case=[4, 0, 1, 24]), dict(gold=1000000), dict(field30=8),
                       dict(mode="reverse_keys"), dict(gates=[]), dict(ids=list(lab.paid.prefix))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                lab._select([dict(self.paid[0], **change), *self.paid[1:]], 3)

    def test_stop_shortcut_wrong_profile_or_unproved_heading_before_save(self):
        for route in self.moves:
            store = Mock()
            profile, initial = lab._profile(route, 3), lab._origin(route, 3)
            other = lab.ISOLATED if route == lab.ORDINARY else lab.ORDINARY
            moves = self.moves[route]
            last = moves[-1]
            for changed in (moves[:-1], moves[::-1], self.moves[other], iter(moves),
                            moves[:-1]+(replace(last, steps=last.steps-1),),
                            moves[:-1]+(replace(last, target=replace(last.target, facing=4)),)):
                with self.assertRaises(ValueError):
                    lab._walk(store, profile, 3, initial, route, changed)
            for who in (lab._profile(other, 3), lab._profile(route, 4)):
                with self.assertRaises(ValueError):
                    lab._walk(store, who, 3, initial, route, moves)
            store.load.assert_not_called()
            store.save.assert_not_called()

    def test_same_position_does_not_admit_missing_ticket_or_foreign_receipt(self):
        profile = lab._profile(lab.ISOLATED, 3)
        place = self.moves[lab.ISOLATED][-1].target
        row = lab._select(self.paid, 3)
        with TemporaryDirectory() as folder:
            store = lab.seq.LocalFilesystemPersistenceStore(Path(folder))
            before = lab._expected(profile, 3, place, True)
            good = lab.travel.encode(before)
            store.save(lab.SLOT, good)
            for other in (lab._select(self.paid, 4), self.paid[0]["gates"][1][0],
                          dict(row, moved=True), dict(row, target_chain=[]), dict(row, actor=row["start"])):
                with self.assertRaises(ValueError):
                    lab._landing(store, profile, 3, place, other)
                self.assertEqual(store.load(lab.SLOT), good)
            del before.session.player_state.inventory[lab.seq._slot(12)]
            missing = lab.travel.encode(before)
            store.save(lab.SLOT, missing)
            with self.assertRaises(ValueError):
                lab._landing(store, profile, 3, place, row)
            self.assertEqual(store.load(lab.SLOT), missing)

    def test_cross_store_replay_fails_before_writing(self):
        name = lab._profile(lab.ORDINARY, 3)
        stand = lab._origin(lab.ORDINARY, 3)
        with TemporaryDirectory() as folder:
            store = lab.seq.LocalFilesystemPersistenceStore(Path(folder))
            for birth, isolated in ((3, True), (4, False)):
                candidate = lab.travel.encode(lab._expected(name, birth, stand, isolated))
                store.save(lab.SLOT, candidate)
                with self.assertRaises(ValueError):
                    lab._walk(store, name, 3, stand, lab.ORDINARY, self.moves[lab.ORDINARY])
                self.assertEqual(store.load(lab.SLOT), candidate)

    def test_landing_requires_an_independent_route_even_when_save_matches_input(self):
        profile = lab._profile(lab.ISOLATED, 3)
        place = self.moves[lab.ISOLATED][-1].target
        foreign = self.moves[lab.ORDINARY][-1].target
        row = lab._select(self.paid, 3)
        for change in (dict(proof=foreign.proof), dict(proof=""), dict(site=987), dict(site=False),
                       dict(site=0.0), dict(facing=2.0), dict(position=(10202, 21, 28.0))):
            with self.subTest(change=change), TemporaryDirectory() as folder:
                wrong = replace(place, **change)
                store = lab.seq.LocalFilesystemPersistenceStore(Path(folder))
                saved = place if "position" in change or "facing" in change else wrong
                raw = lab.travel.encode(lab._expected(profile, 3, saved, True))
                store.save(lab.SLOT, raw)
                with patch.object(lab, "_advance", wraps=lab._advance) as advance, self.assertRaises(ValueError):
                    lab._landing(store, profile, 3, wrong, row)
                advance.assert_not_called()
                self.assertEqual(store.load(lab.SLOT), raw)

    def test_numeric_aliases_in_saved_fields_do_not_match_a_paid_control(self):
        profile = lab._profile(lab.ISOLATED, 3)
        place = self.moves[lab.ISOLATED][-1].target
        row = lab._select(self.paid, 3)
        raw = lab.travel.encode(lab._expected(profile, 3, place, True))
        for value in ("true", "1.0"):
            with self.subTest(value=value), TemporaryDirectory() as folder:
                store = lab.seq.LocalFilesystemPersistenceStore(Path(folder))
                other = raw.replace('"level":1,', '"level":'+value+',')
                self.assertNotEqual(other, raw)
                store.save(lab.SLOT, other)
                with self.assertRaisesRegex(ValueError, "changed checkpoint"):
                    lab._landing(store, profile, 3, place, row)
                self.assertEqual(store.load(lab.SLOT), other)

    def test_rewound_first_leg_is_not_used_as_the_next_start(self):
        profile = lab._profile(lab.ISOLATED, 3)
        origin = lab._origin(lab.ISOLATED, 3)
        raw = lab.travel.encode(lab._expected(profile, 3, origin, True))
        advance = lab._advance

        def rewind(*args):
            fresh = advance(*args)
            fresh.save(lab.SLOT, raw)
            return fresh

        with TemporaryDirectory() as folder, patch.object(lab, "_advance", side_effect=rewind) as wrapped:
            store = lab.seq.LocalFilesystemPersistenceStore(Path(folder))
            store.save(lab.SLOT, raw)
            with self.assertRaisesRegex(ValueError, "walk checkpoint"):
                lab._walk(store, profile, 3, origin, lab.ISOLATED, self.moves[lab.ISOLATED])
            self.assertEqual(wrapped.call_count, 1)
            self.assertEqual(store.load(lab.SLOT), raw)

    def test_final_reads_reject_changed_balance_even_with_identical_flags_and_markers(self):
        profile = lab._profile(lab.ISOLATED, 3)
        place = self.moves[lab.ISOLATED][-1].target
        row = lab._select(self.paid, 3)

        def changed_after(operation, amount):
            def run(*args):
                fresh = operation(*args)
                raw = fresh.load(lab.SLOT)
                changed = raw.replace(f'"gold":{amount},', '"gold":99,')
                self.assertNotEqual(changed, raw)
                fresh.save(lab.SLOT, changed)
                return fresh
            return run

        with TemporaryDirectory() as folder:
            store = lab.seq.LocalFilesystemPersistenceStore(Path(folder))
            store.save(lab.SLOT, lab.travel.encode(lab._expected(profile, 3, place, True)))
            with patch.object(lab, "_advance", changed_after(lab._advance, lab.paid.PAID)), \
                    self.assertRaisesRegex(ValueError, "changed checkpoint"):
                lab._landing(store, profile, 3, place, row)
        with patch.object(lab, "_walk", changed_after(lab._walk, lab.guard.GOLD)), \
                self.assertRaisesRegex(ValueError, "changed checkpoint"):
            lab._exercise(3, self.moves, self.paid)

    def test_changed_between_reads_or_bad_projection_cannot_overwrite(self):
        profile = lab._profile(lab.ISOLATED, 3)
        start = lab._origin(lab.ISOLATED, 3)
        draft = lab._expected(profile, 3, start, True)
        after = lab._expected(profile, 3, self.moves[lab.ISOLATED][0].target, True)
        raw = lab.travel.encode(draft)
        store = Mock()
        store.load.side_effect = [raw, raw+" ", raw]
        self.assertEqual(lab._publish(store, profile, raw, after, after), "stale")
        self.assertEqual(lab._publish(store, profile, raw, draft, after), "mismatch")
        store.save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
