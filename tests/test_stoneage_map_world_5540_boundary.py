"""Directional limits and negative controls for the isolated 5540 replay."""
import json
from unittest import TestCase

from tools.stoneage_map_world_5540_boundary import (
    CORE, ENTRY, EXIT, FEEDERS, INPUT_DIGEST, INTERNAL, REPORT, plan, select,
)
from tools.stoneage_map_world_missing_floor_audit import pinned


class BoundaryTests(TestCase):
    @classmethod
    def setUpClass(cls):
        record = json.loads(pinned(REPORT, "18082d2d6f64ba123a6470b08ca7e6619d8f65ba"))
        cls.result = record["result"]
        cls.inputs = record["runtime_sha256"]

    def test_preserve_scope(self):
        d = self.result
        self.assertEqual(self.inputs, INPUT_DIGEST)
        self.assertEqual(d["component"], sorted(CORE))
        self.assertEqual(d["feeders"], [5580, 5582])
        self.assertEqual((d["source_records"], d["matched_active"], d["temporary_edges"],
                          d["internal_directions"]), (2981, 14, 22, 29))
        self.assertEqual((d["sources"]["files_verified"], d["sources"]["inline_matches"],
                          d["sources"]["custom_excluded"]), (2205, 14, 1))
        self.assertTrue(d["synthetic_initial_placement"] and d["temporary_saves_only"])
        self.assertFalse(d["sources"]["dynamic_references_ruled_out"])
        self.assertFalse(d["birth_access_verified"] or d["return_from_117_verified"])
        self.assertEqual(d["new_active_edges"], 0)

    def test_replay_from_each_feeder(self):
        runs = self.result["journeys"]
        self.assertEqual(len(runs), 2)
        self.assertEqual({r["seed"][0] for r in runs}, FEEDERS)
        self.assertEqual({r["order"][0] for r in runs}, ENTRY)
        for r in runs:
            self.assertEqual(r["seed"][0], {416: 5582, 417: 5580}[r["order"][0]])
            self.assertEqual(set(r["order"][1:]), INTERNAL)
            self.assertEqual(r["order"][-1], 414)
            self.assertEqual(r["fork"], [5576, 18, 60])
            self.assertEqual(r["commands_to_fork"], 3216)
            self.assertEqual(r["checkpoints"], len(r["order"]) + len(EXIT))
            self.assertEqual([e["line"] for e in r["exits"]], sorted(EXIT))
            self.assertEqual([e["commands"] for e in r["exits"]], [26, 26, 27, 28, 29])
            self.assertTrue(all(e["landing"] == [117, 180, 99] for e in r["exits"]))
            self.assertEqual(len({e["command_sha256"] for e in r["exits"]}), 5)
        self.assertEqual(runs[0]["exits"], runs[1]["exits"])

    def test_no_reverse_inference_or_partial_success(self):
        lines = sorted(INTERNAL - {414}) + [414]
        graph = {n: {} for n in INTERNAL | ENTRY | EXIT}
        for a, b in zip([416] + lines, lines):
            graph[a][b] = (b,)
        graph[414] = {n: (n,) for n in EXIT}
        self.assertEqual(plan(graph, 416), [416] + lines)
        with self.assertRaisesRegex(ValueError, "all internal"):
            plan(graph, 417)
        del graph[414][418]
        with self.assertRaisesRegex(ValueError, "five exits"):
            plan(graph, 416)

    def test_unloaded_external_predecessor_is_not_filtered(self):
        pairs = [(5540, n) for n in CORE | {117}] + [(n, 5540) for n in CORE | FEEDERS]
        pairs += [(999999, 5582)]
        with self.assertRaisesRegex(ValueError, "directed boundary"):
            select([dict(origin=(a, 1, 2), destination=(b, 3, 4)) for a, b in pairs])
