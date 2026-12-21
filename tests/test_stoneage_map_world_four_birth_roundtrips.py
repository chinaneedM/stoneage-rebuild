"""Public controls for private round-trip evidence. Never require an owner save."""
import json
from types import SimpleNamespace
from unittest import TestCase

from tools.stoneage_map_world_four_birth_roundtrips import (
    FEE, INPUT_DIGEST, REPORT, MapPosition, visit,
)
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_six_table_admission import REPLAY


class RoundTripEvidence(TestCase):
    @classmethod
    def setUpClass(cls):
        receipt = json.loads(pinned(REPORT, "ed808dc5382644cb4e0d490a0fb51f759df17aae"))
        cls.data = receipt["result"]
        cls.inputs = receipt["runtime_sha256"]
        cls.trips = cls.data["trips"]
        cls.sources = {r["line"]: r for r in json.loads(REPLAY.read_bytes())["result"]["rows"]}

    def test_real_starts_and_both_orders(self):
        self.assertEqual(self.inputs, INPUT_DIGEST)
        self.assertEqual((self.data["maps"], self.data["expansion_edges"]), (1067,2814))
        self.assertEqual(self.data["control_cells_excluded"], 27)
        self.assertFalse(self.data["synthetic_placement"] or self.data["native_execution_verified"])
        self.assertTrue(self.data["temporary_saves_only"])
        self.assertEqual(self.data["new_active_edges"], 0)
        self.assertEqual([(r["birth"],r["reverse_order"]) for r in self.trips],
                         [(b,rev) for b in range(1,5) for rev in (False,True)])
        self.assertEqual(len({r["command_sha256"] for r in self.trips}), 8)
        self.assertEqual(sum(t["commands"] for t in self.trips), 18225)
        self.assertEqual(sum(t["checkpoints"] for t in self.trips), 216)
        for trip in self.trips:
            self.assertEqual(trip["start"], trip["end"])
            self.assertEqual(trip["start"][0], trip["birth"]*1000+6)
            self.assertEqual([v["line"] for v in trip["visits"]],
                             [538,537,2941,2940] if trip["reverse_order"] else [2940,2941,537,538])

    def test_crossing_continuity_and_costs(self):
        for trip in self.trips:
            paid = trip["birth"] < 3
            balance = self.data["initial_stone"]
            self.assertEqual([c["target"][0] for c in trip["charges"]], [31501,31401] if paid else [])
            events = [(step, src, dest) for step,src,dest in trip["crossings"]]
            for c in trip["charges"]:
                self.assertEqual(c["debit"], FEE)
                balance -= FEE
                self.assertEqual(c["balance"], balance)
                self.assertEqual(c["adjacent"][0], 40)
                self.assertEqual(sum(abs(x-y) for x,y in zip(c["adjacent"], c["site"])), 1)
                events.append((c["step"], c["adjacent"], c["target"]))
            self.assertEqual(trip["balance"], balance)
            pos, cursor = trip["start"], 0
            for step, source, dest in sorted(events):
                self.assertGreater(step, cursor)
                self.assertEqual(pos[0], source[0])
                self.assertGreaterEqual(step-cursor, max(abs(pos[i]-source[i]) for i in (1,2)))
                pos, cursor = dest, step
            self.assertEqual(pos[0], trip["end"][0])
            self.assertGreaterEqual(trip["commands"]-cursor, max(abs(pos[i]-trip["end"][i]) for i in (1,2)))

    def test_landing_departure_and_inverse_trigger(self):
        for trip in self.trips:
            crossings = {k:(a,b) for k,a,b in trip["crossings"]}
            for audit in trip["visits"]:
                src = self.sources[audit["line"]]
                k, off = audit["arrival_step"], audit["off"]
                a,b = src["origin"],src["destination"]
                self.assertEqual(crossings[k], (a,b))
                self.assertNotIn(k+1, crossings)
                self.assertEqual(off[0], b[0])
                self.assertEqual(max(abs(off[i]-b[i]) for i in (1,2)), 1)
                self.assertEqual(crossings[k+2], (b,a))

    def test_cave_has_separate_return_only_approaches(self):
        cuts = self.data["cave_checks"]
        self.assertEqual([r["birth"] for r in cuts], [1,2,3,4])
        for row in cuts:
            self.assertEqual(row["landing"][0], 10202)
            self.assertEqual({row["entry"], row["attempted"]}, {10201,10203})
            self.assertEqual(row["ordinary_exits"], [row["entry"]])
            self.assertEqual(row["status"], "DIRECTED_FRONTIER_EXHAUSTED")

    def test_wrong_inverse_and_timed_edge_rejected_before_movement(self):
        row = self.sources[537]
        src, dest = MapPosition(*row["origin"]), MapPosition(*row["destination"])
        for target, time in ((dest,None), (src,1)):
            edges = {src: SimpleNamespace(destination=dest,time_token=None),
                     dest: SimpleNamespace(destination=target,time_token=time)}
            graph = SimpleNamespace(active_warp_at=edges.get)
            with self.assertRaisesRegex(ValueError, "reciprocal endpoint"):
                visit(SimpleNamespace(graph=graph), row)
