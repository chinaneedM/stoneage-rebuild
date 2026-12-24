"""One original random-region NPC, three isolated placement fixtures.

Exact original pixels are decoded in memory, not written or published.
Positions are explicit test inputs, not asserted natural random spawns.
The same Tk drawing and current registry gate run; no interaction or save edit.
"""
import struct
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from tools.stoneage_character_npc_visual_layer import exact,pixel,digest,ASSETS,source_pin,render_bitmap,initial_rgb,require
from tools.stoneage_character_npc_generation_reuse_candidate import visual_row
from tools.stoneage_character_npc_random_region_map_gate import classify
from tools.stoneage_character_npc_random_region_index_replay import index_arithmetic,ROLL_LIMIT,boundary_rolls
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_map_world_shop import SHOP
from tools.stoneage_singleplayer_domain import MapPosition

REPORT_BYTES=2132
REPORT_SHA="117a96b68add2d7fabe091505a373102001ffefe35e3fb72f0120e642a2e98e8"
KEY=("seimu/event/event02_n.create",0)
RECT=(230,180,525,200)
ROLLS=boundary_rolls(RECT)[:3]

def positions():
    return tuple(MapPosition(100,RECT[0]+col,y) for _,y,col in
                 (index_arithmetic(RECT,r,1/ROLL_LIMIT) for r in ROLLS))

def private_image(report,adrn,real,palette):
    require(report["source_key"]==list(KEY) and (report["graphic"],report["direction"],report["graphic_status"])==(16033,4,"STATIC_STRICT")
            and report["material"]==dict(index=5879,kind="STATIC_ADRN",source_direction=4)
            and set(report["images"])=={"5879"},"exact accepted graphic report")
    for path,name in ((adrn,"adrn_15.bin"),(real,"real_15.bin"),(palette,"Palet_1.sap")):
        source_pin(Path(path),ASSETS[name])
    row=report["images"]["5879"]
    with Path(adrn).open("rb") as f:
        f.seek(80*5879);rec=f.read(80)
    require(len(rec)==80 and digest(rec)==row["adrn_sha256"],"original ADRN identity")
    bmp,start,n,x,y,w,h=struct.unpack_from("<IIIiiii",rec)
    require(bmp==row["bitmap"] and [x,y]==row["offset"] and [w,h]==row["size"]
            and 16<=n<=1000000 and start+n<=ASSETS["real_15.bin"][0],"original RD extent")
    with Path(real).open("rb") as f:
        f.seek(start);rd=f.read(n)
    require(len(rd)==n and digest(rd)==row["rd_sha256"],"original RD identity")
    status,_,indices,png=render_bitmap(rd,w,h,initial_rgb(Path(palette).read_bytes()))
    require(status=="strict" and digest(indices)==row["indices_sha256"],"strict original indices")
    return row,pixel(png,row)

def smoke(facade,pack,canvas,size,region,report_path,adrn,real,palette):
    require(region["classification_sha256"]=="c89a39f7a2d1af385ccafb72183fd3cade4f7cc4ba4880f61dee08f26eba9a4e"
            and region["dispositions"]=={"LOCAL_RECIPROCAL_ENTRY":6101,"NO_LOCAL_RECIPROCAL_ENTRY":115},"accepted complete region partition")
    report=exact(Path(report_path).read_bytes(),REPORT_BYTES,REPORT_SHA)
    image_row,image=private_image(report,adrn,real,palette)
    stack=facade.coordinator.stack;topology=facade.coordinator.topology
    registry=facade.coordinator.occupancy_registry;before=dict(registry.objects)
    gate=pack.live_gate;old_additions=dict(gate.additions);old_floors={k:list(v) for k,v in pack.by_floor.items()}
    old_images=dict(pack.images);old_image=pack.image
    old_initial=tuple(facade.initial_reference_objects)
    require(KEY not in gate.additions and KEY not in gate.seeds and KEY not in gate.shared_appearances
            and KEY not in {tuple(r["key"]) for r in pack.rows}
            and all(KEY not in getattr(pack,n,{}) for n in ("texts","shops","exchanges","warps","enemies","services")),
            "isolated noninteractive source key")
    reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5))}
    require([[p.x,p.y] for p in positions()]==region["samples"]["LOCAL_RECIPROCAL_ENTRY"],"exact three qualified fixture cells")
    if "5879" in old_images:
        require(old_images["5879"]==image_row and old_image(5879).tobytes()==image.tobytes(),"existing private image unchanged")
    pack.images={**old_images,"5879":image_row}
    results=[]
    try:
        # Only the accepted new original pixel is served from memory. All
        # other images still use their normal archive/identity path.
        with patch.object(pack,"image",side_effect=lambda i:image.copy() if i==5879 else old_image(i)):
            for roll,p in zip(ROLLS,positions()):
                require(classify(p,topology,registry,stack.collision_router,reserved)=="LOCAL_RECIPROCAL_ENTRY","live local map fixture")
                row=visual_row(dict(key=KEY,floor=p.floor_id,point=[p.x,p.y],graphic=16033,direction=4,
                                    role="ExChangeMan",graphic_status="PAIR_REUSABLE_STRICT"),
                               report,pack.images)
                status,obj=qualification(row,topology,registry,stack.collision_router,reserved,stack.npc_initial_occupancy.overability_profile)
                require(status=="QUALIFIED_TEMPORARY_ADDITION" and obj is not None,"exact isolated position qualification")
                obj=replace(obj,object_id="npc-random-region-isolated-reference",provenance="RECOVERED25_RANDOM_REGION_ISOLATED_REFERENCE")
                require(obj.object_id not in registry.objects,"cap-one isolated object")
                gate.additions[KEY]=obj;pack.by_floor[p.floor_id].append(row);registry.upsert(obj)
                rect=(p.x,p.y,p.x,p.y)
                try:
                    canvas.delete("all")
                    require(registry.query(p).objects==(obj,) and len(registry.objects)==len(before)+1
                            and pack.draw(canvas,p,rect,size)==[KEY],"actual isolated Tk visual")
                    items=canvas.find_withtag("npc_original_visual_reference")
                    require(len(items)==1 and canvas.gettags(items[0])==("npc_original_visual_reference",),"no interaction tag")
                    registry.remove(obj.object_id);canvas.delete("all")
                    require(not pack.source_present(KEY) and not pack.draw(canvas,p,rect,size),"removed source suppresses drawing")
                    registry.upsert(replace(obj,overable=not obj.overable));canvas.delete("all")
                    require(not pack.source_present(KEY) and not pack.draw(canvas,p,rect,size),"changed source suppresses drawing")
                    registry.upsert(obj);canvas.delete("all")
                    require(pack.draw(canvas,p,rect,size)==[KEY],"restored source redraw")
                    results.append(dict(roll_fixture=roll,cell=[p.floor_id,p.x,p.y],actual_tk_draw=True,source_rejections=2))
                finally:
                    registry.remove(obj.object_id);gate.additions.pop(KEY,None);pack.by_floor[p.floor_id].remove(row)
                    canvas.delete("all")
                require(registry.objects==before and gate.additions==old_additions,"no retained fixture object")
    finally:
        pack.images=old_images
        pack.by_floor.clear();pack.by_floor.update(old_floors)
        gate.additions.clear();gate.additions.update(old_additions)
        registry.remove("npc-random-region-isolated-reference")
        canvas.delete("all")
        require(registry.objects==before and tuple(facade.initial_reference_objects)==old_initial,"unchanged formal occupancy and initial objects")
    return dict(schema="stoneage.character-npc.random-region-isolated-visual.r1",actual_fixture_visuals=len(results),
                source_rejections=sum(r["source_rejections"] for r in results),rows=results,
                max_temporary_population=1,strict_original_image=True,actual_rand_executed=False,
                native_spawn_verified=False,new_runtime_admissions=0,new_interactions=0,
                quest_unlocked=False,combat_enabled=False,raw_assets_published=False)
