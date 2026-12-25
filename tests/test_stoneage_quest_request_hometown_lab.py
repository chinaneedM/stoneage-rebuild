"""Controlled empty starts must never share a save, prompt or movement receipt."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_villages_lab as lab


class HometownTests(unittest.TestCase):
    def test_adjacent_default_unchanged_and_invalid_hometowns_rejected(self):
        self.assertEqual(lab.digest(lab.lab_report()),
                         "bce1c4486f3f99056ee6e8b91f2cb03595a0c1f08b73763fe957bc7e2da063eb")
        with patch.object(lab.LocalFilesystemPersistenceStore, "save") as save:
            for invalid in (True, 1.0, "1", 0, 3, 4, 5, -1):
                with self.subTest(birth=invalid), self.assertRaises(ValueError):
                    lab._Trial(birth=invalid)
            save.assert_not_called()

    def test_empty_start_in_own_profile_cannot_open_either_site(self):
        for birth, start in ((1, (1006, 15, 22)), (2, (2006, 20, 16))):
            with lab._Trial(birth=birth) as trial:
                original = trial.store.load(lab.SLOT)
                trial.reload()
                session = trial.snapshot.session
                self.assertEqual(session.player_position, lab.MapPosition(*start))
                self.assertEqual(session.hometown_ordinal, birth)
                self.assertEqual(session.player_state.character.fields, dict(level=1, gold=99, field17=20))
                self.assertFalse(session.player_state.inventory)
                self.assertEqual(session.world_flags, lab.base._flags(lab.base.STATES[0]))
                for stop in lab._stops():
                    self.assertEqual(trial.open(stop.site.key), "held")
                    self.assertFalse(trial.travel(*lab._trip(stop)))
                self.assertEqual(trial.store.load(lab.SLOT), original)
                self.assertTrue(trial.clean())

    def test_profile_and_birth_must_both_match_on_reload(self):
        with lab._Trial() as default, lab._Trial(birth=1) as a, lab._Trial(birth=2) as b:
            self.assertEqual(len({x.snapshot.session.world_profile for x in (default, a, b)}), 3)
            self.assertEqual(len({x.store.root for x in (default, a, b)}), 3)
            changed = replace(a.snapshot, session=replace(a.snapshot.session, hometown_ordinal=2))
            for payload in (b.store.load(lab.SLOT), default.store.load(lab.SLOT), lab.encode(changed)):
                a.store.save(lab.SLOT, payload)
                with self.assertRaises(ValueError):
                    a.reload()
                self.assertEqual(a.store.load(lab.SLOT), payload)
            self.assertTrue(b.clean() and default.clean())

    def test_only_initial_and_arrival_writes_never_reach_the_first_station(self):
        writes = {}
        save = lab.LocalFilesystemPersistenceStore.save

        def count(store, slot, payload):
            save(store, slot, payload)
            writes.setdefault(store.root, []).append(payload)

        with patch.object(lab.LocalFilesystemPersistenceStore, "save", count), \
                patch.object(lab.base, "_stage", side_effect=AssertionError("unreached callback")):
            report = lab.hometown_report()
        self.assertEqual([len(v) for v in writes.values()], [2, 2])
        self.assertTrue(all(not p.exists() for p in writes))
        self.assertEqual((report["arrivals_reopened"], report["station_held"], report["dialogues_committed"]),
                         (2, 2, 0))
        self.assertEqual({r["birth"]: (r["landing"], r["placements"], r["steps"]) for r in report["cases"]},
                         {1: ([100, 706, 488], [4054, 861], 74), 2: ([100, 79, 614], [4184, 870], 35)})
        for row in report["cases"]:
            self.assertFalse(row["reached_station"] or row["items"] or row["now"] or row["end"])

    def test_bad_proof_or_adding_908_never_advances_the_hometown_slot(self):
        with lab._Trial() as adjacent:
            first = lab.base._chain()[0]
            token = adjacent.open(first.site.key)
            for birth, route in lab._approaches().items():
                other = lab._approaches()[3-birth]
                with lab._Trial(birth=birth) as trial:
                    args = birth, route.placements, route.proof
                    self.assertFalse(trial.arrive(float(birth), route.placements, route.proof))
                    self.assertFalse(trial.arrive(other.birth, other.placements, other.proof))
                    self.assertFalse(trial.arrive(birth, other.placements, route.proof))
                    self.assertFalse(trial.arrive(birth, route.placements, other.proof))
                    self.assertFalse(trial.arrive(birth, route.placements + (908,), route.proof))
                    self.assertTrue(trial.arrive(*args))
                    trial.reload()
                    saved = trial.store.load(lab.SLOT)
                    self.assertFalse(trial.arrive(*args))
                    self.assertFalse(trial.travel(first.site.key, route.placements + (908,), route.proof))
                    self.assertFalse(trial.travel(*lab._trip(lab._stops()[-1])))
                    self.assertEqual(trial.open(first.site.key), "held")
                    self.assertEqual(trial.respond(first.site.key, token, 4), "stale")
                    self.assertEqual(trial.store.load(lab.SLOT), saved)
                    self.assertEqual(trial.snapshot, lab._birth_image(route, landed=True))

    def test_forged_arrival_at_1400_or_swapped_post_save_rejected(self):
        with lab._Trial(birth=1) as a, lab._Trial(birth=2) as b:
            for trial in (a, b):
                r = trial._route
                self.assertTrue(trial.arrive(r.birth, r.placements, r.proof))
            fake = replace(a.snapshot, session=replace(a.snapshot.session, player_position=lab._stops()[0].stand))
            for payload in (lab.encode(fake), b.store.load(lab.SLOT)):
                a.store.save(lab.SLOT, payload)
                with self.assertRaises(ValueError):
                    a.reload()
                self.assertEqual(a.open(lab._stops()[0].site.key), "stale")

    def test_failed_disk_replacement_at_each_arrival_allows_retry(self):
        for birth, route in lab._approaches().items():
            with lab._Trial(birth=birth) as trial:
                path, = trial.store.root.iterdir()
                before = path.read_bytes()
                args = birth, route.placements, route.proof
                with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                    self.assertFalse(trial.arrive(*args))
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(list(trial.store.root.iterdir()), [path])
                trial.reload()
                self.assertEqual(trial.snapshot, lab._birth_image(route))
                self.assertTrue(trial.arrive(*args))
                trial.reload()
                self.assertEqual(trial.snapshot, lab._birth_image(route, landed=True))
