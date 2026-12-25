"""Public numeric cross-checks without a private executable or game inventory."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_handoff_items as items
from tools.stoneage_quest_exchange_probe import digest


def expected_records():
    # Trace order follows the two independent loader calls.
    records = []
    for item in (1264, 1982, 1983, 1984, 2414, 2463, 2464, 2503, 2504, 2506, 2446, 2449):
        values = [item, 1, 0]
        records.append([item, values, [[values, values], [values, values]]])
    return items.receipt(records, [
        dict(size=24, returned=list(range(2, 24)) + [1, 4294967295], complete=False),
        dict(size=25, returned=list(range(2, 25)) + [1], complete=True, records_sha256=digest(records)),
    ])


class HandoffInitialization(unittest.TestCase):
    def test_public_join_and_measurement_digest(self):
        report = expected_records()
        items.verify(report)
        rows = items.selected_rows()
        self.assertEqual({n for n, _, _ in report["originals"]}, set(rows))
        self.assertEqual((rows[1264]["type"], rows[1264]["level"]), (9, 30))
        self.assertTrue(all((r["type"], r["level"]) == (16, 0) for n, r in rows.items() if n != 1264))
        self.assertEqual(digest(report), "c59c2ec387d4a123d4a28980ddb5cb891503c2b384ed2c02c9952ab0065e326b")

    def test_reject_broken_join_or_missing_stage(self):
        report = expected_records()
        for path, replacement in (
            (("batches",), report["batches"][:1]),
            (("array_checks", 0, "complete"), True),
            (("array_checks", 1, "returned", -1), 0),
            (("originals",), report["originals"][:-1]),
            (("originals", 0, 1, 0), 1982),
            (("originals", 2, 2, 0, 0, 1), 0),
            (("originals", -1, 2, 1, 1, 2), False),
            (("actor_inventory",), True),
            (("full_table_loaded",), True),
        ):
            changed = json.loads(json.dumps(report))
            target = changed
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = replacement
            with self.assertRaisesRegex(ValueError, "initialization"):
                items.verify(changed)

    def test_identity_before_measurement(self):
        with TemporaryDirectory() as folder, patch.object(items, "symbols") as disassembly:
            local = Path(folder)
            (local / "gmsv.exe").write_bytes(b"incorrect")
            with self.assertRaisesRegex(ValueError, "identity"):
                items.run(local)
            with patch.object(items, "checked", side_effect=[b"", b"row\n" * 2100]):
                with self.assertRaisesRegex(ValueError, "physical item row"):
                    items.run(local)
            disassembly.assert_not_called()


if __name__ == "__main__":
    unittest.main()
