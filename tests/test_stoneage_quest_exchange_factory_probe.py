"""Offline data and scope checks. Public CI never needs the PC executable."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.stoneage_quest_exchange_probe import digest
from tools import stoneage_quest_exchange_factory_probe as factory


def row(item, count=b"", flag=b""):
    values = [b""] * 27
    values[16], values[24], values[25] = str(item).encode(), count, flag
    return b",".join(values)


class NumericExpectation:
    """Build public expectations independently from the controlled numeric columns."""

    def __init__(self, raw, functions, rows):
        self.rows = rows

    def measure(self, ids):
        readings = []
        for item in ids:
            cells = self.rows[item].split(b",")
            values = [int(cells[16]), int(cells[24] or b"1"), int(cells[25] or b"0")]
            readings.append([item, values, [[values, values], [values, values]]])
        return readings


class FactoryBoundary(unittest.TestCase):
    def test_verified_scope_and_distinct_columns(self):
        refs = factory.selected()
        self.assertEqual(sorted(refs), [2446, 2449, *range(2469, 2475), 2590, 2591, 2592])
        self.assertTrue(all(r["campile"] is None and r["upinums"] is None for r in refs.values()))
        self.assertEqual(factory.control(row(2446), (None, None)), row(2446))
        self.assertEqual(factory.control(row(2446), (0, None)), row(2446, b"0"))
        self.assertEqual(factory.control(row(2446), (7, 1)), row(2446, b"7", b"1"))
        for bad, pair in ((row(2449), (0, None)), (row(2446, b"0"), (7, 1)),
                          (row(2446), (6, 1)), (b"", (None, None))):
            with self.assertRaises(ValueError):
                factory.control(bad, pair)

    def test_projection_matches_private_run_and_rejects_stage_drift(self):
        ids = sorted(factory.selected())
        samples = [row(i) for i in ids]
        refs = {i: {"line": j, "sha256": factory.digest(row(i))} for j, i in enumerate(ids, 1)}
        with patch.object(factory, "selected", return_value=refs), \
                patch.object(factory, "checked", side_effect=[b"", b"\n".join(samples)]), \
                patch.object(factory, "symbols", return_value=[]), \
                patch.object(factory, "ItemProbe", NumericExpectation):
            report = factory.run(Path.cwd())
        factory.verify(report)
        self.assertEqual(digest(report), "360d4b007e64eb27dea62cc6ec8d7edf923774850c774a54d15a1ba928b22b61")
        for pos in (0, 1):
            changed = json.loads(json.dumps(report))
            changed["originals"][0][2][1][pos][1] = 0
            with self.assertRaisesRegex(ValueError, "original readback"):
                factory.verify(changed)
        changed = json.loads(json.dumps(report))
        changed["controls"][1][1][1][1] = 1
        with self.assertRaisesRegex(ValueError, "control readback"):
            factory.verify(changed)
        with self.assertRaisesRegex(ValueError, "factory scope"):
            factory.verify(dict(report, actor_inventory=True))

    def test_reject_other_input_before_external_tools(self):
        with TemporaryDirectory() as folder, patch.object(factory, "symbols") as disassembly:
            root = Path(folder)
            (root / "gmsv.exe").write_bytes(b"unknown")
            with self.assertRaisesRegex(ValueError, "identity"):
                factory.run(root)
            disassembly.assert_not_called()


if __name__ == "__main__":
    unittest.main()
