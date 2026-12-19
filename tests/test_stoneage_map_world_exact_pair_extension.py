from unittest import TestCase
from tools.stoneage_map_world_exact_pair_extension import extend_adapter, ROOT
from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file
from tools.stoneage_recovered25_world_profile_adapter import Recovered25WorldProfileAdapter
from tools.stoneage_versioned_world_manifest import VersionedWorldFloor, VersionedWorldSemanticCoverage


class ExactPairExtensionTests(TestCase):
    def test_candidate_extension_keeps_base_unchanged(self):
        base=Recovered25WorldProfileAdapter.from_repository(load_runtime_bootstrap_file(
            ROOT/"game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json"))
        sem=VersionedWorldSemanticCoverage("recovered25",True,0,0,0,0)
        rows=[VersionedWorldFloor(f,str(f)+".dat",2,2,"a"*64,sem) for f in (5580,30607)]
        extended=extend_adapter(base,rows)
        self.assertEqual(len(base.topology.maps),826)
        self.assertEqual(len(extended.topology.maps),828)
        self.assertEqual(extended.topology.legacy_warps,base.topology.legacy_warps)
        self.assertFalse(extended.topology.maps[5580].provenance.claims_early_membership)
        with self.assertRaises(ValueError):
            extend_adapter(base,rows[:1])

    def test_refuse_incomplete_or_malformed_per_floor_provenance(self):
        base = Recovered25WorldProfileAdapter.from_repository(load_runtime_bootstrap_file(
            ROOT / "game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json"))
        sem = VersionedWorldSemanticCoverage("recovered25", True, 0, 0, 0, 0)
        rows = [VersionedWorldFloor(f, f"{f}.dat", 2, 2, "a"*64, sem) for f in (5580, 30607)]
        for refs in ({5580: ("visual",)}, {5580: ("visual",), 30607: ()},
                     {5580: ("visual",), 30607: "not-a-tuple"},
                     {5580: ("visual",), 30607: ("visual",), 40: ("extra",)}):
            with self.subTest(refs=refs), self.assertRaisesRegex(ValueError, "per-floor evidence"):
                extend_adapter(base, rows, evidence_ref=refs)
