"""Isolated current-stack qualification of 82 newly decoded original NPC rows.

All additional images are owner-local memory objects, never published.
Retain the existing 1823 visible reference scope; no native generation or
new interaction, no production admission, no user save changes.
"""
from collections import Counter
from hashlib import sha256
import json,struct
from pathlib import Path
from tools.stoneage_character_npc_generation_reuse_candidate import exact,visual_row
from tools.stoneage_character_npc_generation_unified_visual import prepare as prepare_prior
from tools.stoneage_character_npc_fixed_role_candidate import prepare_unified_roles
from tools.stoneage_character_npc_position_gap import prepare_village_reuse
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_character_npc_world_census import ROOT,require,read,PINS
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_visual_layer import pixel
from tools.stoneage_item06_mixed25_item_pixels import ASSETS,source_pin,render_bitmap
from tools.stoneage_tw10_palette import initial_rgb
from tools.stoneage_map_world_shop import SHOP
from tools.stoneage_singleplayer_domain import MapPosition

REPORT_BYTES=170619
REPORT_SHA="d0abf464e52c6af899e17bf76df5f5c5357eb6f7e7545070f417ed2f3a69a711"

def digest(raw):return sha256(raw).hexdigest()

def material_rows(report,source):
    require(report["requested_rows"]==90 and report["strict_rows"]==82 and report["held_rows"]==8
            and report["new_image_records"]==191 and report["existing_image_records"]==20,
            "exact accepted graphics partition")
    pairs={(r["graphic"],r["direction"]):r for r in report["pairs"]}
    require(len(pairs)==len(report["pairs"])==49,"exact pair denominator")
    rows=[]
    seen=set()
    for row in report["source_rows"]:
        key=tuple(row["key"]);s=source[key]
        require(key not in seen and row["graphic_status"]=="PAIR_NOT_PREVIOUSLY_QUALIFIED"
                and (row["block_sha256"],row["floor"],row["graphic"],row["direction"],row["point"]*2,row["role"])==
                (s["block_sha256"],s["floor"],s["graphic"],s["direction"],s["birth_rect"],s["role"]),
                "exact original graphic candidate source")
        seen.add(key);pair=pairs[(row["graphic"],row["direction"])]
        require(pair["status"]==row["status"],"exact row/pair disposition")
        if pair["material"] is None:
            require(row["status"]=="NO_SAME_CARRIER_GRAPHIC","held original image")
            continue
        require(row["status"] in ("STATIC_STRICT","SPR_ACTION_0_STRICT"),"strict source material")
        # The established material converter requires its exact reuse label;
        # this temporary copy changes only that internal selector, not evidence.
        v=visual_row(dict(row,graphic_status="PAIR_REUSABLE_STRICT"),pair,report["images"])
        rows.append((row,v))
    require(len(seen)==90 and len(rows)==82,"exact strict source row scope")
    return rows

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
    require(len(new)==191 and len(report["images"])==211,"exact additional private material scope")
    return new

def smoke(facade,pack,stack,npc,server,canvas,report_path,adrn,real,palette):
    report=exact(Path(report_path).read_bytes(),REPORT_BYTES,REPORT_SHA)
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json","65ea22a70bad6d12b6f57e3d27950962f8ec6076")
    source={tuple(r["key"]):r for r in proof["result"]["source_rows"] if r["time_status"]=="MISSING"}
    require(len(source)==147,"exact source scope")
    wanted=material_rows(report,source)
    pixels=private_images(report,pack.images,adrn,real,palette)
    gate=pack.live_gate;registry=facade.coordinator.occupancy_registry
    old_initial=tuple(facade.initial_reference_objects);old_gate=dict(gate.additions)
    old_floors={k:list(v) for k,v in pack.by_floor.items()};old_images=pack.images
    old_method=pack.image;baseline=dict(registry.objects)
    require(len(baseline)==4228 and len(old_gate)==374,"independent baseline")
    roles,_,_=prepare_unified_roles(facade,pack,npc)
    villages,_,_=prepare_village_reuse(facade,pack,npc)
    prior_rows,prior_new,prior_reused,_=prepare_prior(facade,pack,npc,roles,villages)
    initial=old_initial+tuple(roles.values())+tuple(prior_new.values())
    base_gate={**old_gate,**roles,**villages,**prior_new,**prior_reused}
    new={};reused={};prepared={};results=[];drawn=denied=saves=0
    try:
        facade.initial_reference_objects=initial;gate.additions=base_gate
        for v in prior_rows.values():pack.by_floor[v["floor"]].append(v)
        facade.new_game(1)
        registry=facade.coordinator.occupancy_registry
        before=dict(registry.objects)
        require(len(before)==4264 and all(before.get(k)==v for k,v in baseline.items()) and
                all(pack.source_present(k) for k in prior_rows),"exact current unified visual baseline")
        reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5)),*(o.position for o in initial),
                  *(o.position for o in prior_reused.values())}
        manifest=stack.npc_initial_occupancy
        joins=replay_source_keys(npc,server,manifest,read(next(iter(PINS))))
        known={tuple(v["key"]) for v in pack.rows}|set(prior_rows)
        for row,v in wanted:
            key=tuple(row["key"]);p=MapPosition(row["floor"],*row["point"])
            require(key not in known and key not in base_gate and key not in gate.seeds,"disjoint source key")
            obj=None
            if row["existing_fixed_source_keys"] or row["same_batch_cell_count"]!=1:
                status="SOURCE_CELL_OVERLAP"
            elif row["role"] not in manifest.overability_profile.rules:
                status="ROLE_NOT_CLOSED"
            elif key in joins:
                seed=joins[key];w=expected_object(seed)
                if seed.spawn_integrity_eligible and w.position==p and seed.functionset==row["role"] and registry.query(p).objects==(w,) and p not in reserved and facade.coordinator.topology.active_warp_at(p) is None:
                    status="REUSED_EXISTING_SEED";obj=w;reused[key]=w
                else:status="EXISTING_SEED_NOT_UNIQUE_OR_ELIGIBLE"
            else:
                status,obj=qualification(v,facade.coordinator.topology,registry,stack.collision_router,reserved,manifest.overability_profile)
                if obj is not None:
                    require(obj.object_id not in before and obj.overable,"new candidate object identity")
                    new[key]=obj
            if obj is not None:
                require(p not in reserved,"candidate position already reserved")
                reserved.add(p);prepared[key]=v
            results.append(dict(key=list(key),floor=row["floor"],point=row["point"],role=row["role"],status=status))
        require(len(results)==82 and len(prepared)==len(new)+len(reused) and registry.objects==before,"candidate partition and no premature mutation")
        require(len({o.object_id for o in (*new.values(),*reused.values())})==len(prepared),"unique candidate identities")
        facade.initial_reference_objects=initial+tuple(new.values());gate.additions={**base_gate,**new,**reused}
        for v in prepared.values():pack.by_floor[v["floor"]].append(v)
        pack.images={**old_images,**report["images"]}
        pack.image=lambda i:pixels[str(i)] if str(i) in pixels else old_method(i)
        for i in range(1,5):
            session=facade.new_game(i);live=dict(facade.coordinator.occupancy_registry.objects)
            require(session.player_position==stack.create_fresh_start(i).position and
                    len(live)==len(before)+len(new) and all(live.get(k)==v for k,v in before.items()),
                    "unchanged birth and exact current occupancy")
            require(all(pack.source_present(k) for k in (*prior_rows,*prepared)),"old and new source presence")
            facade.save_game("generation-new-graphics",session)
            require(facade.continue_game("generation-new-graphics")==session and facade.coordinator.occupancy_registry.objects==live,
                    "isolated save readback")
            saves+=1
        for key,v in prepared.items():
            p=MapPosition(v["floor"],v["x"],v["y"]);canvas.delete("all")
            require(pack.draw(canvas,p,(p.x,p.y,p.x,p.y),(960,640))==[key] and len(canvas.find_withtag("npc_original_visual_reference"))==1,"actual original Tk image")
            drawn+=1
            obj=gate.additions[key];reg=facade.coordinator.occupancy_registry;reg.remove(obj.object_id)
            try:
                require(not pack.source_present(key),"removed candidate rejected")
                canvas.delete("all")
                require(not pack.draw(canvas,p,(p.x,p.y,p.x,p.y),(960,640)),"removed candidate not drawn")
            finally:reg.upsert(obj)
            denied+=1
    finally:
        facade.initial_reference_objects=old_initial;gate.additions=old_gate
        pack.by_floor.clear();pack.by_floor.update(old_floors)
        pack.images=old_images
        if "image" in pack.__dict__:del pack.image
        facade.new_game(1)
        require(facade.coordinator.occupancy_registry.objects==baseline,"restore original independent mode")
    require(drawn==denied==len(prepared) and saves==4,"candidate test extent")
    return dict(schema="stoneage.character-npc.generation-new-visual-candidate.r1",requested=82,
                candidate_visuals=drawn,reused_existing=len(reused),temporary_additions=len(new),
                held=82-drawn,disposition_counts=dict(Counter(r["status"] for r in results)),rows=results,
                removed_source_rejections=denied,isolated_birth_save_round_trips=saves,
                private_new_images_verified=len(pixels),current_baseline_occupancy=4264,
                production_admissions=0,native_generation_verified=False,quest_unlocked=False,
                combat_enabled=False,raw_assets_published=False)
