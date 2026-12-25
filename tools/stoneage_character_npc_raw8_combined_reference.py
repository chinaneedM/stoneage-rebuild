"""Three raw8 reference animations alongside the accepted static/random references.

Only owner-local exact source material, no new native generation or interaction.
Keep raw8 and selected direction0 separate, and retain floor500 global mismatch.
The extension is opt-in and prepared completely before publishing its objects.
"""
from dataclasses import replace
from pathlib import Path
from hashlib import sha256
from collections import defaultdict
from tools.stoneage_character_npc_raw8_fallback_complete_visual import prepare
from tools.stoneage_character_npc_raw8_floor500_local_plane_diff import difference,CLIENT_SHA,SERVER_SHA
from tools.stoneage_character_npc_raw8_floor500_isolated_animation import EXPECTED as FLOOR500
from tools.stoneage_character_npc_raw8_poru_isolated_animation import KEY as PORU_KEY,CELL as PORU_CELL
from tools.stoneage_character_npc_visual_layer import require,pixel,exact,SPAWN_BYTES,SPAWN_SHA
from tools.stoneage_character_npc_fifth_invariant_static_position import fixed_cell
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_character_npc_world_census import PINS,read
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_character_npc_animation import frame_index
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_shop import SHOP
from tools.stoneage_map_world_sixteen_stack_extension import parse_dat,WorldRegionRequest

PORU_SHA="d489aa730f215724e5ab32da7a80cab33536df8abae265186fb4cef3b50f2532"
SOURCES=tuple((k,c,g,"WarpMan") for k,c,g,_,_ in FLOOR500)+((PORU_KEY,PORU_CELL,100406,"ExChangeMan"),)

def map_witness(stack,client_map):
    p,=[p for p in Path(client_map).iterdir() if p.is_file() and p.name.casefold()=="500.dat"]
    require(sha256(p.read_bytes()).hexdigest()==CLIENT_SHA,"exact client floor500")
    w,h,t,o,e=parse_dat(p)
    require((w,h)==(800,800),"original dimensions")
    region=stack.region_provider.materialize_region(WorldRegionRequest(floor_id=500,x1=0,y1=0,x2=799,y2=799,world_profile="recovered25"))
    require(region.provenance["payload_sha256"]==SERVER_SHA,"exact server floor500")
    d=difference(w,h,t,o,region.payload.tile_ids,region.payload.object_ids,tuple(c[1:] for _,c,_,_,_ in FLOOR500))
    require(d["different_cells"]==513578 and d["object_differences"]==45,"retain global difference")
    for row,(_,_,_,dist,radius) in zip(d["local"],FLOOR500):
        require(row["nearest_difference"]["chebyshev_distance"]==dist and any(q["radius"]==radius and q["different_cells"]==0 for q in row["windows"]),"exact local source context")
    poru=stack.region_provider.materialize_region(WorldRegionRequest(floor_id=5533,x1=38,y1=41,x2=38,y2=41,world_profile="recovered25"))
    require(poru.provenance["payload_sha256"]==PORU_SHA,"exact original Poru DAT")

def attach_raw8(facade,pack,npc,server,client_map,materials):
    prior,sources,pngs,meta=materials
    require({tuple(r["key"]) for r in sources}=={k for k,_,_,_ in SOURCES},"exact source material scope")
    stack=facade.coordinator.stack;topo=facade.coordinator.topology;manifest=stack.npc_initial_occupancy
    map_witness(stack,client_map)
    spawn=exact(pack.archive.read("npc-spawn-report.json"),SPAWN_BYTES,SPAWN_SHA)
    ix={(r["source_ref"],r["ordinal"]):r for r in spawn["candidates"]+spawn["held"]}
    require(len(ix)==4985,"exact source scope")
    peers=defaultdict(list)
    for k,r in ix.items():
        c=fixed_cell(r)
        if c is not None:peers[c].append(k)
    joins=replay_source_keys(npc,server,manifest,read(next(iter(PINS))))
    initial=tuple(facade.initial_reference_objects);gate=pack.live_gate
    reg=RuntimeDynamicOccupancyRegistry();manifest.populate_registry(reg)
    for o in initial:
        require(o.object_id not in reg.objects,"baseline identity");reg.upsert(o)
    require(len(reg.objects) in (4312,4313,4314,4315),"exact permitted combined baseline")
    reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5))}
    known={tuple(r["key"]) for r in pack.rows};images=dict(pack.images);extra=dict(getattr(pack,"private_extra_images",{}))
    rows=[];objects={}
    for key,cell,graphic,role in SOURCES:
        s=ix[key];p=MapPosition(*cell)
        require(fixed_cell(s)==cell and peers[cell]==[key] and (s["graphic"],s["direction"],s["role"])==(graphic,8,role),"exact original position")
        require(key not in known and key not in gate.seeds and key not in gate.additions and key not in gate.shared_appearances and all(key not in getattr(pack,n,{}) for n in ("texts","shops","exchanges","warps","services","enemies")),"disjoint noninteractive source")
        if key==PORU_KEY:
            seed=joins[key];intent=manifest.projection.by_placement[seed.placement_id]
            require(seed.placement_id==3771 and not seed.spawn_integrity_eligible and intent.raw_direction==8 and list(intent.spawn_integrity_issues)==["NON_OCTANT_RAW_DIRECTION"] and expected_object(seed).object_id not in reg.objects,"native seed quarantine")
        else:
            require(key not in joins and s["issues"]==["DIRECTION_UNRESOLVED"] and s["respawn_time"]==0,"old seed exclusion and explicit source delay")
        group,=[g for g in prior["rows"] if g["graphic"]==graphic]
        frames=[]
        for r in group["frames"]:
            bmp=r["bitmap"];idx=r["adrn_indices"][0];m=meta[bmp];im=pixel(pngs[bmp],m)
            if str(idx) in pack.images:require(pack.image(idx).tobytes()==im.tobytes(),"existing image unchanged")
            elif idx in extra:require(extra[idx].tobytes()==im.tobytes(),"same new image")
            else:images[str(idx)]=m;extra[idx]=im
            x,y=m["offset"];dx,dy=r["frame_offset"];frames.append(dict(index=idx,composed_offset=[x+dx,y+dy]))
        v=dict(key=key,floor=p.floor_id,x=p.x,y=p.y,graphic=graphic,direction=8,selected_direction=0,role=role,kind="SPR_NUMERIC_ACTION_0",index=frames[0]["index"],offset=frames[0]["composed_offset"],duration_raw=group["duration_raw"],frames=frames)
        status,obj=qualification(v,topo,reg,stack.collision_router,reserved,manifest.overability_profile)
        require(status=="QUALIFIED_TEMPORARY_ADDITION" and obj is not None and obj.object_id not in reg.objects,"exact local reference gate")
        obj=replace(obj,provenance="RECOVERED25_RAW8_REFERENCE_NOT_NATIVE_GENERATION")
        reg.upsert(obj);objects[key]=obj;rows.append(v)
    require(len(objects)==3 and len(rows)==3,"exact three new references")
    pack.images=images;pack.private_extra_images=extra;pack.rows=[*pack.rows,*rows]
    for row in rows:pack.by_floor[row["floor"]].append(row)
    gate.additions={**gate.additions,**objects};facade.initial_reference_objects=(*initial,*objects.values())
    return objects

def smoke_raw8(facade,pack,canvas,size,npc,server,client_map,materials,static_assets,random_assets):
    from tools.stoneage_character_npc_random_region_stable_reference import attach_reference
    from tools.stoneage_character_npc_static_direction_reference import attach_static
    initial=facade.initial_reference_objects;old_rows=pack.rows;old_images=pack.images;extra=getattr(pack,"private_extra_images",{})
    gate=pack.live_gate;adds=gate.additions;shared_before=gate.shared_appearances;floors={k:list(v) for k,v in pack.by_floor.items()}
    before=dict(facade.coordinator.occupancy_registry.objects)
    require(len(before)==4312 and len(old_rows)>=2017,"formal baseline")
    count=wraps=negatives=saves=other_draws=shared_draws=shared_removed=0
    try:
        random_obj=attach_reference(facade,pack,npc,*random_assets)
        static_objects=attach_static(facade,pack,npc,server,*static_assets)
        objects=attach_raw8(facade,pack,npc,server,client_map,materials)
        from tools.stoneage_character_npc_residual_shared_combined_reference import attach_residual_shared
        shared=attach_residual_shared(facade,pack,npc,server)
        require(len(pack.rows)==len(old_rows)+14,"exact combined visual extension")
        for ordinal in range(1,5):
            session=facade.new_game(ordinal);reg=facade.coordinator.occupancy_registry
            require(len(reg.objects)==4318 and all(reg.objects.get(k)==v for k,v in before.items()),"preserved baseline plus six optional entities")
            for key,obj in objects.items():
                p=obj.position;rect=(p.x,p.y,p.x,p.y)
                require(reg.query(p).objects==(obj,),"exact reference occupancy")
                canvas.delete("all");require(pack.draw(canvas,p,rect,size)==[key],"actual raw8 map reference")
                item,=canvas.find_withtag("npc_original_animation_preview")
                require(set(canvas.gettags(item))=={"npc_original_visual_reference","npc_original_animation_preview"},"noninteractive animation")
                row,=[r for r in pack.by_floor[p.floor_id] if tuple(r["key"])==key]
                require(row["direction"]==8 and row["selected_direction"]==0,"direction distinction")
                for i,fr in enumerate(row["frames"]):
                    elapsed=(i*row["duration_raw"]+25)//26
                    require(frame_index(row["duration_raw"],26,elapsed)==i and pack.advance_animation(canvas,elapsed)==[],"ordered actual frame")
                    x,y=fr["composed_offset"];require(canvas.coords(item)==[size[0]//2+x,size[1]//2+y] and canvas.itemcget(item,"image")==str(pack.animation_photos[fr["index"]]),"frame source and offset")
                    count+=1
                pack.advance_animation(canvas,row["duration_raw"]);require(canvas.itemcget(item,"image")==str(pack.animation_photos[row["frames"][0]["index"]]),"cycle wrap");wraps+=1
                reg.remove(obj.object_id)
                require(pack.advance_animation(canvas,0)==[key] and not pack.draw(canvas,p,rect,size),"removed source rejects animation and redraw");negatives+=2
                reg.upsert(obj)
            for obj in (*static_objects.values(),random_obj):
                p=obj.position;canvas.delete("all")
                require(len(pack.draw(canvas,p,(p.x,p.y,p.x,p.y),size))==1,"existing optional reference retained")
                other_draws+=1
            for key,(p,occupants) in shared.items():
                rect=(p.x,p.y,p.x,p.y);canvas.delete("all")
                require(pack.draw(canvas,p,rect,size)==[key],"actual residual shared draw")
                item,=canvas.find_withtag("npc_original_visual_reference")
                require(set(canvas.gettags(item))<={"npc_original_visual_reference","npc_original_animation_preview"},"noninteractive shared appearance");shared_draws+=1
                for obj in occupants:
                    reg.remove(obj.object_id)
                    try:
                        canvas.delete("all")
                        require(not pack.source_present(key) and not pack.draw(canvas,p,rect,size),"removed source rejects shared visual");shared_removed+=1
                    finally:reg.upsert(obj)
            k="npc-raw8-combined-fixture-"+str(ordinal);facade.save_game(k,session);revision=facade.save_revision(k)
            require(facade.continue_game(k)==session and facade.save_revision(k)==revision,"same save state")
            require(all(facade.coordinator.occupancy_registry.query(o.position).objects==(o,) for o in objects.values()),"reference state restored");saves+=1
        require((count,wraps,negatives,saves,other_draws,shared_draws,shared_removed)==(312,12,24,4,24,20,40),"complete combined acceptance")
        return dict(schema="stoneage.character-npc.raw8-combined-reference.r1",added_raw8_visuals=3,combined_reference_visuals=2031,added_residual_shared_visuals=5,represented_residual_source_configs=10,actual_residual_shared_draws=shared_draws,actual_residual_shared_removed_rejections=shared_removed,
            actual_map_animation_frames=count,actual_preview_wraps=wraps,actual_removal_checks=negatives,actual_birth_save_round_trips=saves,
            existing_optional_reference_draws=other_draws,combined_reference_entities=4318,raw_direction_preserved=True,
            global_floor500_equivalence=False,new_interactions=0,quest_unlocked=False,combat_enabled=False)
    finally:
        facade.initial_reference_objects=initial;pack.rows=old_rows;pack.images=old_images;pack.private_extra_images=extra
        gate.additions=adds;gate.shared_appearances=shared_before;pack.by_floor.clear();pack.by_floor.update(floors)
        reg=facade.coordinator.occupancy_registry
        for k in set(reg.objects)-set(before):reg.remove(k)
        require(reg.objects==before,"restore formal baseline");canvas.delete("all")
