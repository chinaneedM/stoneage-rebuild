"""Directed fee cut tests keep unrealized services separate from item grants."""
from copy import deepcopy
import json
import unittest

from tools import stoneage_quest_request_sink_gate as gate


class SinkGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = gate.source_scope()
        cls.rows = gate.indexed(gate.read(gate.NPC)["create_rows"])

    def test_relaxed_one_unit_path_needs_other_flags(self):
        self.assertEqual(json.loads(json.dumps(self.doc)), self.doc)
        graph = self.doc["graph"]
        self.assertEqual(graph["mask_targets"], [110, 31301, 31401, 31501])
        first, second = graph["legs"]
        self.assertEqual((first["start"], first["goal"], second["goal"]), (5106, 20309, 30016))
        self.assertEqual(second["start"], first["goal"])
        self.assertEqual(first["relaxed"]["lower_bound"], 1)
        self.assertEqual(first["relaxed"]["single_service_targets"], [110, 31401, 31501])
        for key in ("fixed_64", "fixed_65"):
            self.assertEqual(first[key]["lower_bound"], 300)
            self.assertEqual(first[key]["passing_masks"], list(range(4, 16)))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_level_boundary_and_isolated_same_floor_service(self):
        graph = self.doc["graph"]
        second = graph["legs"][1]
        self.assertEqual(second["fixed_64"]["passing_masks"], [])
        self.assertIsNone(second["fixed_64"]["lower_bound"])
        self.assertEqual(second["fixed_65"]["passing_masks"], [m for m in range(16) if m & 2])
        self.assertEqual(second["fixed_65"]["lower_bound"], 300)
        self.assertEqual(graph["required_alternative_sources"], [30502, 30503])
        local, *gates = self.doc["special"]
        self.assertEqual((local["source"], local["target"]), ([20301, 200, 39], [20301, 200, 41]))
        self.assertEqual(local["required_now_or_end"], [40])
        self.assertTrue(all(r["level_gt"] == 64 and r["required_end"] == [4] and r["money"] == -1 for r in gates))

    def test_service_amount_or_new_zero_cost_shortcut_invalidates_bounds(self):
        doc = gate._load(gate.access.WARP, gate.access.WARP_PIN)
        links = gate.funding._services(doc)
        shortcut = gate.access.Edge(1, (5106,), (20309,), None)
        with self.assertRaisesRegex(ValueError, "without a positive"):
            gate._matrix([shortcut], links, gate.LEGS[0])
        changed = [e._replace(condition=0) if e.condition == 1 else e for e in links]
        with self.assertRaisesRegex(ValueError, "positive service"):
            gate._matrix([], changed, gate.LEGS[0])
        segment = next(r for r in doc["source_control_segments"] if r["script_path"] in gate.HIGH)
        segment["source_misc_numeric_fields"]["MONEY"] = 0
        with self.assertRaisesRegex(ValueError, "special service"):
            gate._special(doc, self.rows)

    def test_unique_numeric_grants_do_not_make_the_flag_exclusive(self):
        refs = self.doc["references"]
        self.assertEqual(refs["explicit_grants"], [[2706, gate.SEEK, 1, "GetItem"], [2707, gate.HAND, 0, "GetItem"]])
        self.assertEqual(refs["flag_40_setters"], [[gate.HAND, 0], [gate.ALT, 0]])
        self.assertEqual(refs["alternate_min_level"], 140)
        self.assertEqual(refs["unparsed_grants"], [["quiz/equiz_03", 0, "GetRandItem"]])
        self.assertEqual(len(refs["npcwarp_targets"]), 4)
        self.assertEqual({p[0] for p in refs["npcwarp_targets"]}, {20309})

    def test_reject_changed_grant_or_npcwarp(self):
        blocks = gate.frozen_catalogue()["source_event_blocks"]
        q = gate._report("18")
        row = next(i for i, b in enumerate(blocks) if b["script_path"] == gate.SEEK
                   and b["script_block_ordinal"] == 1)
        altered = blocks.copy()
        altered[row] = deepcopy(blocks[row])
        altered[row]["item_numeric_refs"]["GetItem"] = [2707]
        with self.assertRaisesRegex(ValueError, "material"):
            gate._references(altered, q, self.rows)
        npc = next(x for x in q["repeated_NpcWarp_lists"] if x["script"] == gate.SEEK)
        npc["one_verified_repeated_candidate_list"][0][0] = 30016
        with self.assertRaisesRegex(ValueError, "relocation"):
            gate._references(blocks, q, self.rows)

    def test_stock_inclusive_ranges(self):
        self.assertEqual(self.doc["inventory"], {"lists": 224, "occurrences": 2385, "hits": 0})
        doc = gate._load(gate.stock.REPORT.name, gate.STOCK)
        values = next(r["tokens"] for r in doc["ordered_argument_tokens"].values()
                      if len(r["tokens"]) >= 2 and all(type(t) is int for t in r["tokens"][:2]))
        values[:2] = [[2705, 2706]]
        with self.assertRaisesRegex(ValueError, "stock"):
            gate._inventory(doc)


if __name__ == "__main__":
    unittest.main()
