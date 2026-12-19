"""Candidate-only server map extension; no fictional reachable-ingress semantics."""
from dataclasses import dataclass, replace
import json
from pathlib import Path
from types import MappingProxyType
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_inventory_audit import ci_result, require
from tools.stoneage_supplemental_world_manifest import SupplementalWorldExtension
from tools.stoneage_singleplayer_world import HistoricalMapDefinition, HistoricalWorldTopology, WorldMapProvenance, LATER_RECOVERED
from tools.stoneage_recovered25_world_profile_adapter import Recovered25WorldProfileAdapter
from tools.stoneage_recovered25_region_payload import SERVER_LS2MAP_TWO_PLANE, EVENT_PLANE_SEPARATE
from tools.stoneage_recovered25_collision_router import SERVER_PROVIDER_KIND
from tools.stoneage_server_static_map import parse_ls2map, summarize_static_collision
from tools.stoneage_local_runtime_core import WorldRegionRequest
from tools.stoneage_singleplayer_domain import MapPosition

ROOT=Path(__file__).resolve().parents[1]
SERVER_RECEIPT="research/recovered/STONEAGE-MAP-WORLD-SERVER-RESIDUAL-VISUAL-CI-20261219.json"
SERVER_BLOB="cc711d58d734ac232485ecd3fbeceba8f897ee56"
DAT_RECEIPT="research/recovered/STONEAGE-MAP-WORLD-952-STACK-CI-20261219.json"
DAT_BLOB="855c02e469a56d01e69f7c10e9c23801ee5f58ed"


def load_server_rows(*,include_mixed=False):
    receipt=json.loads(pinned(ROOT/SERVER_RECEIPT,SERVER_BLOB))
    result=receipt["result"]
    require(receipt["checks_passed"]==5 and receipt["job_id"]==155830576825,"server receipt identity")
    census={r["floor"]:r for r in ci_result("SOURCE-CENSUS")["outside_server_only"]}
    rows={r["floor"]:r for r in result["rows"]}
    require(len(rows)==65 and set(rows)==set(census)-{147} and result["selected_147_variant"] is None,
            "server candidate scope")
    good={f:r for f,r in rows.items() if not r["missing_pixels"] and r["sample_frames"]}
    require(len(good)==48 and set(good)==set(result["complete_sampled_floor_ids"]), "complete visual scope")
    for f,r in good.items():
        c,=census[f]["copies"]
        require(r["source_sha256"]==c["sha256"] and r["geometry"]==c["geometry"]
                and c["missing_mapset_entries"]==0 and len(r["sample_frames"])==2
                and r["event_plane_status"]==EVENT_PLANE_SEPARATE
                and r["source_kind"]==SERVER_LS2MAP_TWO_PLANE,"server source qualification")
    if include_mixed:
        from tools.stoneage_map_world_1067_stack_candidate import visual_rows,VISUAL
        _,mixed=visual_rows()
        require(set(mixed)==set(rows)-set(good),"mixed server scope")
        for f,v in mixed.items():
            r=rows[f];c,=census[f]["copies"]
            require(r["source_sha256"]==v["source_sha256"]==c["sha256"] and
                    r["geometry"]==v["geometry"]==c["geometry"] and
                    c["missing_mapset_entries"]==0 and v["event_plane_absent"] and
                    set(r["missing_pixels"])==set(v["late_visual_aliases"]) and
                    v["layout"]=="LS2MAP/"+r["server_path"],"mixed server evidence")
            good[f]=dict(r,evidence_refs=(SERVER_RECEIPT,VISUAL))
    return good


@dataclass(frozen=True)
class IsolatedServerFloor:
    floor_id:int
    server_paths:tuple[str,...]
    width:int
    height:int
    map_sha256:str
    local_create_count:int
    evidence_refs:tuple[str,...]=(SERVER_RECEIPT,)

    def to_map_definition(self):
        return HistoricalMapDefinition(floor_id=self.floor_id,width=self.width,height=self.height,
            evidence="RECOVERED25_ISOLATED_SERVER_ONLY_VISUAL_STATIC_CANDIDATE",
            provenance=WorldMapProvenance(content_role=LATER_RECOVERED,source_versions=("recovered25",),
                evidence_refs=self.evidence_refs,payload_sha256=self.map_sha256))


@dataclass(frozen=True)
class IsolatedServerExtension(SupplementalWorldExtension):
    """Expose additional LS2MAP payloads without claiming a reachable supplemental ingress."""
    candidate_server_floors:tuple[IsolatedServerFloor,...]=()

    def __post_init__(self):
        super().__post_init__()
        ids=[r.floor_id for r in self.candidate_server_floors]
        original=set(self.stable_world.by_floor)|{r.floor_id for r in self.resolved_floors}|set(self.unresolved_by_floor)
        require(len(ids)==len(set(ids)) and not set(ids)&original,"isolated server overlap")
        require(all(r.width>0 and r.height>0 and len(r.server_paths)==1 for r in self.candidate_server_floors),
                "isolated server descriptor")

    @property
    def resolved_by_floor(self):
        return MappingProxyType(dict(super().resolved_by_floor)|{r.floor_id:r for r in self.candidate_server_floors})

    @property
    def reachable_floor_ids(self):
        return frozenset(set(self.stable_world.by_floor)|{r.floor_id for r in self.resolved_floors}|set(self.unresolved_by_floor))

    @property
    def materializable_map_definitions(self):
        return MappingProxyType(dict(super().materializable_map_definitions)|
                                {r.floor_id:r.to_map_definition() for r in self.candidate_server_floors})


def extend_server_adapter(base, rows):
    require((len(base.topology.maps),len(rows)) in {(952,48),(952,65),(1002,65)},"server extension scope")
    total=len(base.topology.maps)+len(rows)
    ext=base.runtime.base.extension
    descriptors=tuple(IsolatedServerFloor(f,(r["server_path"],),*r["geometry"],
                      r["source_sha256"],r["local_create_count"],tuple(r.get("evidence_refs",(SERVER_RECEIPT,)))) for f,r in sorted(rows.items()))
    new_ext=IsolatedServerExtension(stable_world=ext.stable_world,resolved_floors=ext.resolved_floors,
        unresolved_floors=ext.unresolved_floors,semantic_source_version=ext.semantic_source_version,
        audit_report_ref=ext.audit_report_ref,candidate_server_floors=descriptors)
    require(new_ext.reachable_floor_ids==ext.reachable_floor_ids,"candidate reachability changed")
    maps=new_ext.materializable_map_definitions
    raw_base=base.runtime.base
    new_base=replace(raw_base,extension=new_ext,topology=HistoricalWorldTopology.from_provenance_maps(
        maps,legacy_warps=raw_base.topology.legacy_warps))
    runtime=replace(base.runtime,base=new_base,topology=HistoricalWorldTopology.from_provenance_maps(
        maps,legacy_warps=base.topology.legacy_warps))
    raw=dict(base.profile.raw);world=dict(raw["world"])
    world.update(materializable_floor_count=total,full_materializable_world_closed=False,
                 remaining_unreachable_floor_count=base.profile.remaining_unreachable_floor_count+len(rows))
    raw["world"]=world
    profile=replace(base.profile,materializable_floor_count=total,
        remaining_unreachable_floor_count=base.profile.remaining_unreachable_floor_count+len(rows),raw=raw)
    candidate=Recovered25WorldProfileAdapter(profile=profile,runtime=runtime)
    candidate._validate()
    require(candidate.topology.legacy_warps==base.topology.legacy_warps
            and all(candidate.topology.maps[f]==v for f,v in base.topology.maps.items()),"952 topology changed")
    return candidate


def verify_server_stack(stack, rows, server):
    out=[]
    for f,r in sorted(rows.items()):
        w,h=r["geometry"]
        m=parse_ls2map((server/r["server_path"]).read_bytes())
        require(m.floor_id==f and m.payload_sha256==r["source_sha256"] and (m.width,m.height)==(w,h),
                "server original identity")
        p=stack.region_provider.materialize_region(WorldRegionRequest(
            floor_id=f,x1=0,y1=0,x2=w-1,y2=h-1,world_profile="recovered25"))
        v=p.payload
        require(v.source_kind==SERVER_LS2MAP_TWO_PLANE and v.event_plane_status==EVENT_PLANE_SEPARATE
                and v.event_ids is None and v.tile_ids==m.tile_ids and v.object_ids==m.object_ids
                and p.provenance["evidence_refs"]==tuple(r.get("evidence_refs",(SERVER_RECEIPT,)))
                and v.payload_sha256==m.payload_sha256,"server payload replay")
        route=stack.collision_router.route_for_floor(f)
        chosen=stack.collision_provider.floors[f].selected_source
        require(route.provider_kind==SERVER_PROVIDER_KIND and chosen.payload_sha256==m.payload_sha256,
                "server collision route")
        summary=summarize_static_collision(m,stack.collision_provider.mapset)
        require((summary.mapset_sha256,summary.ordinary_walkable_cells,summary.flying_walkable_cells)==
                (r["mapset_sha256"],r["ordinary_walkable_cells"],r["flying_walkable_cells"]),"static point counts")
        allowed=blocked=0
        for y in range(min(h,8)):
            for x in range(min(w-1,8)):
                verdict=stack.collision_router.routed_step_verdict(
                    origin=MapPosition(f,x,y),destination=MapPosition(f,x+1,y)).decision
                if verdict.allowed:allowed+=1
                else:blocked+=1
        out.append(dict(floor=f,source_sha256=m.payload_sha256,source_kind=route.provider_kind,
                        evidence_class=route.evidence_class,full_LS2MAP_planes=True,event_plane_absent=True,
                        allowed=allowed,blocked=blocked))
    return out


def verify_prior_dat_rows(rows):
    receipt=json.loads(pinned(ROOT/DAT_RECEIPT,DAT_BLOB))
    require(receipt["checks_passed"]==7 and receipt["job_id"]==155829775540
            and receipt["result"]["candidate_count"]==952 and rows==receipt["result"]["rows"],
            "952 DAT result changed")
