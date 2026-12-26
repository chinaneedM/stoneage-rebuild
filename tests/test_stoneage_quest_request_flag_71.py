from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_flag_71 as audit
from tools import stoneage_quest_request_handoff_recovery as lab


class Preloaded71(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.collect()
        cls.plan = lab._plan("preloaded-71")

    def test_owner_coverage_and_split_controls(self):
        hits = self.doc["flag_positions"]
        self.assertEqual(len(hits), 58)
        self.assertEqual([row for row in hits if row[3] == 122], [[807, 0, "finish", 122]])
        self.assertEqual([row for row in hits if row[3] == 123],
                         [[806, 1, "ENDEV=", 123], [807, 0, "finish", 123]])
        self.assertFalse(any(self.doc["limits"].values()))
        controls = self.doc["independent"]
        self.assertEqual([row["replies"] for _, row in controls], [[8], [8], [4], [4]])
        for v in (hits[:-1], hits[::-1], [[806, 1, "ENDEV=", 122]]+hits[1:]):
            with self.assertRaises(ValueError):
                audit._check_owners(v)
        copied = deepcopy(controls)
        copied[1][1] = copied[2][1]
        with self.assertRaises(ValueError):
            audit._contrast(copied)

    def test_different_bag_layout_cannot_reuse_other_delivery(self):
        step = self.plan.steps[2]
        self.assertEqual(step.slots, ((5, 19645), (9, 19637), (10, 19638), (11, 19639), (12, 19640)))
        self.assertEqual(step.cleared, (9, 10, 11, 12, 5))
        self.assertEqual(step.grants, ((5, 1292),))
        original = self.doc["routes"]["normal"]
        for change in ({"cleared":[5, 6, 7, 8, 9]}, {"inserted":[9]}, {"decline":1}):
            trial = deepcopy(original)
            trial["rows"][2].update(change)
            with self.assertRaises(ValueError):
                audit._verify_route("normal", trial)

    def test_loss_blocked_even_if_later_request_is_identical(self):
        plan = self.plan
        for name, i, fault, target, observed in audit.failed():
            self.assertEqual((name, i, target), (plan.name, 2, 1))
            failed = self.doc["routes"][fault]
            self.assertEqual(failed["rows"][4]["selected"][0], [2, 1])
            self.assertEqual(failed["rows"][5]["changes"], [[3, [["take", 72]]]])
            self.assertEqual(failed["boundary"]["before"][0], [])
            self.assertEqual(observed.after.end, (4, 69, 70, 122, 123))
            with TemporaryDirectory() as root:
                store = lab.disk.LocalFilesystemPersistenceStore(Path(root))
                store.save(lab.SLOT, plan.images[2])
                with patch.object(type(store), "save", side_effect=AssertionError("unsafe publication")):
                    self.assertFalse(lab._publish(store, plan, 2, observed))
                    with self.assertRaises(ValueError):
                        lab._publish(store, plan, 5, plan.steps[5])
                fresh = lab.disk.LocalFilesystemPersistenceStore(Path(root))
                self.assertEqual(lab._read(fresh, plan), (1, 2))
                self.assertTrue(lab._publish(fresh, plan, 2, plan.steps[2]))
                self.assertEqual(lab._read(store, plan), (3, 4, 5))
                with self.assertRaises(ValueError):
                    lab._publish(store, plan, 2, plan.steps[2])
                self.assertTrue(lab._publish(store, plan, 5, plan.steps[5]))
                self.assertEqual(lab._read(fresh, plan), (6,))

    def test_random_service_is_not_a_seventh_step(self):
        plan = self.plan
        edge = self.doc["routes"]["normal"]["boundary"]
        self.assertEqual(edge["before"], [[[5, 1292]], [71, 72], [4, 69, 70, 122, 123], 1, 20])
        self.assertEqual(edge["scans"][-1][4], audit.service.RANDOM)
        self.assertNotIn("post", edge)
        self.assertEqual(len(plan.steps), 6)
        with TemporaryDirectory() as root:
            store = lab.disk.LocalFilesystemPersistenceStore(Path(root))
            store.save(lab.SLOT, plan.images[-1])
            with patch.object(lab.disk, "_stage", side_effect=AssertionError("unobserved draft")):
                for i in (5, 6):
                    with self.assertRaises(ValueError):
                        lab._publish(store, plan, i, edge)
            self.assertEqual(store.load(lab.SLOT), plan.images[-1])

    def test_stopped_call_cannot_supply_a_completed_actor(self):
        rows = self.doc["routes"]
        for mutation in (dict(post=[]), dict(reads_sha256="0"*64), dict(before=rows["insert"]["boundary"]["before"])):
            trial = deepcopy(rows["normal"])
            trial["boundary"].update(mutation)
            with self.assertRaises(ValueError):
                audit._verify_route("normal", trial)
        with self.assertRaises(ValueError):
            audit._verify_route("insert", rows["factory"])

    def test_catalogue_cannot_supply_the_preloaded_materials(self):
        data = audit.input_sources()
        self.assertEqual(data["preloaded"], list(range(19633, 19641)))
        self.assertEqual(data["defined_here"], data["preloaded"]+[19645])
        self.assertEqual(data["numeric_grants"], [[807, "GetItem", 1292], [809, "GetItem", 19645]])
        self.assertEqual([r[2] for r in data["unlinked"]], [1292, 1292])
        self.assertEqual(len(data["unresolved_awards"]), 1)

    def test_full_profile(self):
        self.assertEqual([r.commit_index for r in self.plan.steps], [3, -1, 1, -1, -1, 2])
        self.assertEqual(lab._replay(self.plan.name), dict(pages=13, contacts=6, commits=3, unchanged=3))
        with self.assertRaises(ValueError):
            audit.route("71")


if __name__ == "__main__":
    unittest.main()
