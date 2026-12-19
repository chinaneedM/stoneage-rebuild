"""Candidate-only two-floor extension of the existing runtime map stack.

No new legacy warp, no synthetic arrival or production bootstrap changes.
Retain recovered client event plane; independently verify exact server static
layers and use the existing server collision provider for isolated probes.
"""
from collections.abc import Mapping
from dataclasses import replace
from hashlib import sha256
import argparse
import json
from pathlib import Path
import tempfile
from tools.stoneage_map_world_missing_floor_audit import pinned
ROOT=Path(__file__).resolve().parents[1]
from tools.stoneage_map08_private_dat_batch import extract
from tools.stoneage_private_scene_source_r2 import qualify_carrier
from tools.stoneage_dat_probe import parse_dat
from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file, WorldRegionRequest
from tools.stoneage_recovered25_world_profile_adapter import Recovered25WorldProfileAdapter
from tools.stoneage_recovered25_region_payload import Recovered25RegionPayloadSource
from tools.stoneage_recovered25_server_collision_provider import Recovered25ServerCollisionProvider
from tools.stoneage_singleplayer_world import HistoricalMapDefinition, HistoricalWorldTopology, WorldMapProvenance, LATER_RECOVERED
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_versioned_world_manifest import VersionedWorldFloor, VersionedWorldSemanticCoverage
from tools.stoneage_world_content_coverage_probe import _npc_floor_counts, _encounter_floor_counts
from tools.stoneage_server_static_map import parse_ls2map

RECEIPT="research/recovered/STONEAGE-MAP-WORLD-OUTSIDE-826-FULL-CI-20261219.json"
RECEIPT_BLOB="9de120d47c4a124698b64f185aad52eb18223fc5"
FLOORS=frozenset((5580,30607))


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def extend_adapter(base, rows, *, expected_ids=FLOORS, evidence_ref=RECEIPT,
                   evidence_kind="RECOVERED25_EXACT_CLIENT_SERVER_STATIC_PAIR",
                   unresolved_client_candidates=None):
    """The candidate manifest reuses DAT provider storage, not V1 compatibility."""
    require(len(base.topology.maps)==826 and {r.floor_id for r in rows}==set(expected_ids) and len(rows)==len(expected_ids),
            "base/candidate map scope")
    require(not (set(base.topology.maps)&set(expected_ids)),"candidate overlaps base")
    if isinstance(evidence_ref, str):
        refs = {f: (evidence_ref,) for f in expected_ids}
    else:
        require(isinstance(evidence_ref, Mapping) and set(evidence_ref) == set(expected_ids),
                "per-floor evidence scope")
        refs = dict(evidence_ref)
        require(all(isinstance(v, tuple) and v and all(isinstance(s, str) and s.strip() for s in v)
                    for v in refs.values()), "per-floor evidence must contain nonempty paths")
    ext=base.runtime.base.extension
    # Explicit, candidate-local client DAT admission for an unresolved server ID.
    # Do not select a server copy or mutate the original unresolved evidence.
    overrides = {} if unresolved_client_candidates is None else dict(unresolved_client_candidates)
    overlap = set(expected_ids) & set(ext.unresolved_by_floor)
    require(set(overrides) == overlap, "unresolved server/client overlap requires explicit evidence")
    for f, hashes in overrides.items():
        require(tuple(sorted(hashes)) == tuple(sorted(ext.unresolved_by_floor[f].server_sha256s)),
                "unresolved server variant identities differ")
        require(ext.audit_report_ref in refs[f] and len(refs[f]) >= 2,
                "unresolved client candidate lacks preserved server audit")
    old=ext.stable_world
    maps=dict(old.topology.maps)
    for row in rows:
        provenance=WorldMapProvenance(content_role=LATER_RECOVERED,
            source_versions=("recovered25",),evidence_refs=refs[row.floor_id],
            payload_sha256=row.map_sha256)
        maps[row.floor_id]=HistoricalMapDefinition(floor_id=row.floor_id,width=row.width,
            height=row.height,evidence=evidence_kind,provenance=provenance)
    new_manifest=replace(old,floors=old.floors+tuple(rows),
        topology=HistoricalWorldTopology.from_provenance_maps(maps))
    new_ext=replace(ext,stable_world=new_manifest,
        unresolved_floors=tuple(r for r in ext.unresolved_floors if r.floor_id not in overrides))
    require(set(new_ext.unresolved_by_floor)==set(ext.unresolved_by_floor)-set(overrides),
            "unresolved inventory drift")
    all_maps=new_ext.materializable_map_definitions
    raw_base=base.runtime.base
    new_base=replace(raw_base,extension=new_ext,topology=HistoricalWorldTopology.from_provenance_maps(
        all_maps,legacy_warps=raw_base.topology.legacy_warps))
    runtime=replace(base.runtime,base=new_base,topology=HistoricalWorldTopology.from_provenance_maps(
        all_maps,legacy_warps=base.topology.legacy_warps))
    raw=dict(base.profile.raw)
    world=dict(raw["world"])
    world["materializable_floor_count"]=826+len(rows)
    world["full_materializable_world_closed"]=False
    world["remaining_unreachable_floor_count"]=base.profile.remaining_unreachable_floor_count+len(rows)
    raw["world"]=world
    profile=replace(base.profile,materializable_floor_count=826+len(rows),
        remaining_unreachable_floor_count=base.profile.remaining_unreachable_floor_count+len(rows),raw=raw)
    candidate=Recovered25WorldProfileAdapter(profile=profile,runtime=runtime)
    candidate._validate()
    require(candidate.topology.legacy_warps==base.topology.legacy_warps,"warp regression")
    require(all(candidate.topology.maps[k]==v for k,v in base.topology.maps.items()),"old map regression")
    return candidate


def source_rows(receipt,npc,server,setup):
    require(receipt["checks_passed"]==5 and set(receipt["exact_unique_server_static_matches"])==FLOORS,
            "receipt scope")
    q={r["floor"]:r for r in receipt["qualification"]["rows"]}
    copies={r["floor"]:r["copies"] for r in receipt["server_copies"]["rows"]}
    npc_counts,warp_counts=_npc_floor_counts(npc,set(FLOORS))
    _,enc,active=_encounter_floor_counts(server.parent,setup)
    rows=[]
    for floor in sorted(FLOORS):
        r=q[floor]
        c,=copies[floor]
        require(c["valid"] and c["dimensions_match"] and c["tile_diff_cells"]==c["object_diff_cells"]==0,
                "exact static pair scope")
        raw=(server/c["path"]).read_bytes()
        require(sha256(raw).hexdigest()==c["sha256"],"server copy SHA")
        m=parse_ls2map(raw)
        require(m.floor_id==floor and [m.width,m.height]==r["geometry"],"server embedded identity")
        # DAT hash comes from the independent pinned MAP08 source inventory.
        acquisition=json.loads(pinned(ROOT/"research/recovered/STONEAGE-MAP08-955-DAT-SOURCE-ACQUISITION-R1.json",
                          "0dc27e9528a48847f9d9b8cbfff09c9921ab7daf"))
        d=acquisition["members"][str(floor)+".dat"]
        semantic=VersionedWorldSemanticCoverage(source_version="recovered25",server_map_present=True,
            npc_create_count=npc_counts[floor],warp_functionset_create_count=warp_counts[floor],
            encounter_row_count=enc[floor],active_encounter_row_count=active[floor])
        rows.append((VersionedWorldFloor(floor_id=floor,path=str(floor)+".dat",width=m.width,height=m.height,
                      map_sha256=d["sha256"],semantic=semantic),d["bytes"],m))
    return rows


def run(bundle,npc,server,setup,mapset):
    qualify_carrier(bundle)
    receipt=json.loads(pinned(ROOT/RECEIPT,RECEIPT_BLOB))
    rows=source_rows(receipt,npc,server,setup)
    pins={r.path:(size,r.map_sha256) for r,size,_ in rows}
    originals=extract(bundle,pins)
    profile=load_runtime_bootstrap_file(ROOT/"game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json")
    base=Recovered25WorldProfileAdapter.from_repository(profile)
    candidate=extend_adapter(base,[r for r,_,_ in rows])
    with tempfile.TemporaryDirectory(prefix="stoneage-pair-candidate-") as tmp:
        root=Path(tmp)
        for name,raw in originals.items():
            (root/name).write_bytes(raw)
        provider=Recovered25RegionPayloadSource(profile=candidate.profile,adapter=candidate,
            client_dat_dir=root,server_map_root=server)
        require(provider.plan.floor_ids==frozenset(candidate.topology.maps),"payload plan drift")
        require(sha256(mapset.read_bytes()).hexdigest()=="efc0b793c901509e6387697c6b2c2a706bd7b9a2af09f1260b592566299cc7a6",
                "mapset pin")
        collision=Recovered25ServerCollisionProvider(profile=candidate.profile,adapter=candidate,
            server_map_root=server,mapset_path=mapset)
        result=[]
        for row,_,m in rows:
            w,h,t,p,e=parse_dat(root/row.path)
            require((w,h)==(m.width,m.height) and tuple(t)==m.tile_ids and tuple(p)==m.object_ids,
                    "actual pair layer mismatch")
            request=WorldRegionRequest(floor_id=row.floor_id,x1=0,y1=0,x2=w-1,y2=h-1,
                                        world_profile="recovered25")
            region=provider.materialize_region(request).payload
            require(region.tile_ids==tuple(t) and region.object_ids==tuple(p) and
                    region.event_ids==tuple(e),"runtime payload plane mismatch")
            require(row.floor_id in collision.supported_floor_ids,"server collision unavailable")
            # Select adjacent in-bounds positions only for provider queries;
            # not player movement, not a saved or reachable origin.
            allowed=blocked=0
            for y in range(min(h,12)):
                for x in range(min(w-1,12)):
                    verdict=collision.ordinary_step_verdict(origin=MapPosition(row.floor_id,x,y),
                        destination=MapPosition(row.floor_id,x+1,y))
                    if verdict.allowed: allowed+=1
                    else: blocked+=1
            result.append(dict(floor=row.floor_id,geometry=[w,h],dat_sha256=row.map_sha256,
                server_sha256=m.payload_sha256,all_three_planes_replayed=True,
                static_provider_queries=allowed+blocked,allowed=allowed,blocked=blocked,
                original_event_plane_preserved=True))
    return dict(schema="stoneage.map-world.exact-pair-extension-candidate.r1",
        base_floor_count=826,candidate_floor_count=len(candidate.topology.maps),
        production_topology_changed=False,old_maps_unchanged=True,old_warps_unchanged=True,
        actual_arrival_ids=[],private_renderer_verified=False,rows=result,raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("bundle","npc","server","setup","mapset"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.npc,a.server,a.setup,a.mapset),sort_keys=True))
