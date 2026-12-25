"""The coordinate in the NPC argument does not establish a directed entrance."""
from copy import deepcopy
import json
import unittest

from tools import stoneage_quest_request_ruri_gate as ruri


class RuriGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = ruri.source_scope()
        cls.npc = ruri.gate.read(ruri.gate.NPC)
        cls.graphics = ruri.gate.read(ruri.gate.GRAPHICS)
        cls.blocks = ruri.frozen_catalogue()["source_event_blocks"]

    def test_three_outbound_only_and_seven_placements(self):
        self.assertEqual(json.loads(json.dumps(self.doc)), self.doc)
        geometry = self.doc["geometry"]
        self.assertEqual((geometry["classic_records"], geometry["ordered_edges"], geometry["inbound"]),
                         (2826, 2828, 0))
        self.assertEqual([r[0] for r in geometry["exits"]], [1575, 1576, 1577])
        self.assertEqual(self.doc["gate"]["target_floor_references"], 7)
        self.assertIsNone(self.doc["destination"])
        self.assertEqual(self.doc["noncombat_ingress"], "UNVERIFIED")
        self.assertFalse(any(self.doc["limits"].values()))

    def test_coordinate_coincides_with_return_trigger(self):
        gate = self.doc["gate"]
        self.assertEqual((gate["source"], gate["population_cap"], gate["create_time"]),
                         ([21014, 14, 14], 1, 60000))
        ref, source, destination = self.doc["geometry"]["exits"][1]
        self.assertEqual([ref, source, destination], [1576, [21015, 9, 17], [21014, 14, 17]])
        self.assertEqual((gate["coincident_exit"], gate["coordinate_fields"]), (ref, source))
        self.assertNotEqual(destination, gate["source"])

    def test_reject_fabricated_entrance_and_conditional_exit(self):
        ordinary, clock = ruri.access._classic()
        edges = ordinary + ruri.access._extension() + clock
        i = next(n for n, e in enumerate(edges) if e.ref == 1576)
        edge = edges[i]
        for changed in (edge._replace(condition="clock"),
                        edge._replace(source=edge.destination, destination=edge.source)):
            edges[i] = changed
            with self.assertRaisesRegex(ValueError, "ordered floor"):
                ruri._geometry(edges)

    def test_coordinate_keys_must_be_plain_unique_and_numeric(self):
        fields = {b"warpfl": b"123", b"warpx": b"4", b"warpy": b"5"}
        raw = b"\n".join(k + b":" + fields.get(k, b"opaque") for k in ruri.gate.ARG_FIELDS)
        self.assertEqual(ruri._coordinates(raw), [123, 4, 5])
        for changed in (raw.replace(b"warpfl", b"#warpfl"), raw.replace(b"warpx", b"warpy"),
                        raw.replace(b"warpy:5", b"warpy:-5")):
            with self.assertRaises(ValueError):
                ruri._coordinates(changed)

    def test_other_template_or_moved_exit_cannot_substitute(self):
        for key, index, value in ((ruri.CREATE, 13, [[ruri.TEMPLATE[0], 0]]),
                                  ((ruri.EXIT, 26), 7, [9, 16, 9, 16])):
            npc = dict(self.npc, create_rows=[deepcopy(row) if tuple(row[:2]) == key else row
                                              for row in self.npc["create_rows"]])
            ruri.gate.indexed(npc["create_rows"])[key][index] = value
            with self.assertRaises(ValueError):
                ruri._identity(npc, self.graphics)

    def test_retained_npcwarp_targets_preserve_order_and_multiplicity(self):
        data = self.doc["relocation"]
        self.assertEqual((len(data["targets"]), data["distinct"], data["target_floor_21015"]), (9, 8, 0))
        self.assertEqual({t[0] for t in data["targets"]}, {200})
        self.assertEqual(data["targets"].count([200, 115, 1011]), 2)
        self.assertEqual(data["targets"][-1], data["source"])
        rows = ruri.gate.indexed(self.npc["create_rows"])
        for target in ([21015, 9, 17], [200, 158, 1005]):
            q = ruri._report("21")
            q["son_relocation"]["source_target_occurrences"][5] = target
            with self.assertRaisesRegex(ValueError, "numeric targets"):
                ruri._relocation(q, rows, self.blocks)


if __name__ == "__main__":
    unittest.main()
