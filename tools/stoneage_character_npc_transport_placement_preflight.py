"""Original fixed transport and random-region geometry on the current runtime.
No selected random spawn, transport execution, collision inference or admissions.
"""
import argparse,json
from collections import Counter,defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_visual_layer import NpcVisualPack,exact,SPAWN_BYTES,SPAWN_SHA
from tools.stoneage_character_npc_unified_reference import facade_from_stack,bind,attach,load_texts,load_functions,stack_run,apply_expansion_admissions
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_shop import SHOP

def points(rect):
    x,y,x2,y2=rect
    require(0<=x<=x2 and 0<=y<=y2,"ordered original region")
    for yy in range(y,y2+1):
        for xx in range(x,x2+1):yield xx,yy

def disposition(valid,reserved,warp,occupied,other):
    if not valid:return "OUTSIDE_TOPOLOGY"
    if reserved:return "RESERVED_REFERENCE_OR_BIRTH"
    if warp:return "ACTIVE_WARP_CELL"
    if occupied:return "EXISTING_OCCUPANT"
    if other:return "OTHER_SOURCE_AT_POINT"
    return "GEOMETRY_CLEAR_ROLE_PENDING"

def inspect(stack,pack,npc,server,setup,itemset,activity,data,spawn):
    accepted=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TRANSPORT-SOURCE-CI-20261223.json","c3c3f1e0cc7e92e23837310d0e87de7de01f4466")["result"]
    require(accepted["source_rows"]==13 and accepted["fixed_transport_rows"]==12 and accepted["random_region_rows"]==1,"exact accepted source scope")
    fixed=defaultdict(list)
    for rec in spawn["candidates"]+spawn["held"]:
        rect=rec["birth_rect"]
        if rect is not None and rect[:2]==rect[2:]:fixed[(rec["floor"],*rect[:2])].append((rec["source_ref"],rec["ordinal"]))
    with TemporaryDirectory(prefix="stoneage-transport-placement-") as tmp:
        facade=facade_from_stack(stack,SimpleNamespace(npc_dir=npc,saves=Path(tmp)))
        bind(pack,npc,server,lambda:facade.coordinator.occupancy_registry)
        pack.texts,_=load_texts(npc,pack.rows,expanded=True,boards=True)
        attach(facade,pack)
        summary=load_functions(facade,pack,npc,setup,itemset,activity,enemy_data=data)
        session=facade.new_game(1);registry=facade.coordinator.occupancy_registry
        before=dict(registry.objects);topology=facade.coordinator.topology
        require(len(before)==4271 and summary["admitted"]==1972 and summary["interactive"]==1861,"exact current unified baseline")
        joins=replay_source_keys(npc,server,stack.npc_initial_occupancy,read(next(iter(PINS))))
        reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5)),*(o.position for o in facade.initial_reference_objects)}
        warps={w.source for w in topology.legacy_warps if w.active}
        visible={tuple(v["key"]) for v in pack.rows};out=[];region=None
        for r in accepted["rows"]:
            key=tuple(r["key"]);floor=r["floor"];rect=r["birth_rect"]
            require(key not in visible,"disjoint held source")
            counts=Counter();reuse=0;other_keys=set();neighbor_count=0
            for x,y in points(rect):
                pos=MapPosition(floor,x,y);valid=topology.is_valid_position(pos)
                occupants=registry.query(pos).objects if valid else ()
                other=[k for k in fixed[(floor,x,y)] if k!=key];other_keys.update(other)
                status=disposition(valid,pos in reserved,pos in warps,bool(occupants),bool(other))
                counts[status]+=1
                if r["region_extent"]==1:
                    seed=joins.get(key)
                    if seed is not None:
                        obj=expected_object(seed)
                        reuse=int(seed.spawn_integrity_eligible and obj.position==pos and occupants==(obj,))
                    if valid:
                        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                            if min(x+dx,y+dy)<0:continue
                            q=MapPosition(floor,x+dx,y+dy)
                            if topology.is_valid_position(q) and not registry.query(q).objects and stack.collision_router.routed_step_verdict(origin=q,destination=pos).decision.allowed:neighbor_count+=1
            require(sum(counts.values())==r["region_extent"],"exact inclusive original region")
            if r["role"]=="ExChangeMan":
                require(region is None and r["region_extent"]==6216,"unique original random region")
                region=dict(key=list(key),floor=floor,birth_rect=rect,source_cells=6216,geometry_counts=dict(counts),
                            other_source_keys=[list(k) for k in sorted(other_keys)],selected_spawn=None,runtime_admitted=False)
            else:
                require(r["region_extent"]==1 and len(counts)==1,"fixed original transit geometry")
                out.append(dict(key=list(key),role=r["role"],floor=floor,point=rect[:2],graphic=r["graphic"],direction=r["direction"],
                                occupancy_status=next(iter(counts)),exact_seed_reuse_candidate=bool(reuse),
                                other_source_keys=[list(k) for k in sorted(other_keys)],qualified_neighbor_count=neighbor_count,runtime_admitted=False))
        require(len(out)==12 and region is not None and registry.objects==before,"unchanged original occupancy")
        facade.save_game("transport-preflight",session)
        require(facade.continue_game("transport-preflight")==session and facade.coordinator.occupancy_registry.objects==before,"isolated unchanged save")
    return dict(schema="stoneage.character-npc.transport-placement-preflight.r1",fixed_source_rows=12,
                occupancy_counts=dict(Counter(r["occupancy_status"] for r in out)),
                exact_seed_reuse_candidates=sum(r["exact_seed_reuse_candidate"] for r in out),rows=out,random_region=region,
                baseline_visible=1972,baseline_interactions=1861,baseline_occupancy=4271,
                new_runtime_admissions=0,native_random_generation_verified=False,native_transport_execution_verified=False,
                quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data","spawn"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();pack=NpcVisualPack(a.pack);spawn=exact(a.spawn.read_bytes(),SPAWN_BYTES,SPAWN_SHA)
    try:
        result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
            include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
            owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
            inspect_stack=lambda s:inspect(apply_expansion_admissions(s,a.server/"mapwarp.txt"),pack,a.npc,a.server,a.setup,a.itemset,a.activity,a.data,spawn))["runtime_viewport"]
        print(json.dumps(result,sort_keys=True))
    finally:pack.close()
