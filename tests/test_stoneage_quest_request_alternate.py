"""Keep the two 20401 entry receipts separate even at shared later positions."""
from collections import Counter
from dataclasses import replace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_continuation_lab as lab


def apply(trial, action):
    if action.kind == "move":
        return trial.travel(action.key, action.place.digest)
    if action.kind == "pay":
        return trial.pay(action.key, trial.quote(action.key, 4), True)
    result = trial.respond(action.key, *lab.sequence._ready(trial, action.leg))
    if isinstance(result, lab.sequence._Page):
        return trial.respond(action.key, result, 1)
    return result


def advance(trial, count):
    for action in trial.plan[1:count+1]:
        if apply(trial, action) not in (True, "closed", "committed"):
            raise AssertionError("unexpected rejection")
        trial.reload()


class AlternateTests(unittest.TestCase):
    def test_default_unchanged_and_alternate_keeps_one_slot(self):
        writes = Counter()
        save = lab.LocalFilesystemPersistenceStore.save

        def count(store, slot, payload):
            save(store, slot, payload)
            writes[store.root] += 1

        with patch.object(lab.LocalFilesystemPersistenceStore, "save", count):
            report = lab.alternate_report()
        self.assertEqual(Counter(writes.values()), {4: 4, 17: 4})
        self.assertTrue(all(not root.exists() for root in writes))
        self.assertEqual((report["placement"], report["entry"]), (1824, [20401, 28, 49]))
        self.assertTrue(report["distinct_first_receipt"])
        self.assertEqual(report["shared_following_segments"], 4)
        self.assertEqual((report["postfare_steps"], report["transfer_steps"]), (693, 536))
        self.assertEqual((report["paid"], report["insufficient"], report["balance_windows_checked"]), (4, 4, 24))
        default = lab.lab_report()
        self.assertEqual(lab.digest(default), "906a85b5b0bc3ce75a876bd8812f13fbc7956d66b08cb7d15eb452345cca0413")
        self.assertEqual(report["limits"], default["limits"])
        for row, prior in zip(report["cases"], default["cases"], strict=True):
            self.assertEqual(row, dict(prior, steps=prior["steps"] - (0 if prior["insufficient"] else 2)))
            if row["insufficient"]:
                self.assertEqual((row["remaining"], row["slots"]), (row["balance"], [[5, 2414]]))
            else:
                self.assertEqual(row["steps"], 1668 if row["origin"] == 23 else 1611)
                self.assertEqual([row["level"], row["field17"], row["remaining"]], [31, 20, row["balance"] - 300])
                self.assertEqual([row["now"], row["end"], row["slots"]],
                                 [[row["origin"]], [7, 8], [[5, 2414], [6, 1206]]])

    def test_every_visit_uses_the_verified_secondary_record(self):
        report = lab.evidence.load_report()
        lab.evidence.verify(report)
        observed = report["observation"]["paths"]["secondary"]
        for name in lab.NAMES:
            visits = lab._visits(name, 1824)
            for row, visit in zip(observed, visits, strict=True):
                self.assertEqual((visit.start, visit.stand), (lab.MapPosition(*row["start"]),
                                                             lab.MapPosition(*row["stand"])))
                self.assertEqual((visit.steps, visit.facing, visit.warps, visit.digest),
                                 (row["steps"], row["facing"], tuple(row["warps"]), row["walk_sha256"]))
                self.assertEqual(visit.effect.before.level, 31)
                self.assertIn(int(name[-2:]), visit.effect.before.now)
            self.assertNotEqual(visits[0].digest, lab._visits(name)[0].digest)
            self.assertEqual(visits[1:], lab._visits(name)[1:])

    def test_no_substitution_of_other_entry_or_first_approach(self):
        for chosen, wrong in ((1822, 1824), (1824, 1822)):
            with lab._Trial("from24", 300, entry=chosen) as trial:
                advance(trial, 5)
                old = lab._crossings(wrong)[1]
                route, approach = trial.plan[6:8]
                self.assertFalse(trial.travel(wrong, old.proof))
                self.assertFalse(trial.travel(chosen, old.proof))
                self.assertEqual(trial.index, 5)
                self.assertTrue(apply(trial, route))
                trial.reload()
                self.assertEqual(trial.snapshot.session.player_position, lab.MapPosition(*lab._entry(chosen)))
                self.assertFalse(trial.travel(approach.key, lab._visits("from24", wrong)[0].digest))
                self.assertEqual(trial.open(trial.plan[8].key), "held")
                self.assertTrue(apply(trial, approach))
                self.assertEqual(trial.snapshot.session.player_state.character.fields["walk_sha256"],
                                 lab._visits("from24", chosen)[0].digest)

    def test_shared_position_and_proof_cannot_authorize_foreign_page_or_save(self):
        with lab._Trial("from23", 301) as primary, lab._Trial("from23", 301, entry=1824) as other:
            for trial in (primary, other):
                advance(trial, 9)
            left, right = primary.snapshot.session, other.snapshot.session
            self.assertNotEqual(left.world_profile, right.world_profile)
            self.assertEqual(replace(left, world_profile=right.world_profile), right)
            key = other.plan[10].key
            own = other.open(key)
            self.assertEqual(other.respond(key, primary.open(key), 4), "stale")
            self.assertEqual(other.respond(key, own, 4), "stale")
            other.store.save(lab.SLOT, primary.store.load(lab.SLOT))
            with self.assertRaises(ValueError):
                other.reload()
            self.assertTrue(primary.clean())

    def test_bad_placement_type_and_swapped_crossing_rows(self):
        rows = lab.postfare.source_scope()["segments"]
        for placement in (1824.0, True, 1823, "1824"):
            with self.assertRaises(ValueError):
                lab._Trial("from24", 301, entry=placement)
        for key in ("placement", "trigger", "landing", "steps", "walk_sha256"):
            altered = dict(rows[2], **{key: rows[1][key]})
            with self.subTest(field=key), self.assertRaises(ValueError):
                lab._bind_crossings([rows[0], altered], 1824)

    def test_disk_failure_on_both_distinct_movements_preserves_previous_save(self):
        with lab._Trial("from23", 300, entry=1824) as trial:
            advance(trial, 5)
            path, = trial.store.root.iterdir()
            for move in trial.plan[6:8]:
                before = path.read_bytes()
                with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                    self.assertFalse(apply(trial, move))
                self.assertEqual(path.read_bytes(), before)
                self.assertTrue(trial.clean())
                trial.reload()
                self.assertTrue(apply(trial, move))
                trial.reload()
                self.assertEqual(lab.encode(trial.snapshot), move.expected)
