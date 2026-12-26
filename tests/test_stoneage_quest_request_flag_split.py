from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_flag_split as split
from tools import stoneage_quest_request_handoff_recovery as lab


Store = lab.disk.LocalFilesystemPersistenceStore
FIRST, SECOND = split.FIRST, split.SECOND


class Supplied71Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = split.report()
        cls.first = lab._plan(FIRST)
        cls.second = lab._plan(SECOND)
        cls.continuous = lab._plan("preloaded-71")

    def test_two_independent_inputs_and_read_only_revisits(self):
        self.assertEqual(split.names(), ("first-four-71", "second-five-71"))
        self.assertFalse(any(self.data["limits"].values()))
        self.assertEqual(self.data["before"], {
            FIRST: [[[5, 19633], [6, 19634], [7, 19635], [8, 19636]], [71], [4, 69, 70], 1, 20],
            SECOND: [[[5, 19645], [6, 19637], [7, 19638], [8, 19639], [9, 19640]], [71], [4, 69, 70], 1, 20],
        })
        for plan, sites, commit, reward in ((self.first, [809, 813, 808], 3, 19645),
                                            (self.second, [807, 812, 806], 1, 1292)):
            self.assertEqual([s.site for s in plan.steps], sites)
            self.assertEqual([s.commit_index for s in plan.steps], [commit, -1, -1])
            self.assertEqual(plan.steps[0].grants, ((5, reward),))
            self.assertEqual(len(set(plan.images[1:])), 1)
            self.assertEqual(lab._replay(plan.name), dict(contacts=3, commits=1, unchanged=2, pages=commit+3))
        self.assertEqual(self.first.steps[-1].post_slots, ((5, 19645),))
        self.assertNotEqual(self.first.steps[-1].after, self.second.steps[0].before)
        with self.assertRaises(ValueError):
            split.route(self.continuous.name)

    def test_packed_and_sparse_deliveries_cannot_swap_receipts(self):
        packed, sparse = self.second.steps[0], self.continuous.steps[2]
        self.assertEqual((packed.before, packed.after), (sparse.before, sparse.after))
        self.assertEqual([p for p, _ in packed.slots], [5, 6, 7, 8, 9])
        self.assertEqual([p for p, _ in sparse.slots], [5, 9, 10, 11, 12])
        self.assertEqual(packed.cleared, (6, 7, 8, 9, 5))
        self.assertEqual(sparse.cleared, (9, 10, 11, 12, 5))
        with TemporaryDirectory() as root:
            store = Store(Path(root))
            for plan, i, other in ((self.first, 0, self.continuous.steps[0]),
                                   (self.second, 0, sparse), (self.continuous, 2, packed)):
                store.save(lab.SLOT, plan.images[i])
                with patch.object(lab.disk, "_stage", side_effect=AssertionError("foreign draft")):
                    with self.assertRaises(ValueError):
                        lab._publish(store, plan, i, other)
                self.assertEqual(store.load(lab.SLOT), plan.images[i])
            for image in (self.first.images[-1], self.continuous.images[2], self.continuous.images[3]):
                store.save(lab.SLOT, image)
                with self.assertRaises(ValueError):
                    lab._read(store, self.second)

    def test_neither_material_loss_nor_completion_flags_authorize_partial_save(self):
        failures = split.failed()
        self.assertCountEqual([f[:4] for f in failures],
                              [(name, 0, tag, 1) for name in (FIRST, SECOND) for tag in ("factory", "insert")])
        for name, _, tag, _, failed in failures:
            with self.subTest(name=name, tag=tag), TemporaryDirectory() as root:
                plan = lab._plan(name)
                complete = plan.steps[0]
                row = self.data["rows"][name][tag][0]
                self.assertEqual(row["requested"], [19645 if name == FIRST else 1292])
                self.assertEqual(["insert"] in row["changes"][0][1], tag == "insert")
                self.assertEqual(failed.cleared, (5, 6, 7, 8) if name == FIRST else (6, 7, 8, 9, 5))
                self.assertEqual((failed.grants, failed.post_slots, failed.after.ids), ((), (), ()))
                self.assertEqual(failed.after.now, (71,))
                self.assertEqual(failed.after.end, (4, 69, 70) if name == FIRST else (4, 69, 70, 122, 123))
                store = Store(Path(root))
                store.save(lab.SLOT, plan.images[0])
                with patch.object(Store, "save", autospec=True, side_effect=Store.save) as save:
                    self.assertFalse(lab._publish(store, plan, 0, failed))
                    save.assert_not_called()
                    fresh = Store(Path(root))
                    self.assertEqual(fresh.load(lab.SLOT), plan.images[0])
                    self.assertEqual(lab._read(fresh, plan), (0,))
                    self.assertTrue(lab._publish(fresh, plan, 0, complete))
                    self.assertEqual(lab._read(store, plan), (1, 2, 3))
                    for i, step in enumerate(plan.steps):
                        with self.assertRaises(ValueError):
                            lab._publish(store, plan, i, step)
                    save.assert_called_once_with(fresh, lab.SLOT, plan.images[1])

    def test_reject_forged_success_and_incomplete_disk_image(self):
        for name, _, tag, _, failed in split.failed():
            with self.subTest(name=name, tag=tag), TemporaryDirectory() as root:
                plan = lab._plan(name)
                store = Store(Path(root))
                store.save(lab.SLOT, plan.images[0])
                step = plan.steps[0]
                forged = replace(failed, grants=step.grants, post_slots=step.post_slots, after=step.after)
                self.assertEqual(forged, step)
                with self.assertRaises(ValueError):
                    lab._publish(store, plan, 0, forged)
                self.assertEqual(store.load(lab.SLOT), plan.images[0])
                partial = lab._successor(plan.profile, plan.images[0], failed, 1)
                store.save(lab.SLOT, partial)
                with self.assertRaises(ValueError):
                    lab._publish(store, plan, 0, step)
                self.assertEqual(store.load(lab.SLOT), partial)

    def test_tampered_calls_flags_slots_and_revisits(self):
        for name, tag, i, change in (
                (FIRST, "factory", 0, dict(inserted=[5])),
                (FIRST, "insert", 2, dict(replies=[8])),
                (SECOND, "normal", 0, dict(cleared=[9, 10, 11, 12, 5])),
                (SECOND, "insert", 0, dict(post=[[], [71], [4, 69, 70], 1, 20])),
                (SECOND, "normal", 0, dict(decline=1))):
            rows = deepcopy(self.data["rows"])
            rows[name][tag][i].update(change)
            with self.subTest(name=name, tag=tag, change=change), self.assertRaises(ValueError):
                split._verify(rows)
