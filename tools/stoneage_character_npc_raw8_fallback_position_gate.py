"""Read-only position gate for the three original direction8 animation sources.

The complete animation display was separately proven. This audit examines
the actual unified map/occupancy baseline and retains original quarantine.
No temporary or permanent object insertion, interaction or save mutation.
"""
import argparse,json
from pathlib import Path
from collections import defaultdict,Counter
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from tools.stoneage_character_npc_unified_reference import facade_from_stack,bind,attach,load_functions,stack_run,apply_expansion_admissions,NpcVisualPack
from tools.stoneage_character_npc_visual_layer import exact,require,SPAWN_BYTES,SPAWN_SHA
from tools.stoneage_character_npc_text_reference import load_texts
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_character_npc_fifth_invariant_static_position import fixed_cell,seed_gate
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_character_npc_world_census import read,PINS
from tools.stoneage_character_npc_raw8_role_init_callback import source_rows
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_shop import SHOP

EXPECTED={("genout/500npc_m.create",19):(500,410,622,100401,"WarpMan"),
          ("genout/500npc_m.create",36):(500,225,430,100406,"WarpMan"),
          ("poru/poru02.create",9):(5533,38,41,100406,"ExChangeMan")}

def disposition(peer_count,valid,reserved,warp,occupants,seed_matches,seed_issues,local_status):
    if not valid:return "OUTSIDE_TOPOLOGY"
    if peer_count!=1:return "SOURCE_CELL_OVERLAP"
    if reserved:return "RESERVED"
    if warp:return "ACTIVE_WARP_CELL"
    if occupants:
        return "EXISTING_EXACT_SEED_REVIEW" if seed_matches else "EXISTING_OCCUPANT"
    if local_status!="QUALIFIED_TEMPORARY_ADDITION":return local_status
    if seed_issues!=["NON_OCTANT_RAW_DIRECTION"]:return "OTHER_OR_UNRESOLVED_SPAWN_GATE"
    return "ISOLATED_ANIMATED_REFERENCE_CANDIDATE"

def audit(stack,pack,a):
    originals=source_rows(a.npc)
    require({tuple(r["key"]) for r in originals}==set(EXPECTED),"exact three source identity")
    spawn=exact(pack.archive.read("npc-spawn-report.json"),SPAWN_BYTES,SPAWN_SHA)
    ix={(r["source_ref"],r["ordinal"]):r for r in spawn["candidates"]+spawn["held"]}
    require(len(ix)==4985,"complete original source scope")
    peers=defaultdict(list)
    for k,r in ix.items():
        c=fixed_cell(r)
        if c is not None:peers[c].append(k)
    manifest=stack.npc_initial_occupancy
    joins=replay_source_keys(a.npc,a.server,manifest,read(next(iter(PINS))))
    with TemporaryDirectory(prefix="stoneage-raw8-position-") as tmp:
        facade=facade_from_stack(stack,SimpleNamespace(npc_dir=a.npc,saves=Path(tmp)))
        bind(pack,a.npc,a.server,lambda:facade.coordinator.occupancy_registry)
        pack.texts,_=load_texts(a.npc,pack.rows,expanded=True,boards=True)
        attach(facade,pack)
        load_functions(facade,pack,a.npc,a.setup,a.itemset,a.activity,enemy_data=a.data)
        facade.new_game(1)
        registry=facade.coordinator.occupancy_registry;before=dict(registry.objects)
        require(len(before)==4312,"exact formal baseline")
        reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5))}
        topo=facade.coordinator.topology
        known={tuple(r["key"]) for r in pack.rows}
        out=[]
        for k,(floor,x,y,g,role) in EXPECTED.items():
            row=ix[k];p=MapPosition(floor,x,y)
            require(fixed_cell(row)==(floor,x,y) and (row["graphic"],row["direction"],row["role"])==(g,8,role),"exact original fixed row")
            require(k not in known and k not in pack.live_gate.additions,"no existing visual admission")
            valid=topo.is_valid_position(p);occupants=registry.query(p).objects if valid else ()
            warp=topo.active_warp_at(p) if valid else None
            seed=joins.get(k);seed_info=None;seed_issues=[];seed_matches=False
            if seed is not None:
                candidate=expected_object(seed);intent=manifest.projection.by_placement[seed.placement_id]
                seed_issues=list(intent.spawn_integrity_issues);seed_matches=occupants==(candidate,)
                require(intent.raw_direction==8,"exact raw direction preserved")
                flags,blockers=seed_gate(seed.spawn_integrity_eligible,candidate.position==p,seed_matches,p in reserved,warp is not None)
                seed_info=dict(placement_id=seed.placement_id,role=seed.functionset,flags=flags,blockers=blockers,
                               seed_present=registry.objects.get(candidate.object_id)==candidate,spawn_integrity_issues=seed_issues)
            v=dict(key=k,floor=floor,x=x,y=y,graphic=g,direction=8,role=role)
            local_status,obj=qualification(v,topo,registry,stack.collision_router,reserved,manifest.overability_profile)
            d=disposition(len(peers[(floor,x,y)]),valid,p in reserved,warp is not None,bool(occupants),seed_matches,seed_issues,local_status)
            require(registry.objects==before,"read-only baseline")
            out.append(dict(key=list(k),cell=[floor,x,y],graphic=g,role=role,raw_direction=8,
                source_issues=row["issues"],peer_count=len(peers[(floor,x,y)]),peer_keys=[list(z) for z in peers[(floor,x,y)]],
                map_valid=valid,reserved=p in reserved,active_warp=warp is not None,occupant_ids=[z.object_id for z in occupants],
                seed_evidence=seed_info,local_qualification=local_status,local_candidate_exists=obj is not None,disposition=d))
        return dict(schema="stoneage.character-npc.raw8-fallback-position-gate.r1",source_rows=3,rows=out,
                    dispositions=dict(Counter(r["disposition"] for r in out)),baseline_objects=len(before),
                    registry_unchanged=True,original_quarantine_retained=True,raw_direction_preserved=True,
                    new_runtime_admissions=0,new_interactions=0,native_final_direction_verified=False,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();pack=NpcVisualPack(a.pack)
    try:
        result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
            include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
            owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
            inspect_stack=lambda s:audit(apply_expansion_admissions(s,a.server/"mapwarp.txt"),pack,a))
        print(json.dumps(result["runtime_viewport"],sort_keys=True))
    finally:pack.close()
if __name__=="__main__":main()
