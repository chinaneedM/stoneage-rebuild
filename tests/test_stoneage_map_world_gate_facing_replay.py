import json
import tempfile
from pathlib import Path
from unittest import TestCase

from tools.stoneage_map_world_gate_facing_replay import (
    positions, pinned, traces, matrix, TALK, BOTH, ONE, ISSUE, PINS,
)


class FacingProbeTests(TestCase):
    def test_live_stands_and_independent_controls(self):
        data = positions()
        self.assertEqual(len(data), 7)
        self.assertEqual({(site, cell) for _, site, cell in data}, {
            ((811, 30, 20, 4), (811, 31, 21)), ((851, 29, 20, 4), (851, 28, 21)),
            ((20301, 200, 39, 0), (20301, 200, 38))})

    def test_modified_walk_is_rejected_before_parsing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "walk.json"
            path.write_text(json.dumps({"gate_walk": {}}))
            with self.assertRaisesRegex(ValueError, "identity"):
                pinned(path, "0" * 40)

    def test_reject_incomplete_or_invented_trace(self):
        self.assertEqual(set(PINS), {TALK, ISSUE, BOTH, ONE})
        with self.assertRaises(ValueError):
            traces([])
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            traces([dict(symbol=name, va=p[0], instructions=[(p[0], "nop")]) for name, p in PINS.items()])

    def test_measure_disagreement_instead_of_overwriting_answers(self):
        data = matrix(lambda caller, site, person: "refused")
        self.assertEqual(set(data), {TALK, ISSUE})
        for grid in data.values():
            self.assertEqual([r["cases"] for r in grid], [512] * 3)
            self.assertEqual([r["disagreement_count"] for r in grid], [64, 8, 0])
            self.assertEqual([r["counts"] for r in grid], [{"refused": 512}] * 3)
