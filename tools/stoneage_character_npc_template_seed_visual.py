"""Isolated render-only reuse of exact original template seeds.

Preserve all existing entities, positions, flags and provenance; no new
occupancy, names, registered interaction, native behavior or user saves.
"""
import json,struct
from collections import Counter
from hashlib import sha256
from pathlib import Path
from dataclasses import replace
from tools.stoneage_character_npc_world_census import require
from tools.stoneage_character_npc_visual_layer import exact,pixel
from tools.stoneage_character_npc_generation_reuse_candidate import visual_row
from tools.stoneage_item06_mixed25_item_pixels import ASSETS,source_pin,render_bitmap
from tools.stoneage_tw10_palette import initial_rgb
from tools.stoneage_character_npc_live_source_binding import expected_object
from tools.stoneage_singleplayer_domain import MapPosition

PLACEMENT_BYTES=76116
PLACEMENT_SHA="2310f2dc0180a7abb4b3e3196f83d9ad942998422deb9b953908c86d0c10fb33"

def digest(raw):return sha256(raw).hexdigest()

def private_images(report,old,adrn,real,palette):
    for p,name in ((adrn,"adrn_15.bin"),(real,"real_15.bin"),(palette,"Palet_1.sap")):
        source_pin(Path(p),ASSETS[name])
    a=Path(adrn).read_bytes();rgb=initial_rgb(Path(palette).read_bytes())
    new={}
    with Path(real).open("rb") as f:
        for key,row in report["images"].items():
            if key in old:
                require(row==old[key],"existing material unchanged")
                continue
            i=int(key);rec=a[80*i:80*(i+1)]
            require(len(rec)==80 and digest(rec)==row["adrn_sha256"],"exact ADRN record")
            bmp,start,n,x,y,w,h=struct.unpack_from("<IIIiiii",rec)
            require(bmp==row["bitmap"] and [x,y]==row["offset"] and [w,h]==row["size"] and
                    16<=n<=1000000 and start+n<=ASSETS["real_15.bin"][0],"original record extent")
            f.seek(start);rd=f.read(n)
            require(len(rd)==n and digest(rd)==row["rd_sha256"],"exact original RD")
            status,_,indices,png=render_bitmap(rd,w,h,rgb)
            require(status=="strict" and digest(indices)==row["indices_sha256"],"strict original indices")
            new[key]=pixel(png,row)
    require(len(new)==287,"exact additional private material scope")
    return new


def candidate_status(row):
    if not row["exact_seed_reuse_candidate"]:return "NO_EXACT_SEED"
    if row["occupancy_status"]!="EXISTING_OCCUPANT" or row["occupant_count"]!=1:return "SEED_OCCUPANCY_HELD"
    if row["active_warp"] or row["other_source_keys"]:return "SOURCE_CELL_CONFLICT"
    if row["direct_callback_keys"]:return "DIRECT_CALLBACK_HELD"
    return "EXACT_SEED_VISUAL_CANDIDATE"

def smoke(facade,pack,report,placement,joins,adrn,real,palette):
    import tkinter as tk
    expected=exact(Path(placement).read_bytes(),PLACEMENT_BYTES,PLACEMENT_SHA)
    require(expected["source_rows"]==116 and expected["exact_seed_reuse_candidates"]==86 and
            expected["baseline_occupancy"]==4271 and expected["baseline_visible"]==1886,"accepted current placement receipt")
    rows={tuple(r["key"]):r for r in expected["rows"]}
    require(len(rows)==116 and set(rows)=={tuple(r["key"]) for r in report["rows"]},"exact graphic/placement source membership")
    registry=facade.coordinator.occupancy_registry;before=dict(registry.objects)
    require(len(before)==4271 and len(pack.images)==1427,"exact current unified baseline")
    old_gate=dict(pack.live_gate.additions);old_images=pack.images;old_floors={k:list(v) for k,v in pack.by_floor.items()};old_method=pack.image
    pairs={(r["graphic"],r["direction"]):r for r in report["pairs"]}
    require(len(pairs)==52,"exact template pair scope")
    pixels=private_images(report,old_images,adrn,real,palette)
    images={**old_images,**report["images"]}
    require(len(images)==1714,"exact additive image scope")
    prior_keys={tuple(v["key"]) for v in pack.rows}
    occupied_ids={o.object_id for o in pack.live_gate.additions.values()}|{s.object_id for s in pack.live_gate.seeds.values()}
    prepared={};objects={};results=[]
    for raw in report["rows"]:
        key=tuple(raw["key"]);row=rows[key];status=candidate_status(row)
        require(key not in prior_keys and row["block_sha256"]==raw["block_sha256"] and
                (row["floor"],row["graphic"],row["direction"],row["point"]*2)==
                (raw["floor"],raw["graphic"],raw["direction"],raw["birth_rect"]),"exact source geometry")
        if status=="EXACT_SEED_VISUAL_CANDIDATE":
            seed=joins[key];obj=expected_object(seed);pos=MapPosition(row["floor"],*row["point"])
            require(seed.spawn_integrity_eligible and obj.position==pos and registry.query(pos).objects==(obj,)
                    and obj.object_id not in occupied_ids,"exact unique unrendered seed identity")
            require(before.get(obj.object_id)==obj,"preserve existing original collision flag")
            occupied_ids.add(obj.object_id)
            v=visual_row(dict(row,graphic_status="PAIR_REUSABLE_STRICT",role=row["template_token"]),
                         pairs[(row["graphic"],row["direction"])],images)
            prepared[key]=v;objects[key]=obj
        results.append(dict(key=list(key),template_token=row["template_token"],name_status=row["name_status"],status=status))
    require(len(prepared)==len(objects) and 0<len(prepared)<=86,"exact seed candidate scope")
    root=tk.Tk();root.withdraw();canvas=tk.Canvas(root,width=960,height=640);canvas.pack()
    drawn=removed=changed=0
    try:
        pack.live_gate.additions={**old_gate,**objects}
        pack.images=images
        pack.image=lambda i:pixels[str(i)] if str(i) in pixels else old_method(i)
        for v in prepared.values():pack.by_floor[v["floor"]].append(v)
        for key,v in prepared.items():
            obj=objects[key];pos=obj.position;rect=(pos.x,pos.y,pos.x,pos.y)
            canvas.delete("all")
            require(pack.draw(canvas,pos,rect,(960,640))==[key],"actual original seed visual")
            items=canvas.find_withtag("npc_original_visual_reference")
            require(len(items)==1 and set(canvas.gettags(items[0]))<={"npc_original_visual_reference","npc_original_animation_preview"},"no fabricated interaction tag")
            drawn+=1
            registry.remove(obj.object_id)
            try:
                require(not pack.source_present(key),"missing original seed rejected")
                canvas.delete("all")
                require(not pack.draw(canvas,pos,rect,(960,640)),"removed original seed not rendered")
                removed+=1
                registry.upsert(replace(obj,overable=not obj.overable))
                require(not pack.source_present(key),"changed collision identity rejected")
                canvas.delete("all")
                require(not pack.draw(canvas,pos,rect,(960,640)),"changed original seed not rendered")
                changed+=1
            finally:registry.upsert(obj)
    finally:
        root.destroy()
        pack.live_gate.additions=old_gate
        pack.images=old_images
        pack.by_floor.clear();pack.by_floor.update(old_floors)
        if "image" in pack.__dict__:del pack.image
        require(registry.objects==before,"unchanged baseline registry")
    require(drawn==removed==changed==len(prepared),"exact actual seed visual checks")
    return dict(schema="stoneage.character-npc.template-seed-visual.r1",source_rows=116,
                candidate_visuals=drawn,removed_source_rejections=removed,changed_collision_rejections=changed,
                verified_new_private_images=len(pixels),new_occupancy_objects=0,baseline_occupancy=4271,
                disposition_counts=dict(Counter(r["status"] for r in results)),
                visual_template_counts=dict(Counter(r["template_token"] for r in results if r["status"]=="EXACT_SEED_VISUAL_CANDIDATE")),
                nameless_visuals=sum(r["name_status"]=="EMPTY" and r["status"]=="EXACT_SEED_VISUAL_CANDIDATE" for r in results),
                rows=results,new_runtime_admissions=0,new_interactions=0,native_overability_verified=False,
                quest_unlocked=False,combat_enabled=False,raw_assets_published=False)
