"""Public checks of the 24-section item projection and isolated replay digest."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_remaining_items as items


FLAGGED = {11863, 11872, 11873, 11874, 18558}


def numeric_model(size, ids):
    """Independent expectation for the private trace, without executing any original code."""
    records = []
    for item in ids:
        fields = [item, 1, int(item in FLAGGED)]
        records.append([item, fields, [[fields, fields], [fields, fields]]])
    return records, list(range(2, 2 + 2 * len(ids)))


class RemainingItemEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.roles = items.selected()

    def test_distinct_template_roles_and_restricted_absence(self):
        roles = {key: set(v) for key, v in self.roles.items()}
        self.assertEqual({key: len(v) for key, v in roles.items()},
                         dict(positive=14, negative=12, deletion=24, reward=23))
        self.assertEqual(roles["negative"] - roles["positive"] - roles["deletion"] - roles["reward"],
                         set(range(2712, 2719)))
        self.assertEqual(set.union(*roles.values()), set(self.rows))
        self.assertEqual({i for i, r in self.rows.items() if r["campile"] == 1}, FLAGGED)
        self.assertEqual(len(self.rows), 43)

    def test_array_scope_and_pinned_measurements(self):
        report = items.build(self.rows, self.roles, numeric_model)
        items.verify(report)
        self.assertEqual(items.trace_digest(report), "1deebce8778e71e9c5d6c6d0550eca3d5fe12ad1eb45aa548ff71374f925cebb")
        self.assertEqual([size for size, _ in report["batches"]], [24]*7 + [4]*3)
        self.assertEqual([i for _, ids in report["batches"] for i in ids], sorted(self.rows))
        self.assertEqual(report["small_array_controls"], [2414, 11863])
        self.assertEqual((report["registrations"], report["control_registrations"]), (86, 4))
        for change in (dict(roles={}), dict(field9_one=[]), dict(registrations=90),
                       dict(delivery_verified=True), dict(stacking_verified=True), dict(actor_inventory=True)):
            with self.assertRaisesRegex(ValueError, "evidence"):
                items.verify(dict(report, **change))

    def test_reject_partial_registration_and_size_dependent_fields(self):
        def missing_slot(size, ids):
            records, slots = numeric_model(size, ids)
            return records, slots[:-1]

        def divergent_control(size, ids):
            records, slots = numeric_model(size, ids)
            if size == 4 and ids == [11863]:
                records[0][2][0][1][2] = 0
            return records, slots

        with self.assertRaisesRegex(ValueError, "slots"):
            items.build(self.rows, self.roles, missing_slot)
        with self.assertRaisesRegex(ValueError, "array control"):
            items.build(self.rows, self.roles, divergent_control)

    def test_verify_raw_sources_before_disassembly(self):
        with TemporaryDirectory() as directory, patch.object(items, "symbols") as parse:
            root = Path(directory)
            (root / "gmsv.exe").write_bytes(b"unrecognized")
            with self.assertRaisesRegex(ValueError, "identity"):
                items.run(root)
            with patch.object(items, "checked", side_effect=[b"", b"not-a-source-row\n"*13254]):
                with self.assertRaisesRegex(ValueError, "physical item identity"):
                    items.run(root)
            parse.assert_not_called()


if __name__ == "__main__":
    unittest.main()
