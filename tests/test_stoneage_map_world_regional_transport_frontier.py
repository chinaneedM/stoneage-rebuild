import json,unittest
from tools.stoneage_map_world_regional_transport_frontier import (
    census,turnaround_reference,read_pinned,pinned_json,GEOMETRY,COVERAGE,WARP,TRANSIT,
)
class RegionalTransportFrontierTest(unittest.TestCase):
    def test_roundtrip_vs_oneway(self):
        a=turnaround_reference(16,0,180)
        self.assertEqual(a["forward_point_indices"],list(range(2,17)))
        self.assertEqual(a["reverse_first_index"],15)
        self.assertTrue(a["reverse_waiting_mode"])
        self.assertFalse(turnaround_reference(9,1,180)["reverse_waiting_mode"])
        self.assertFalse(a["native_execution"])
    def test_pinned_frontier(self):
        report=census(read_pinned(GEOMETRY),json.loads(read_pinned(COVERAGE)),
                      pinned_json(WARP),pinned_json(TRANSIT))
        self.assertEqual(len(report["raw_region_floor_ids"]),79)
        self.assertEqual(len(report["warpman_external_ingress"]),13)
        reverse=[p for p in report["airplane_source_and_descendant_fixtures"] if p["reverse_endpoint_candidate"]]
        self.assertEqual(reverse[0]["first"],[5100,43,37])
        self.assertEqual(reverse[0]["last"],[6000,42,84])
        self.assertEqual(reverse[0]["fee"],1000)
        self.assertEqual(report["newly_verified_floor_ids"],[])
        self.assertTrue(all(r["quarantined"] for r in report["quarantined_custom_transman"]))

    def test_enemy_base_direction_gaps(self):
        # Raw untimed geometry is an optimistic static graph, NOT active R7.
        from collections import defaultdict, Counter
        from tools.stoneage_map_world_region_frontier import ROW, closure
        from tools.stoneage_map_world_enemy_frontier import ENEMIES, pinned, char_index
        from tools.stoneage_map_world_event40_access import catalog_join
        graph = json.loads(read_pinned(COVERAGE))["graph"]
        known = set(graph["reachable_floor_ids"])
        base = known | set(graph["unreachable_floor_ids"])
        directed, weak = defaultdict(set), defaultdict(set)
        untimed = 0
        for line in read_pinned(GEOMETRY).splitlines():
            if not line.startswith("MATERIALIZABLE_WARP|"):
                continue
            m = ROW.fullmatch(line)
            self.assertIsNotNone(m)
            a, b, timed = map(int, m.groups())
            self.assertTrue(a in base and b in base)
            if timed:
                continue
            directed[a].add(b)
            weak[a].add(b)
            weak[b].add(a)
            untimed += 1
        self.assertEqual(untimed, 2812)
        births = [closure(directed, f, base) for f in (1006, 2006, 3006, 4006)]
        self.assertTrue(all(len(s) == 234 for s in births))
        catalog = pinned(ENEMIES, "3d827b98d00c3caa6e779f34a36d28bd70945b75")
        rows = []
        for c, template, a in catalog_join(char_index(), catalog, catalog["create_refs"]):
            source, dest = c[5], a[10]
            if (c[0].startswith("my/") or a[0].startswith("my/") or a[13]
                    or a[7] != 1 or source == dest or source not in base or dest not in base):
                continue
            self.assertNotIn(source, known)
            self.assertNotIn(dest, known)
            self.assertTrue(all(source not in s for s in births))
            self.assertIn(dest, closure(weak, source, base))
            rows.append((source, dest, dest in closure(directed, source, base),
                         source in closure(directed, dest, base)))
        self.assertEqual(len(rows), 17)
        self.assertEqual(len({(s, d) for s, d, _, _ in rows}), 16)
        self.assertEqual(Counter((f, r) for _, _, f, r in rows),
                         {(True, True): 2, (False, True): 11, (False, False): 4})
        self.assertEqual([(s, d) for s, d, f, r in rows if not f and not r],
                         [(42, 41), (42, 41), (3021, 3008), (1021, 1008)])
        # Do not modify directed or produce a hypothetical active route.


    def test_expansion_ingress_inventory(self):
        # The two source censuses cover literal references, not native behavior.
        from tools.stoneage_map_world_inventory_audit import ROOT
        from tools.stoneage_map_world_missing_floor_audit import pinned
        def receipt(name, blob):
            return json.loads(pinned(ROOT / ("STONEAGE-MAP-WORLD-" + name + ".json"), blob))["result"]
        stack = receipt("1067-STACK-CI-20261219", "b3e2a2dec1ed8850aad0702137f00db72c954982")
        classic = receipt("1067-WARP-CENSUS-CI-20261220", "9a2485eb8907297a3b7cb40d4fa094b638024dff")
        transport = receipt("ALL-SOURCE-TRANSPORT-CI-20261220", "e6f659b31844d7538f91ed0b347bc29264be680b")
        graph = json.loads(read_pinned(COVERAGE))["graph"]
        reachable = set(graph["reachable_floor_ids"])
        base = reachable | set(graph["unreachable_floor_ids"])
        added = {r["floor"] for r in stack["rows"] + stack["server_only_rows"]}
        self.assertEqual(len(added), 241)
        self.assertFalse(added & base)
        self.assertEqual(len(base | added), 1067)
        edges = [(r["source"][0], r["destination"][0]) for r in classic["rows"]]
        edges += [(r["source_floor"], r["target"][0]) for r in transport["nonclassic_rows"]]
        self.assertEqual(len(edges), 107)
        self.assertTrue(all(s in base | added and d in base | added for s, d in edges))
        ingress = {d for s, d in edges if s in base and d in added}
        egress = {s for s, d in edges if s in added and d in base}
        internal = {f for s, d in edges if s in added and d in added for f in (s, d)}
        incident = ingress | egress | internal
        self.assertEqual(ingress, {40, 130, 999, 30689})
        self.assertEqual(egress, {40, 130, 830, 999, 5107, 30607, 30689})
        self.assertEqual(internal - ingress - egress, set(range(10301, 10309)))
        self.assertEqual(len(incident), 15)
        self.assertEqual(len(added - incident), 226)
        self.assertEqual({d for s, d in edges if s in reachable and d in added}, {40, 130, 999})
        self.assertEqual({s for s, d in edges if s in reachable and d == 40}, {31401, 31501})
        # No literal ingress is equivalent to no recognized reference, not
        # proof of a historically unreachable map. Never activate these rows.
