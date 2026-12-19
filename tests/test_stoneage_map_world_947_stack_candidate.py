from unittest import TestCase
from tools.stoneage_client_hitmap_core import ClientCollisionAttr,ClientCollisionProfile
from tools.stoneage_recovered25_client_collision_provider import normalize_supplements

class ScopedCandidateTests(TestCase):
    def test_scope_and_no_overwrite(self):
        a=ClientCollisionAttr(100,1,1,1,1)
        b=ClientCollisionAttr(101,2,1,1,0)
        base=ClientCollisionProfile({100:a})
        value=normalize_supplements(base,{2,3},{2:{101:b}})
        self.assertEqual(set(value),{2})
        self.assertEqual(set(base.by_map_number),{100})
        with self.assertRaises(ValueError):
            normalize_supplements(base,{2},{2:{100:a}})
        with self.assertRaises(ValueError):
            normalize_supplements(base,{2},{3:{101:b}})


class CandidateReceiptTests(TestCase):
    @classmethod
    def setUpClass(cls):
        from tools.stoneage_map_world_947_stack_candidate import load_candidate_data
        cls.selected, cls.extra, cls.hitrows = load_candidate_data()

    def test_each_region_points_to_its_own_visual_and_collision_record(self):
        from tools.stoneage_map_world_947_stack_candidate import (
            ROOT, HELD, DUAL, FOUR, RECEIPT, TWENTY, TWENTY_STACK,
            Recovered25WorldProfileAdapter, WorldRegionRequest, VersionedWorldFloor,
            VersionedWorldSemanticCoverage, extend_adapter, floor_evidence, load_runtime_bootstrap_file,
        )
        from tools.stoneage_map_world_inventory_audit import by_floor
        import json

        base = Recovered25WorldProfileAdapter.from_repository(load_runtime_bootstrap_file(
            ROOT / "game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json"))
        refs = floor_evidence(self.selected, self.hitrows)
        reports = {p: by_floor(json.loads((ROOT / p).read_bytes())["result"])
                   for p in (TWENTY, TWENTY_STACK, RECEIPT, DUAL, FOUR)}
        # Metadata-only descriptors. No raw DAT or production admission.
        sem = VersionedWorldSemanticCoverage("recovered25", False, 0, 0, 0, 0)
        rows = [VersionedWorldFloor(f, f"{f}.dat", *r["geometry"], r["source_sha256"], sem)
                for f, r in self.selected.items()]
        candidate = extend_adapter(base, rows, expected_ids=set(self.selected), evidence_ref=refs,
                                   evidence_kind="RECOVERED25_ORIGINAL_DAT_EXPLICIT_COLLISION_SOURCE_CANDIDATE")
        self.assertEqual(len(candidate.topology.maps), 947)
        self.assertEqual(len(base.topology.maps), 826)
        self.assertEqual(candidate.topology.legacy_warps, base.topology.legacy_warps)
        for f, row in self.selected.items():
            with self.subTest(floor=f):
                out = candidate.materialize_region(WorldRegionRequest(
                    floor_id=f, x1=0, y1=0, x2=0, y2=0, world_profile="recovered25"))
                a, b = out.provenance["evidence_refs"]
                self.assertEqual(out.payload.evidence_refs, (a, b))
                self.assertEqual(out.payload.map_sha256, reports[a][f]["source_sha256"])
                self.assertEqual(reports[a][f]["geometry"], row["geometry"])
                self.assertIn(f, reports[b])
                if f in self.extra:
                    self.assertEqual((a, b), (RECEIPT, FOUR if f in HELD else DUAL))
                    self.assertEqual(reports[b][f]["source_sha256"], out.payload.map_sha256)
                else:
                    self.assertEqual((a, b), (TWENTY, TWENTY_STACK))

    def test_reject_wrong_collision_partition(self):
        from tools.stoneage_map_world_947_stack_candidate import floor_evidence
        bad = self.hitrows.copy()
        bad[40] = bad.pop(815)
        with self.assertRaisesRegex(ValueError, "per-floor receipt partition"):
            floor_evidence(self.selected, bad)

    def test_five_receipt_stays_disjoint_from_existing_candidate(self):
        from tools.stoneage_map_world_947_stack_candidate import load_five, FIVE_RECEIPT
        rows, comparisons = load_five()
        self.assertEqual(set(rows), {130,703,707,999,7450})
        self.assertFalse(set(rows) & self.selected.keys())
        self.assertEqual({r["floor"]: len(r["copies"]) for r in comparisons},
                         {130:2,703:0,707:0,999:1,7450:0})
        self.assertTrue(all(r["selected_server_variant"] is None for r in comparisons))

    def test_130_unresolved_server_conflict_requires_explicit_client_admission(self):
        from tools.stoneage_map_world_947_stack_candidate import (
            ROOT, FIVE_RECEIPT, load_five, load_runtime_bootstrap_file,
            Recovered25WorldProfileAdapter, VersionedWorldFloor,
            VersionedWorldSemanticCoverage, extend_adapter, floor_evidence)
        rows, comparisons = load_five()
        base = Recovered25WorldProfileAdapter.from_repository(load_runtime_bootstrap_file(
            ROOT / "game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json"))
        ext = base.runtime.base.extension
        self.assertEqual(set(ext.unresolved_by_floor), {130})
        allrows = self.selected | rows
        refs = floor_evidence(self.selected, self.hitrows) | {f:(FIVE_RECEIPT,) for f in rows}
        refs[130] += (ext.audit_report_ref,)
        sem = VersionedWorldSemanticCoverage("recovered25", False, 0, 0, 0, 0)
        descriptors = [VersionedWorldFloor(f,f"{f}.dat",*r["geometry"],r["source_sha256"],sem)
                       for f,r in allrows.items()]
        with self.assertRaisesRegex(ValueError, "overlap requires explicit evidence"):
            extend_adapter(base, descriptors, expected_ids=set(allrows), evidence_ref=refs)
        with self.assertRaisesRegex(ValueError, "variant identities differ"):
            extend_adapter(base, descriptors, expected_ids=set(allrows), evidence_ref=refs,
                           unresolved_client_candidates={130:("a"*64,)})
        hashes = tuple(c["sha256"] for r in comparisons if r["floor"]==130 for c in r["copies"])
        candidate = extend_adapter(base, descriptors, expected_ids=set(allrows), evidence_ref=refs,
                                   unresolved_client_candidates={130:hashes})
        self.assertEqual(len(candidate.topology.maps),952)
        self.assertEqual(len(base.topology.maps),826)
        self.assertEqual(set(ext.unresolved_by_floor),{130})
        self.assertFalse(candidate.runtime.base.extension.unresolved_by_floor)
        self.assertEqual(candidate.topology.legacy_warps,base.topology.legacy_warps)
        self.assertEqual(candidate.topology.maps[130].provenance.evidence_refs,refs[130])

    def test_1000_isolated_server_extension_has_no_new_reachability(self):
        from tools.stoneage_map_world_947_stack_candidate import (
            ROOT,FIVE_RECEIPT,load_five,load_runtime_bootstrap_file,Recovered25WorldProfileAdapter,
            VersionedWorldFloor,VersionedWorldSemanticCoverage,extend_adapter,floor_evidence)
        from tools.stoneage_map_world_1000_stack_candidate import load_server_rows,extend_server_adapter
        from tools.stoneage_recovered25_region_payload import build_payload_source_plan
        base=Recovered25WorldProfileAdapter.from_repository(load_runtime_bootstrap_file(
            ROOT/"game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json"))
        five,comparisons=load_five()
        allrows=self.selected|five
        refs=floor_evidence(self.selected,self.hitrows)|{f:(FIVE_RECEIPT,) for f in five}
        refs[130]+=(base.runtime.base.extension.audit_report_ref,)
        hashes=tuple(c["sha256"] for r in comparisons if r["floor"]==130 for c in r["copies"])
        sem=VersionedWorldSemanticCoverage("recovered25",False,0,0,0,0)
        descriptors=[VersionedWorldFloor(f,f"{f}.dat",*r["geometry"],r["source_sha256"],sem)
                     for f,r in allrows.items()]
        dat=extend_adapter(base,descriptors,expected_ids=set(allrows),evidence_ref=refs,
                           unresolved_client_candidates={130:hashes})
        rows=load_server_rows()
        candidate=extend_server_adapter(dat,rows)
        self.assertEqual(len(candidate.topology.maps),1000)
        self.assertEqual(candidate.runtime.base.extension.reachable_floor_ids,dat.runtime.base.extension.reachable_floor_ids)
        self.assertEqual(candidate.topology.legacy_warps,dat.topology.legacy_warps)
        self.assertEqual(build_payload_source_plan(candidate).supplemental_ls2map_floor_ids-
                         build_payload_source_plan(dat).supplemental_ls2map_floor_ids,set(rows))
        self.assertNotIn(147,candidate.topology.maps)
        self.assertEqual(len(base.topology.maps),826)

    def test_last_residual_source_partition(self):
        from tools.stoneage_map_world_1067_stack_candidate import load_client_candidates
        from tools.stoneage_map_world_1000_stack_candidate import load_server_rows
        dat,attrs,hits=load_client_candidates()
        self.assertEqual((len(dat),len(attrs),len(hits)),(50,50,50))
        self.assertEqual(len(set().union(*(set(v) for v in attrs.values()))),2069)
        server=load_server_rows(include_mixed=True)
        self.assertEqual(len(server),65)
        self.assertEqual(len(set(server)-set(load_server_rows())),17)
        self.assertNotIn(147,server)
        self.assertFalse(set(dat)&set(server))
