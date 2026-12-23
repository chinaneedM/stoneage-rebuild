"""Ten exact positional holds: existing entity reuse and read-only diagnostics.

Two legacy village references can be checked without creating any entity.
All other position holds remain isolated. No production changes.
"""
from collections import Counter
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,require,PINS,read,indexed
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_village_npc_reference import load_village_npc_references,load_village_npc_occupancy
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_character_npc_text_reference import choose_text,reference_tag

PIN="858984adefb2f066a4adb958f1c6dfd89cb89df5"
REASONS={"EXISTING_CELL_OVERLAP":4,"RESERVED_EXISTING_REFERENCE_OR_BIRTH":2,
         "NO_QUALIFIED_NEIGHBOR_ENTRY":2,"ACTIVE_WARP_CELL":2}

def village_matches(row,text,reference,obj):
    p=reference.position
    return (row["floor"],row["x"],row["y"])==(p.floor_id,p.x,p.y) and row["graphic"]==reference.graphic_id==16207 and row["role"]=="TownPeople" and text["name"]==reference.name and text["options"]==(reference.dialogue,) and obj.object_id==reference.object_id and obj.position==p and obj.overable

def smoke(facade,pack,stack,npc,server,canvas):
    receipt=pinned(ROOT/"STONEAGE-CHARACTER-NPC-FIXED-GAP-CI-20261223.json",PIN)
    require(receipt["run_id"]==51282385859 and receipt["job_id"]==158412972584,"position gap receipt")
    gaps=[x for x in receipt["result"]["rows"] if x["reason"] in REASONS]
    require(Counter(x["reason"] for x in gaps)==REASONS,"exact positional hold scope")
    manifest=stack.npc_initial_occupancy
    joins=replay_source_keys(npc,server,manifest,read(next(iter(PINS))))
    visuals={tuple(x["key"]):x for x in pack.rows}
    refs=load_village_npc_references(npc)
    legacy={x.position:(x,o) for x,o in zip(refs,load_village_npc_occupancy(npc,refs,manifest.overability_profile),strict=True)}
    registry=facade.coordinator.occupancy_registry
    before=dict(registry.objects);gate=pack.live_gate;old=dict(gate.additions)
    topology=facade.coordinator.topology;router=stack.collision_router
    out=[];reused=0
    try:
        for gap in gaps:
            key=tuple(gap["key"]);row=visuals[key];reason=gap["reason"]
            p=MapPosition(gap["floor"],*gap["point"])
            require((row["floor"],row["x"],row["y"])==(p.floor_id,p.x,p.y) and row["role"]==gap["role"] and row["graphic"]==gap["graphic"] and not pack.source_present(key),"exact held visual identity")
            occupants=registry.query(p).objects
            entry=dict(key=list(key),floor=p.floor_id,point=[p.x,p.y],reason=reason,
                       occupants=[dict(object_id=o.object_id,overable=o.overable) for o in occupants],
                       reused_existing=False)
            if reason=="EXISTING_CELL_OVERLAP":
                seed=joins[key];obj=expected_object(seed)
                require(obj in occupants and len(occupants)>1,"original seed overlap evidence")
                entry["exact_existing_seed"]=obj.object_id
            elif reason=="ACTIVE_WARP_CELL":
                warps=[w for w in topology.legacy_warps if w.source==p and w.active]
                require(bool(warps),"active warp evidence")
                entry["active_warp_count"]=len(warps)
            elif reason=="NO_QUALIFIED_NEIGHBOR_ENTRY":
                neighbors=[]
                for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                    if min(p.x+dx,p.y+dy)<0:continue
                    q=MapPosition(p.floor_id,p.x+dx,p.y+dy)
                    valid=topology.is_valid_position(q)
                    occupied=bool(registry.query(q).objects) if valid else False
                    incoming=router.routed_step_verdict(origin=q,destination=p).decision.allowed if valid else False
                    outgoing=router.routed_step_verdict(origin=p,destination=q).decision.allowed if valid else False
                    neighbors.append(dict(point=[q.x,q.y],valid=valid,occupied=occupied,incoming=incoming,outgoing=outgoing))
                require(not any(n["valid"] and not n["occupied"] and n["incoming"] for n in neighbors),"held neighbor now available")
                entry["neighbors"]=neighbors
            else:
                ref,obj=legacy[p]
                require(key in (("genout/1000npc_m.create",19),("genout/1000npc_m.create",20)) and occupants==(obj,) and key in pack.texts and village_matches(row,pack.texts[key],ref,obj),"exact village reuse witness")
                gate.additions={**old,key:obj}
                require(pack.source_present(key),"existing source reuse")
                canvas.delete("all")
                require(pack.draw(canvas,p,(p.x,p.y,p.x,p.y),(960,640))==[key] and len(canvas.find_withtag(reference_tag(key)))==1,"same-carrier village image and text tag")
                require(choose_text(pack.texts[key])==ref.dialogue,"exact existing dialogue")
                registry.remove(obj.object_id)
                try:require(not pack.source_present(key),"removed reused entity rejected")
                finally:registry.upsert(obj)
                gate.additions=dict(old)
                entry["reused_existing"]=True;reused+=1
            out.append(entry)
    finally:
        gate.additions=old
        require(registry.objects==before,"position probe mutated existing registry")
    require(reused==2 and len(out)==10,"two exact existing village reference fixtures")
    return dict(schema="stoneage.character-npc.position-gap.r1",rows=out,
                original_position_holds=10,existing_village_reuse_fixtures=reused,
                remaining_nonvillage_holds=8,new_entities_created=0,production_admissions=0,
                native_callbacks_enabled=False,quest_unlocked=False,raw_assets_published=False)
