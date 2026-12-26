from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_birth_inventory as inventory


class BirthInventory(unittest.TestCase):
    def test_each_draft_and_fixed_random_endpoint(self):
        report = inventory.report()
        self.assertFalse(any(report["limits"].values()))
        self.assertEqual(len(report["rows"]), 13)
        self.assertEqual(report["owner_fields"], [-1, 1])
        templates = [[n, 1, 0] for n in (3666, 3678, 3696, 3708, 3726, 3738)]
        baseline = report["rows"][:8]
        self.assertEqual([r["case"] for r in baseline],
                         [(b, k, 7, None) for b in range(1, 5) for k in (0, 32767)])
        for row in baseline:
            self.assertEqual(row["table"], templates)
            self.assertEqual(row["staged"], templates)
            self.assertEqual(row["created"], [-1]*7 + [2, 3, 4, 5, 6, 1])
            self.assertEqual(row["previous"], [-1]*6)
            self.assertEqual(row["registered"], [r[1] for r in row["bag"]])
            self.assertEqual([r[0] for r in row["bag"]], list(range(5, 11)))
            self.assertEqual([r[2:] for r in row["bag"]], templates)
            self.assertEqual(row["empty"][-2:], [11, 11])
            self.assertEqual(row["lookup"][-2:], [-1, -1])
            self.assertEqual(row["draws"], 396)
            self.assertEqual(row["stop"], "end")

    def test_registration_shortage_preserves_prior_slots(self):
        cases = inventory.report()["rows"][8:11]
        for row, size, count in zip(cases, (4, 6, 24), (3, 5, 6)):
            self.assertEqual(row["case"][2], size)
            self.assertEqual(row["requests"], list(inventory.q.CONFIGURED[:13]))
            self.assertEqual(row["registered"][count:], [-1]*(6-count))
            self.assertEqual(row["created"][7:], row["registered"])
            self.assertEqual([r[2] for r in row["bag"]], list(inventory.q.PRESENT[:count]))
            self.assertEqual(row["empty"][-1], 5+count)
            self.assertEqual(len(set(r[1] for r in row["bag"])), count)
            self.assertEqual(row["stop"], "end")

    def test_slot_shortage_stops_before_next_lookup(self):
        full, sparse = inventory.report()["rows"][-2:]
        for row in (full, sparse):
            self.assertEqual(row["empty"][-1], -1)
            self.assertEqual(row["stop"], "no_space")
            self.assertEqual(row["draws"], 66*len(row["bag"]))
        self.assertEqual(full["lookup"], [])
        self.assertEqual(full["requests"], [])
        self.assertEqual(full["bag"], [])
        self.assertEqual(sparse["requests"], list(inventory.q.CONFIGURED[:10]))
        self.assertEqual([r[0] for r in sparse["bag"]], [5, 12, 19])
        self.assertEqual([r[2] for r in sparse["bag"]], [3666, 3678, 3696])

    def test_reject_altered_observations(self):
        rows = inventory.report()["rows"]
        for field, index, value in (("created", 0, 1), ("registered", -1, -1),
                                    ("previous", 0, 1), ("lookup", -1, 0),
                                    ("empty", -1, 10), ("staged", 2, [3696, 0, 0]),
                                    ("bag", 4, [9, 1, 3726, 1, 0])):
            with self.subTest(field=field), self.assertRaises(ValueError):
                changed = deepcopy(rows)
                changed[0][field][index] = value
                inventory._check(changed)

    def test_private_mode_rejects_absent_or_changed_settings(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            with self.assertRaises(ValueError):
                inventory.report(root)
            (root / "setup.cf").write_bytes(b"ITEM8=3666")
            with self.assertRaises(ValueError):
                inventory.report(root)
