"""Verify the measured prefixes and the closed boundary of each hometown slot."""
from copy import deepcopy
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_frontier as field
from tools import stoneage_quest_request_villages_lab as lab


class Grid:
    def __init__(self):
        self.cells = {(473, 299), (472, 299), (473, 298), (472, 298), (472, 297)}
        self.blocked = {(472, 297)}

    def free(self, p):
        return self.point(p) and p not in self.blocked

    def point(self, p):
        return p in self.cells


def arrive(trial):
    route = lab._approaches()[trial.prefix[0]]
    if not trial.arrive(route.birth, route.placements, route.proof):
        raise AssertionError("landing rejected")
    trial.reload()
    return trial.store.load(lab.SLOT)


class FrontierTests(unittest.TestCase):
    def test_two_slots_three_positions_each_no_dialogue_or_facing(self):
        writes = []
        save = lab.LocalFilesystemPersistenceStore.save

        def record(store, slot, data):
            save(store, slot, data)
            writes.append((store.root, slot))

        with patch.object(lab.LocalFilesystemPersistenceStore, "save", record), \
                patch.object(lab._Trial, "open", side_effect=AssertionError("interaction")):
            doc = field.source_scope()
        self.assertEqual(json.loads(json.dumps(doc)), doc)
        self.assertEqual(doc["stop"], [100, 472, 298])
        self.assertEqual((doc["landings_reopened"], doc["stops_reopened"]), (2, 2))
        self.assertEqual([(r["landing"], r["field_steps"], r["total_steps"]) for r in doc["cases"]],
                         [([100, 706, 488], 280, 354), ([100, 79, 614], 480, 515)])
        self.assertEqual({k for k, v in doc["limits"].items() if v}, {"aggregate_moves", "temporary_only"})
        self.assertEqual(len(set(writes)), 2)
        self.assertEqual(writes, [writes[0]] * 3 + [writes[-1]] * 3)
        self.assertTrue(all(not root.exists() for root, _ in writes))

    def test_paired_prefix_cannot_be_swapped_or_extended(self):
        doc = field.home.source_scope()
        scope = field.presence.source_scope()
        for i, value in ((1, 281), (2, doc["measurements"]["approaches"][1][2])):
            changed = deepcopy(doc)
            changed["measurements"]["approaches"][0][i] = value
            with self.assertRaisesRegex(ValueError, "prefix"):
                field._bind(changed, scope)
        scope["summary"]["passage"] = "OPEN"
        with self.assertRaisesRegex(ValueError, "boundary"):
            field._bind(doc, scope)

    def test_independent_search_and_replay_guard_both_diagonal_sides(self):
        landing = (100, 473, 299)
        prefix = 1, landing, 1, field.digest([landing, [7]])
        self.assertEqual(field._verify(Grid(), prefix), 1)
        for side in ((473, 298), (472, 299)):
            grid = Grid()
            grid.blocked.add(side)
            with self.assertRaisesRegex(ValueError, "different field prefix"):
                field._verify(grid, prefix)
            with patch.object(field, "_search", return_value=[7]), self.assertRaisesRegex(ValueError, "corner"):
                field._verify(grid, prefix)
        with self.assertRaisesRegex(ValueError, "blocked endpoint"):
            field._search(Grid(), landing[1:], field.GUARD[1:])
        grid = Grid()
        grid.blocked.clear()
        with self.assertRaisesRegex(ValueError, "guard occupancy"):
            field._verify(grid, prefix)

    def test_only_the_matching_landing_can_advance_once(self):
        one, two = field._prefixes()
        with field._Trial(1) as trial:
            self.assertFalse(trial.advance(*one, field.STOP))
            saved = arrive(trial)
            for end in (field.GUARD, (100, 472, 296), (100, 472, 293), (1400, 70, 89), (100, -1, 298)):
                self.assertFalse(trial.advance(*one, end))
            for i, bad in enumerate((True, two[1], one[2] + 1, two[3])):
                altered = (*one[:i], bad, *one[i+1:])
                self.assertFalse(trial.advance(*altered, field.STOP))
            self.assertEqual(trial.store.load(lab.SLOT), saved)
            self.assertTrue(trial.advance(*one, field.STOP))
            trial.reload()
            session = trial.snapshot.session
            self.assertEqual(session.player_position, field.MapPosition(*field.STOP))
            self.assertNotIn("facing", session.player_state.character.fields)
            self.assertFalse(session.player_state.inventory)
            self.assertFalse(trial.advance(*one, field.STOP))
            trial.store.save(lab.SLOT, saved)
            with self.assertRaisesRegex(ValueError, "stale"):
                trial.reload()

    def test_changed_position_memory_and_foreign_save_are_rejected(self):
        with field._Trial(2) as trial:
            landing = arrive(trial)
            session = replace(trial.snapshot.session, player_position=field.MapPosition(*field.GUARD))
            forged = replace(trial.snapshot, session=session)
            with patch.object(field, "_moved", return_value=forged):
                self.assertFalse(trial.advance(*trial.prefix, field.STOP))
            self.assertEqual(trial.store.load(lab.SLOT), landing)
            trial.snapshot = forged
            self.assertFalse(trial.advance(*trial.prefix, field.STOP))
            trial.reload()
            trial.store.save(lab.SLOT, lab.encode(forged))
            self.assertFalse(trial.advance(*trial.prefix, field.STOP))
            with self.assertRaisesRegex(ValueError, "foreign"):
                trial.reload()
            self.assertEqual(trial.store.load(lab.SLOT), lab.encode(forged))

    def test_save_failure_preserves_landing_for_retry(self):
        with field._Trial(2) as trial:
            saved = arrive(trial)
            with patch.object(lab.LocalFilesystemPersistenceStore, "save", side_effect=OSError):
                self.assertFalse(trial.advance(*trial.prefix, field.STOP))
            self.assertEqual(trial.store.load(lab.SLOT), saved)
            trial.reload()
            self.assertTrue(trial.advance(*trial.prefix, field.STOP))
            trial.reload()
            self.assertTrue(trial.clean())


if __name__ == "__main__":
    unittest.main()
