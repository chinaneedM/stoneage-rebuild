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


    def test_residual_observation_index(self):
        from collections import Counter
        from tools.stoneage_map_world_inventory_audit import ROOT
        from tools.stoneage_map_world_missing_floor_audit import pinned
        index = json.loads((ROOT / "STONEAGE-MAP-WORLD-RESIDUAL-226-OBSERVATION-INDEX-20261220.json").read_bytes())
        names = ["STONEAGE-MAP-WORLD-1067-STACK-CI-20261219.json","STONEAGE-MAP-WORLD-1067-WARP-CENSUS-CI-20261220.json","STONEAGE-MAP-WORLD-ALL-SOURCE-TRANSPORT-CI-20261220.json","STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json","STONEAGE-2003-MAP-TIMELINE-R1.txt","STONEAGE-TW85-MIXED25-MAP-PLANE-DIFF-R1.json"]
        pins = ["b3e2a2dec1ed8850aad0702137f00db72c954982","9a2485eb8907297a3b7cb40d4fa094b638024dff","e6f659b31844d7538f91ed0b347bc29264be680b","a088b61a3212f7049e7793f587123ffb29bebad7","50a86ac87a193b683b1455f0e3ec8b74b82bdb96","5c5d10456d1ec55bf7a1bc2a5d3969fffd338f00"]
        self.assertEqual(index["pinned_sources"],dict(zip(names,pins)))
        raw = [pinned(ROOT / name, pin) for name,pin in zip(names,pins)]
        stack,classic,transport = (json.loads(v)["result"] for v in raw[:3])
        chars = json.loads(raw[3])["create_rows"]
        changes = {}
        for line in raw[4].decode().splitlines():
            if line.startswith("MAP_TIMELINE|"):
                fields = dict(s.split("=",1) for s in line.split("|")[1:])
                changes[int(fields["id"])] = fields["lineage"]
        tw = {int(r["path"].split("/")[-1].split(".")[0]):r["whole_file_equal"]
              for r in json.loads(raw[5])["compared_files"]}
        incident = {f for r in classic["rows"] for f in (r["source"][0],r["destination"][0])}
        incident.update(f for r in transport["nonclassic_rows"] for f in (r["source_floor"],r["target"][0]))
        rows = []
        for r in sorted(stack["rows"] + stack["server_only_rows"], key=lambda r:r["floor"]):
            f = r["floor"]
            if f in incident:
                continue
            rows.append(dict(floor=f, source_kind=r["source_kind"], evidence_class=r["evidence_class"],
                             create_refs=[[c[0],c[1],c[11]] for c in chars if c[5]==f],
                             timeline_explicit_lineage=changes.get(f),tw85_exact_client_bytes=tw.get(f)))
        self.assertEqual(index["rows"],rows)
        self.assertEqual(len(rows),226)
        self.assertEqual(Counter(r["source_kind"] for r in rows),
                         {"RECOVERED25_CLIENT_HITMAP_RECONSTRUCTION":170,"RECOVERED25_SERVER_COLLISION":56})
        self.assertEqual(Counter(r["evidence_class"] for r in rows),
                         {"CROSS_VERSION_ATTR_RECONSTRUCTION_CANDIDATE_NOT_NATIVE25":151,
                          "LATER_RECOVERED_PLUS_PINNED_DESCENDANT_STABLE_ALGORITHM":19,
                          "LATER_RECOVERED_SERVER_PAYLOAD_AND_MAPSET":56})
        self.assertEqual({r["floor"] for r in rows if r["create_refs"]},{9003})
        self.assertEqual(len(next(r["create_refs"] for r in rows if r["floor"]==9003)),8)
        self.assertTrue(all(c[0].startswith("my/") for r in rows for c in r["create_refs"]))
        self.assertEqual(Counter(r["timeline_explicit_lineage"] for r in rows),
                         {"DEC_ONLY_DIVERGENCE":54,None:172})
        self.assertEqual([(r["floor"],r["tw85_exact_client_bytes"]) for r in rows
                          if r["tw85_exact_client_bytes"] is not None],[(7400,False)])
        self.assertEqual(index["new_active_edges"],0)
        self.assertEqual(index["actual_arrivals"],[])
