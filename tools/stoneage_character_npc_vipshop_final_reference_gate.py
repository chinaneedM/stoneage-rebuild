"""Final bounded seven-VipShop reference eligibility audit.

Source configuration and strict original graphics do not prove original
role registration, initial collision or shop behavior. Keep all seven
unadmitted; report actual local geometry independently of role uncertainty.
"""
import argparse,json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from tools.stoneage_character_npc_vipshop_native_screen import gather
from tools.stoneage_character_npc_unified_reference import facade_from_stack,bind,attach,load_functions,stack_run,apply_expansion_admissions,NpcVisualPack
from tools.stoneage_character_npc_text_reference import load_texts
from tools.stoneage_character_npc_visual_layer import require,exact,SPAWN_BYTES,SPAWN_SHA
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_character_npc_fifth_invariant_static_position import fixed_cell
from tools.stoneage_character_npc_live_source_binding import replay_source_keys
from tools.stoneage_character_npc_world_census import read,PINS
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_shop import SHOP

def classify(valid,reserved,warp,occupants,neighbor_count,role_known):
    if not valid:return "OUTSIDE_TOPOLOGY"
    if reserved or warp or occupants:return "POSITION_CONFLICT"
    if not neighbor_count:return "NO_LOCAL_ENTRY"
    if not role_known:return "ROLE_UNVERIFIED"
    return "REFERENCE_REVIEW_ONLY"

def role_evidence(profile):
    # Absent rule and an explicit unresolved rule are different evidence.
    rule=profile.rules.get("VipShop")
    require(rule is None or rule.initial_overable is None,"unverified role must not be silently normalized")
    return "ROLE_RULE_ABSENT" if rule is None else "ROLE_RULE_UNRESOLVED"

def audit(stack,pack,a):
    source=gather(a.npc)
    spawn=exact(pack.archive.read("npc-spawn-report.json"),SPAWN_BYTES,SPAWN_SHA)
    records={(r["source_ref"],r["ordinal"]):r for r in spawn["candidates"]+spawn["held"]}
    require(len(records)==4985,"complete original source scope")
    visual={tuple(r["key"]):r for r in pack.rows}
    with TemporaryDirectory(prefix="stoneage-vipshop-final-gate-") as tmp:
        facade=facade_from_stack(stack,SimpleNamespace(npc_dir=a.npc,saves=Path(tmp)))
        bind(pack,a.npc,a.server,lambda:facade.coordinator.occupancy_registry)
        pack.texts,_=load_texts(a.npc,pack.rows,expanded=True,boards=True)
        attach(facade,pack);load_functions(facade,pack,a.npc,a.setup,a.itemset,a.activity,enemy_data=a.data)
        facade.new_game(1);reg=facade.coordinator.occupancy_registry;before=dict(reg.objects)
        require(len(before)==4312,"formal baseline")
        topo=facade.coordinator.topology;manifest=stack.npc_initial_occupancy
        joins=replay_source_keys(a.npc,a.server,manifest,read(next(iter(PINS))))
        reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5))}
        role_status=role_evidence(manifest.overability_profile)
        out=[]
        for s in source:
            k=tuple(s["key"]);r=records[k];v=visual[k];cell=tuple(s["point"]);p=MapPosition(*cell)
            require(fixed_cell(r)==cell and (v["floor"],v["x"],v["y"],v["graphic"],v["role"])==(*cell,16060,"VipShop"),"exact original visual and position")
            require(k not in pack.live_gate.additions and k not in pack.live_gate.seeds and not pack.source_present(k),"source remains quarantined")
            ids=[f["index"] for f in v["frames"]] if v.get("frames") else [v["index"]]
            require(bool(ids),"exact original visual material")
            for i in set(ids):pack.image(i)
            valid=topo.is_valid_position(p);occ=reg.query(p).objects if valid else ()
            warp=topo.active_warp_at(p) is not None if valid else False
            peers=[list(key) for key,rec in records.items() if fixed_cell(rec)==cell]
            neighbors=[]
            if valid:
                for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                    q=MapPosition(p.floor_id,p.x+dx,p.y+dy)
                    if topo.is_valid_position(q) and not reg.query(q).objects and stack.collision_router.routed_step_verdict(origin=q,destination=p).decision.allowed:
                        neighbors.append([q.x,q.y])
            if role_status=="ROLE_RULE_ABSENT":
                # Same geometry precedence as qualification, but do not
                # manufacture a missing rule or mutate the real profile.
                status=("OUTSIDE_TOPOLOGY" if not valid else
                        "RESERVED_EXISTING_REFERENCE_OR_BIRTH" if p in reserved else
                        "EXISTING_OCCUPANT" if occ else
                        "ACTIVE_WARP_CELL" if warp else "ROLE_NOT_CLOSED")
            else:
                status,obj=qualification(v,topo,reg,stack.collision_router,reserved,manifest.overability_profile)
                require(obj is None,"no original role qualification")
            seed=joins.get(k)
            out.append(dict(**s,raw_direction=r["direction"],kind=v["kind"],original_image_indices=ids,valid=valid,reserved=p in reserved,
                            active_warp=warp,occupants=[o.object_id for o in occ],same_cell_source_keys=peers,
                            local_entry_neighbors=neighbors,seed_id=seed.object_id if seed else None,
                            runtime_qualification=status,role_rule_evidence=role_status,disposition=classify(valid,p in reserved,warp,len(occ),len(neighbors),False),
                            visible=False,interactive=False))
        require(len(out)==7 and reg.objects==before,"complete read-only role gate")
    return dict(schema="stoneage.character-npc.vipshop-final-reference-gate.r1",source_rows=out,strict_visual_sources=7,role_rule_evidence=role_status,
                original_role_registration_verified=False,initial_overability_verified=False,native_trade_verified=False,
                baseline_objects=4312,registry_unchanged=True,new_runtime_admissions=0,new_interactions=0,
                quest_unlocked=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();pack=NpcVisualPack(a.pack)
    try:
        result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
            owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
            inspect_stack=lambda s:audit(apply_expansion_admissions(s,a.server/"mapwarp.txt"),pack,a))
        print(json.dumps(result["runtime_viewport"],sort_keys=True))
    finally:pack.close()
if __name__=="__main__":main()
