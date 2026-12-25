"""Unified fixed NPC reference interaction on the actual canonical local stack.

All loaders must pass before publication to the desktop. No original callback,
battle, trade, new warp, save migration, or original UI equivalence claim.
Joint CI exercises actual birth/walk/save and original Tk interaction widgets.
Per-NPC camera/neighbor fixtures are not player traversals or map render tests.
"""
import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from tools.stoneage_character_npc_live_visual import bind
from tools.stoneage_character_npc_fixed_live import attach
from tools.stoneage_character_npc_text_reference import load_texts,reference_tag
from tools.stoneage_character_npc_shop_reference import load_shops,shop_tag,stock_text
from tools.stoneage_character_npc_exchange_reference import load_exchanges,exchange_tag,exchange_text
from tools.stoneage_character_npc_warp_reference import load_warps,warp_tag,warp_text
from tools.stoneage_character_npc_enemy_reference import load_enemies,enemy_text
from tools.stoneage_character_npc_service_reference import load_services,service_tag,service_text
from tools.stoneage_character_npc_visual_layer import NpcVisualPack
from tools.stoneage_character_npc_live_source_binding import expected_object
from tools.stoneage_map_world_start import facade_from_stack,apply_expansion_admissions
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_singleplayer_domain import MapPosition

COUNTS={"shops":212,"exchanges":266,"warps":179,"enemies":248,"services":265}

def require(ok,why):
    if not ok:raise ValueError(why)

def enemy_tag(key):return "npc_enemy_"+reference_tag(key)

def coverage(admitted,texts,groups,*,full,direct_count=0,additional_roles=0,reused_villages=0,generation_visuals=0,generation_texts=0,generation_functions=False,generation_services=False,template_visuals=0,template_services=0,additive_visuals=0,additive_services=0,held_text_previews=0,shared_visuals=0):
    admitted=set(admitted)
    require(type(additional_roles) is int and additional_roles in (0,25)
            and type(reused_villages) is int and reused_villages in (0,2)
            and type(generation_visuals) is int and generation_visuals in (0,54,117)
            and type(template_visuals) is int and template_visuals in (0,86)
            and (not template_visuals or generation_visuals==117)
            and type(additive_visuals) is int and additive_visuals in (0,41)
            and (not additive_visuals or template_visuals==86)
            and type(shared_visuals) is int and shared_visuals in (0,4)
            and (not shared_visuals or generation_visuals==117)
            and len(admitted)==1742+additional_roles+reused_villages+generation_visuals+template_visuals+additive_visuals+shared_visuals,"exact fixed NPC scope")
    require(type(held_text_previews) is int and held_text_previews in (0,6),"exact held source preview scope")
    text_keys=set(texts)&admitted
    require(type(direct_count) is int and direct_count in (0,34) and type(generation_texts) is int and generation_texts in (0,9,40)
            and generation_texts<=generation_visuals and len(text_keys)==511+direct_count+reused_villages+generation_texts+held_text_previews,
            "exact live text scope")
    require(type(generation_functions) is bool and (not generation_functions or generation_visuals in (54,117)),"exact generation function mode")
    from tools.stoneage_character_npc_generation_functions import expected_counts
    extra=expected_counts(generation_visuals==117,full) if generation_functions else {}
    require(type(generation_services) is bool and (not generation_services or generation_functions),"generation service scope")
    if generation_services:
        extra.update(shops=3 if generation_visuals==117 else 2,services=4 if generation_visuals==117 else 0)
    require(type(template_services) is int and template_services in (0,2) and (not template_services or template_visuals==86),"exact template service scope")
    if template_services:extra["services"]=extra.get("services",0)+template_services
    require(type(additive_services) is int and additive_services in (0,39) and (not additive_services or additive_visuals==41),"exact additive service scope")
    if additive_services:extra["services"]=extra.get("services",0)+additive_services
    seen=set(text_keys)
    for name,n in COUNTS.items():
        n+=extra.get(name,0)
        if name=="services":n+=additional_roles
        keys=set(groups[name])
        require(len(keys)==(n if full or name!="enemies" else 0) and keys<=admitted and not seen&keys,
                "invalid or overlapping function source partition: "+name)
        seen.update(keys)
    require(len(seen)==(1681 if full else 1433)+direct_count+additional_roles+reused_villages+generation_texts+held_text_previews+sum(extra.values()),"interaction source extent")
    return dict(admitted=len(admitted),text=len(text_keys),functions=len(seen)-len(text_keys),
                interactive=len(seen),visual_only=len(admitted-seen))

def load_functions(facade,pack,npc,setup,itemset,activity,*,enemy_data=None):
    gate=pack.live_gate
    require(gate is not None and len(gate.seeds)==1368 and len(gate.additions)==374,
            "fixed live mode required")
    admitted=set(gate.seeds)|set(gate.additions)
    rows=pack.rows
    shops,_=load_shops(npc,setup,itemset,activity,rows,admitted_keys=admitted)
    exchanges,_=load_exchanges(npc,setup,itemset,activity,rows,admitted_keys=admitted)
    warps,_=load_warps(npc,activity,rows,admitted_keys=admitted,topology=facade.coordinator.topology)
    from tools.stoneage_character_npc_warp_reference import bind_paid_returns
    paid_return_summary=bind_paid_returns(warps,npc)
    from tools.stoneage_character_npc_warp_reference import bind_level_routes
    level_summary=bind_level_routes(warps,npc,setup,facade.coordinator.topology)
    from tools.stoneage_character_npc_warp_reference import audit_simple_frontier
    domains={r["maxlevel"] for r in level_summary["level_domain_rows"]}
    require(len(domains)==1,"one verified level domain")
    from tools.stoneage_character_npc_warp_reference import bind_multiplier_routes
    multiplier_summary=bind_multiplier_routes(warps,npc,facade.coordinator.topology,next(iter(domains)))
    from tools.stoneage_character_npc_warp_reference import bind_wallet117
    wallet117_summary=bind_wallet117(warps,npc,facade.coordinator.topology)
    frontier_summary=audit_simple_frontier(warps,npc,facade.coordinator.topology,maxlevel=next(iter(domains)))
    require(frontier_summary["held_literal_windows"]==0,"all simple source references bound")
    corrected=warps[("genout/shop_m.create",15)]
    require(("genout/shop_m.create",16) not in warps and corrected["indexed"]
            and len(corrected["sections"])==1
            and corrected["sections"][0]["targets"]==[((1021,400,130),"COORDINATE_IN_BOUNDS_ONLY")]
            and corrected["sections"][0]["source_has_money"]
            and corrected.get("level_route") is None and corrected.get("paid_return_site") is None
            and corrected["multiplier_route"]["target"]==(1021,400,130)
            and "等级 × 5 石币" in warp_text(corrected),
            "corrected 1020 exact multiplier reference")
    frontier_summary["corrected_live_reference_verified"]=True
    services,_=load_services(npc,activity,rows,admitted_keys=admitted)
    from tools.stoneage_character_npc_recordpoint_runtime import bind_recordpoints
    record_summary=bind_recordpoints(services,facade.coordinator.topology,itemset,shops)
    from tools.stoneage_character_npc_petskill_learning import bind_skillshops
    skill_summary=bind_skillshops(services,setup,enemy_data)
    from tools.stoneage_character_npc_pet_sale import bind_petshops
    petshop_summary=bind_petshops(services,setup,enemy_data)
    enemies={}
    if enemy_data is not None:
        enemies,_=load_enemies(npc,setup,enemy_data,activity,rows,admitted_keys=admitted)
    groups=dict(shops=shops,exchanges=exchanges,warps=warps,enemies=enemies,services=services)
    from tools.stoneage_character_npc_remaining_text import bind_direct_texts
    text_candidates,direct_summary=bind_direct_texts(npc,rows,activity,admitted,pack.texts)
    from tools.stoneage_character_npc_held_text_preview import prepare as prepare_held_previews
    previews,preview_summary=prepare_held_previews(npc,rows,admitted,text_candidates)
    text_candidates={**text_candidates,**previews}
    from tools.stoneage_character_npc_fixed_role_candidate import prepare_unified_roles
    new_roles,role_services,role_summary=prepare_unified_roles(facade,pack,npc)
    require(not set(new_roles)&admitted and set(new_roles)==set(role_services)
            and not set(role_services)&set(services),"disjoint additional source roles")
    groups["services"]={**services,**role_services}
    from tools.stoneage_character_npc_position_gap import prepare_village_reuse
    reused,legacy_refs,village_summary=prepare_village_reuse(facade,pack,npc)
    require(not set(reused)&(admitted|set(new_roles)) and set(reused)<=set(text_candidates),
            "disjoint existing village source keys")
    from tools.stoneage_character_npc_generation_unified_visual import prepare as prepare_generation
    generation_rows,generation_new,generation_reused,generation_summary=prepare_generation(facade,pack,npc,new_roles,reused)
    generation_keys=set(generation_rows)
    require(generation_keys==set(generation_new)|set(generation_reused)
            and not generation_keys&(admitted|set(new_roles)|set(reused)|set(text_candidates))
            and all(not generation_keys&set(items) for items in groups.values()),"generation visual-only scope")
    from tools.stoneage_character_npc_generation_interactions import bind_generation_texts
    generated_texts,generation_text_summary=bind_generation_texts(npc,list(generation_rows.values()))
    require(set(generated_texts)<=generation_keys and not set(generated_texts)&set(text_candidates),"disjoint generation text keys")
    text_candidates={**text_candidates,**generated_texts}
    from tools.stoneage_character_npc_generation_new_unified import prepare as prepare_new_generation
    new_rows,new_objects,new_reused,new_summary=prepare_new_generation(facade,pack,npc,new_roles,reused,generation_rows,generation_new,generation_reused)
    new_keys=set(new_rows)
    require(new_keys==set(new_objects)|set(new_reused) and not new_keys&(admitted|set(new_roles)|set(reused)|generation_keys|set(text_candidates))
            and all(not new_keys&set(items) for items in groups.values()),"disjoint expanded visual-only scope")
    from tools.stoneage_character_npc_generation_new_interactions import bind_new_generation_texts
    new_texts,new_text_summary=bind_new_generation_texts(npc,list(new_rows.values()))
    require(set(new_texts)<=new_keys and not set(new_texts)&set(text_candidates),"disjoint expanded dialogue keys")
    text_candidates={**text_candidates,**new_texts}
    generation_keys|=new_keys
    generation_rows={**generation_rows,**new_rows}
    generation_new={**generation_new,**new_objects}
    generation_reused={**generation_reused,**new_reused}
    from tools.stoneage_character_npc_generation_functions import prepare as prepare_generation_functions
    extra_groups,function_summary=prepare_generation_functions(facade,npc,setup,itemset,activity,enemy_data,list(generation_rows.values()))
    for name,items in extra_groups.items():
        require(set(items)<=generation_keys and not set(items)&set(groups[name]) and not set(items)&set(text_candidates),"disjoint generation functional scope")
        groups[name]={**groups[name],**items}
    from tools.stoneage_character_npc_generation_remaining_services import prepare_references
    service_groups,generation_service_summary=prepare_references(npc,setup,itemset,list(generation_rows.values()))
    for name,items in service_groups.items():
        require(set(items)<=generation_keys and not set(items)&set(text_candidates)
                and all(not set(items)&set(group) for group in groups.values()),"disjoint generation service scope")
        groups[name]={**groups[name],**items}
    from tools.stoneage_character_npc_template_unified_visual import prepare as prepare_template
    template_rows,template_reused,template_summary=prepare_template(facade,pack,npc,new_roles,reused,generation_rows,generation_new,generation_reused)
    require(set(template_rows)==set(template_reused) and not set(template_rows)&(admitted|set(new_roles)|set(reused)|generation_keys|set(text_candidates))
            and all(not set(template_rows)&set(group) for group in groups.values()),"disjoint template visual scope")
    from tools.stoneage_character_npc_template_service_reference import prepare as prepare_template_services
    template_services,template_service_summary=prepare_template_services(npc,template_rows)
    require(set(template_services)<=set(template_rows) and all(not set(template_services)&set(group) for group in groups.values()),"disjoint template service scope")
    groups["services"]={**groups["services"],**template_services}
    from tools.stoneage_character_npc_additive_unified_visual import prepare as prepare_additive
    additive_rows,additive_new,additive_summary=prepare_additive(facade,pack,npc,new_roles,reused,generation_rows,generation_new,generation_reused,template_rows,template_reused)
    require(set(additive_rows)==set(additive_new) and not set(additive_rows)&(admitted|set(new_roles)|set(reused)|generation_keys|set(template_rows)),"disjoint additive visual scope")
    from tools.stoneage_character_npc_additive_service_reference import prepare as prepare_additive_services
    additive_services,additive_service_summary=prepare_additive_services(npc,additive_rows)
    require(set(additive_services)<=set(additive_rows) and all(not set(additive_services)&set(group) for group in groups.values()),"disjoint additive service scope")
    groups["services"]={**groups["services"],**additive_services}
    admitted_keys=admitted|set(new_roles)|set(reused)|generation_keys|set(template_rows)|set(additive_rows)
    initial_objects=tuple(facade.initial_reference_objects)+tuple(new_roles.values())+tuple(generation_new.values())+tuple(additive_new.values())
    final_rows=list(pack.rows)+list(generation_rows.values())+list(template_rows.values())+list(additive_rows.values())
    from tools.stoneage_character_npc_overlap_shared_visual import prepare as prepare_shared
    shared_rows,shared_groups=prepare_shared(facade,pack,npc,final_rows,initial_objects,admitted_keys)
    require(not set(shared_rows)&(admitted_keys|set(text_candidates)) and all(not set(shared_rows)&set(items) for items in groups.values()),"shared appearance has no interaction")
    summary=coverage(admitted_keys|set(shared_rows),text_candidates,groups,full=enemy_data is not None,
                     direct_count=34,additional_roles=25,reused_villages=2,generation_visuals=len(generation_keys),generation_texts=9+len(new_texts),generation_functions=True,generation_services=True,template_visuals=len(template_rows),template_services=len(template_services),additive_visuals=len(additive_rows),additive_services=len(additive_services),held_text_previews=len(previews),shared_visuals=len(shared_rows))
    summary["shared_appearance_source"]=dict(shared_visual_references=len(shared_rows),represented_source_configs=2*len(shared_rows),new_runtime_entities=0,new_interactions=0,native_precedence_verified=False)
    summary["single_source_visual_references"]=len(admitted_keys)
    summary["held_text_preview_source"]=preview_summary
    summary["ordinary_text_entries"]=summary["text"]-len(previews)
    summary["ordinary_interaction_entries"]=summary["interactive"]-len(previews)
    summary["additive_service_source"]=additive_service_summary
    summary["additive_visual_source"]=additive_summary
    summary["template_service_source"]=template_service_summary
    summary["template_visual_source"]=template_summary
    summary["generation_service_source"]=generation_service_summary
    summary["generation_function_source"]=function_summary
    summary["generation_new_text_source"]=new_text_summary
    summary["generation_new_visual_source"]=new_summary
    summary["generation_text_source"]=generation_text_summary
    # Atomic publication after complete validation; failed loaders cannot leave
    # a partially admitted function set.
    facade.initial_reference_objects=initial_objects
    gate.shared_appearances=shared_groups
    gate.additions={**gate.additions,**new_roles,**reused,**generation_new,**generation_reused,**template_reused,**additive_new}
    pack.rows=final_rows+list(shared_rows.values())
    for row in (*generation_rows.values(),*template_rows.values(),*additive_rows.values(),*shared_rows.values()):pack.by_floor[row["floor"]].append(row)
    pack.shared_visual_keys=frozenset(shared_rows)
    pack.generation_visual_keys=frozenset(generation_keys)
    pack.template_visual_keys=frozenset(template_rows)
    pack.additive_visual_keys=frozenset(additive_rows)
    pack.additive_service_keys=frozenset(additive_services)
    pack.held_text_preview_keys=frozenset(previews)
    summary["generation_visual_source"]=generation_summary
    pack.reused_village_references=legacy_refs
    summary["village_reuse_source"]=village_summary
    for name,items in groups.items():setattr(pack,name,items)
    summary["additional_role_source"]=role_summary
    pack.texts=text_candidates
    summary["direct_text_source"]=direct_summary
    summary['paid_return_source']=paid_return_summary
    summary['level_warp_source']=level_summary
    summary['multiplier_warp_source']=multiplier_summary
    summary['wallet117_warp_source']=wallet117_summary
    summary['simple_warp_frontier']=frontier_summary
    summary['recordpoint_source']=record_summary
    summary['petskill_source']=skill_summary
    summary['petshop_source']=petshop_summary
    return summary

def walk_births(facade,stack,pack):
    rows=[]
    for ordinal in range(1,5):
        session=facade.new_game(ordinal)
        start=session.player_position
        require(start==stack.create_fresh_start(ordinal).position,"birth changed")
        for dx,dy in ((1,0),(0,1),(-1,0),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
            if min(start.x+dx,start.y+dy)<0:continue
            dest=MapPosition(start.floor_id,start.x+dx,start.y+dy)
            topology=facade.coordinator.topology
            if not topology.is_valid_position(dest) or topology.active_warp_at(dest) is not None:continue
            walk=facade.move_one_cell(session,destination=dest)
            if walk.resolution.moved and not walk.resolution.warp_triggered and walk.session.player_position==dest:
                session=walk.session;break
        else:raise ValueError("no qualified hometown local step")
        key="npc-unified-birth-"+str(ordinal)
        facade.save_game(key,session)
        revision=facade.save_revision(key)
        require(facade.continue_game(key)==session and facade.save_revision(key)==revision,"unified save round trip")
        require(len(facade.coordinator.occupancy_registry.objects)==4264+(7 if getattr(pack,"generation_graphics",None) is not None else 0)+len(pack.additive_visual_keys),"unified live registry extent")
        rows.append((ordinal,key,revision,session))
    return rows

def joint_smoke(stack,pack,npc,server,setup,itemset,activity,data,*,random_assets=None,static_assets=None,raw8_assets=None):
    import tkinter as tk
    from tkinter import Toplevel,Text
    from unittest.mock import patch
    from tools.stoneage_map_world_desktop import MapWorldDesktop
    from tools.stoneage_character_npc_text_reference import can_read

    import sys
    def stage(label):
        if getattr(sys,"frozen",False):print("NPC_JOINT: "+label,flush=True)
    stage("source stack ready")
    with TemporaryDirectory(prefix="stoneage-npc-unified-") as tmp:
        facade=facade_from_stack(stack,SimpleNamespace(npc_dir=npc,saves=Path(tmp)))
        bind(pack,npc,server,lambda:facade.coordinator.occupancy_registry)
        pack.texts,_=load_texts(npc,pack.rows,expanded=True,boards=True)
        attach(facade,pack)
        summary=load_functions(facade,pack,npc,setup,itemset,activity,enemy_data=data)
        stage("functions bound")
        births=walk_births(facade,stack,pack)
        stage("birth walk save passed")
        current=births[-1][3]
        registry=facade.coordinator.occupancy_registry
        before=dict(registry.objects)
        stage("create actual Tk controller")
        root=tk.Tk();root.withdraw()
        # Real desktop controller and Tk canvas/widgets. The absent map
        # viewport is intentional: the following camera fixtures do not
        # authenticate map pixels or pretend to travel to all NPC floors.
        from tools.stoneage_village_npc_reference import load_village_npc_references
        legacy_refs=load_village_npc_references(npc)
        app=MapWorldDesktop(root,facade,None,npc_visuals=pack,allow_legacy=False,npc_references=legacy_refs)
        require(len(legacy_refs)==2 and app.npc_references==(),"legacy duplicate drawing suppressed")
        require(all(facade.reference_present(r.object_id,r.position) for r in legacy_refs),
                "legacy entities preserved in same runtime")
        app.ready=True
        groups=[
            ("shops",shop_tag,app._open_original_shop,stock_text),
            ("exchanges",exchange_tag,app._open_original_exchange,exchange_text),
            ("warps",warp_tag,app._open_original_warp,warp_text),
            ("enemies",enemy_tag,app._open_original_enemy,enemy_text),
            ("services",service_tag,app._open_original_service,service_text),
        ]
        by_key={}
        for name,tag,handler,render in groups:
            for key,row in getattr(pack,name).items():by_key[key]=(name,tag,handler,render,row)
        actual=Counter();denied=0;held=0;visual_only=0;bound=0;generation_denied=0;shared_denied=0;shared_drawn=0
        def windows():return {w for w in root.winfo_children() if isinstance(w,Toplevel)}
        def text_widgets(w):
            out=[]
            if isinstance(w,Text):out.append(w)
            for child in w.winfo_children():out.extend(text_widgets(child))
            return out
        try:
            for row in pack.rows:
                key=tuple(row["key"]);p=MapPosition(row["floor"],row["x"],row["y"])
                # Projection centered at the exact source cell; the adjacent
                # session below is an isolated controller fixture only.
                app.canvas.delete("all")
                app.npc_visible_keys=set(pack.draw(app.canvas,p,(p.x,p.y,p.x,p.y),app.size))
                if not pack.source_present(key):
                    require(not app.npc_visible_keys,"held visual must not be drawn")
                    held+=1;continue
                require(app.npc_visible_keys=={key},"exact current visual binding")
                bound+=1
                if key in pack.shared_visual_keys:
                    group_pos,objects=pack.live_gate.shared_appearances[key]
                    require(group_pos==p and len(objects)==2,"exact shared appearance source group")
                    items=app.canvas.find_withtag("npc_original_visual_reference")
                    require(len(items)==1 and set(app.canvas.gettags(items[0]))<={"npc_original_visual_reference","npc_original_animation_preview"},"shared visual has no interaction tag")
                    for obj in objects:
                        registry.remove(obj.object_id)
                        try:
                            app.canvas.delete("all")
                            require(not pack.source_present(key) and not pack.draw(app.canvas,p,(p.x,p.y,p.x,p.y),app.size),"missing source rejects shared visual")
                        finally:registry.upsert(obj)
                        shared_denied+=1
                    require(pack.source_present(key),"restored shared source presence")
                    shared_drawn+=1
                if key in pack.generation_visual_keys or key in pack.template_visual_keys or key in pack.additive_visual_keys:
                    obj=pack.live_gate.additions[key]
                    require(registry.objects.get(obj.object_id)==obj,"exact generation reference occupancy")
                    registry.remove(obj.object_id)
                    try:
                        require(not pack.source_present(key),"removed generation reference rejected")
                        app.canvas.delete("all")
                        require(not pack.draw(app.canvas,p,(p.x,p.y,p.x,p.y),app.size),"removed generation reference not drawn")
                    finally:registry.upsert(obj)
                    generation_denied+=1
                    app.canvas.delete("all")
                    app.npc_visible_keys=set(pack.draw(app.canvas,p,(p.x,p.y,p.x,p.y),app.size))
                if key not in by_key and key not in pack.texts:
                    visual_only+=1;continue
                neighbor=None
                for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                    if min(p.x+dx,p.y+dy)<0:continue
                    q=MapPosition(p.floor_id,p.x+dx,p.y+dy)
                    if facade.coordinator.topology.is_valid_position(q):neighbor=q;break
                require(neighbor is not None,"source controller fixture lacks valid neighbor")
                app.session=replace(current,player_position=neighbor)
                previous=app.session
                gate=pack.live_gate
                obj=gate.additions.get(key)
                if obj is None:obj=expected_object(gate.seeds[key])
                require(registry.objects.get(obj.object_id)==obj,"source live identity")
                if key in by_key:
                    name,tag,handler,render,record=by_key[key]
                    require(can_read(record,neighbor,{key}) and len(app.canvas.find_withtag(tag(key)))==1
                            and app.canvas.tag_bind(tag(key),"<Button-1>"),"actual registered function tag")
                    opened=windows()
                    handler(key)
                    new=windows()-opened
                    require(len(new)==1,"real desktop function handler window")
                    win=new.pop();widgets=text_widgets(win)
                    require(len(widgets)==1 and widgets[0].get("1.0","end-1c")==render(record)
                            and widgets[0].cget("state")=="disabled","actual read-only controller window")
                    win.destroy();actual[name]+=1
                    registry.remove(obj.object_id)
                    try:
                        handler(key);require(windows()==opened,"removed entity must not open window")
                    finally:registry.upsert(obj)
                    denied+=1
                    app.session=replace(previous,player_position=p)
                    handler(key);require(windows()==opened,"same-cell fixture must not open window")
                    denied+=1
                else:
                    record=pack.texts[key]
                    require(len(app.canvas.find_withtag(reference_tag(key)))==1 and
                            app.canvas.tag_bind(reference_tag(key),"<Button-1>"),"actual registered text tag")
                    with patch("tools.stoneage_map_world_desktop.messagebox.showinfo") as modal:
                        app._talk_original_visual(key)
                        require(modal.call_count==1 and modal.call_args.args[1] in record["options"],"source modal payload")
                        actual["texts"]+=1;modal.reset_mock()
                        registry.remove(obj.object_id)
                        try:
                            app._talk_original_visual(key);require(not modal.called,"removed text entity rejected")
                        finally:registry.upsert(obj)
                        denied+=1
                        app.session=replace(previous,player_position=p)
                        app._talk_original_visual(key);require(not modal.called,"same-cell text fixture rejected")
                        denied+=1
                require(app.session.player_state==current.player_state and app.session.world_flags==current.world_flags
                        and not app.dirty,"reference must not change persistent game state")
            expanded=pack.generation_graphics is not None
            require(actual=={**COUNTS,"services":290+(4 if expanded else 0)+(2 if pack.template_visual_keys else 0)+len(pack.additive_service_keys),"shops":212+(3 if expanded else 2),"texts":556+(31 if expanded else 0)+len(pack.held_text_preview_keys),
                             "exchanges":266+(38 if expanded else 22),"warps":179+(5 if expanded else 1),
                             "enemies":248+(27 if expanded else 20)}
                    and denied==2*((1859 if expanded else 1796)+(2 if pack.template_visual_keys else 0)+len(pack.additive_service_keys)+len(pack.held_text_preview_keys)) and held==15 and bound==1823+(63 if expanded else 0)+len(pack.template_visual_keys)+len(pack.additive_visual_keys)+len(pack.shared_visual_keys)
                    and shared_drawn==len(pack.shared_visual_keys) and shared_denied==2*shared_drawn
                    and visual_only==27+len(pack.template_visual_keys)+len(pack.additive_visual_keys)+len(pack.shared_visual_keys)-(2 if pack.template_visual_keys else 0)-len(pack.additive_service_keys)-len(pack.held_text_preview_keys) and generation_denied==len(pack.generation_visual_keys)+len(pack.template_visual_keys)+len(pack.additive_visual_keys) and registry.objects==before,"joint source interaction partition")
            for ordinal,key,revision,session in births:
                require(facade.save_revision(key)==revision,"reference modified stored save")
            # Execute the new service through the real desktop controller,
            # using explicit damaged MP fixtures and a confirmation test double.
            # This is not a real arrival at all 24 healer locations.
            from tools.stoneage_character_npc_recovery_runtime import quote_mp
            from types import MappingProxyType
            paid=free=cancelled=insufficient=stale=0
            healers={k:v for k,v in pack.services.items() if v["role"]=="WindowHealer" and not v.get("generation_readonly")}
            require(len(healers)==24,"exact source healer extent")
            for key,row in healers.items():
                cfg=row["mp_recovery_config"];require(cfg is not None,"qualified healer parameters")
                p=MapPosition(row["floor"],row["x"],row["y"])
                q=next((MapPosition(p.floor_id,p.x+dx,p.y+dy)
                        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))
                        if min(p.x+dx,p.y+dy)>=0 and facade.coordinator.topology.is_valid_position(
                            MapPosition(p.floor_id,p.x+dx,p.y+dy))),None)
                require(q is not None,"healer neighbor fixture")
                app.npc_visible_keys={key}
                base=current.player_state
                require(base.character is not None and not base.pets,"standalone player fixture")
                def set_fixture(level,gold):
                    fields=dict(base.character.fields)
                    fields.update(level=level,mp=17,max_mp=100,gold=gold)
                    app.session=replace(current,player_position=q,player_state=replace(base,
                        character=replace(base.character,fields=MappingProxyType(fields))))
                    app.dirty=False
                    return app.session
                before_paid=set_fixture(cfg[0],100000)
                reason,cost=quote_mp(before_paid,row);require(reason=="available" and cost>0,"paid quote")
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=False):
                    app._recover_original_mp(key)
                require(app.session is before_paid and not app.dirty,"cancelled recovery")
                cancelled+=1
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True):
                    app._recover_original_mp(key)
                updated=app.session
                require(updated.player_state.character.fields["mp"]==100 and
                        updated.player_state.character.fields["gold"]==100000-cost and app.dirty and
                        updated.world_flags==before_paid.world_flags and updated.player_position==q,
                        "actual paid service transition")
                paid+=1
                save_key="npc-recovery-paid-"+str(paid)
                facade.save_game(save_key,updated)
                require(facade.continue_game(save_key)==updated,"actual recovery persistence")
                before_short=set_fixture(cfg[0],0)
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as confirmation:
                    app._recover_original_mp(key)
                    require(not confirmation.called and app.session is before_short and not app.dirty,"insufficient funds")
                insufficient+=1
                if cfg[0]>1:
                    before_free=set_fixture(cfg[0]-1,0)
                    with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True):
                        app._recover_original_mp(key)
                    require(app.session.player_state.character.fields["mp"]==100 and
                            app.session.player_state.character.fields["gold"]==0,"actual free service transition")
                    free+=1
                before_stale=set_fixture(cfg[0],100000)
                gate=pack.live_gate;obj=gate.additions.get(key)
                if obj is None:obj=expected_object(gate.seeds[key])
                live_registry=facade.coordinator.occupancy_registry
                def remove_during_confirmation(*_args,**_kwargs):
                    live_registry.remove(obj.object_id);return True
                try:
                    with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=remove_during_confirmation):
                        app._recover_original_mp(key)
                    require(app.session is before_stale and not app.dirty,"stale source denied")
                finally:live_registry.upsert(obj)
                stale+=1
            require(paid==cancelled==insufficient==stale==24,"paid recovery/negative checks extent")
            require(facade.coordinator.occupancy_registry.objects==before,"recovery did not mutate NPC occupancy")
            # Actual original stock -> one item ownership -> save/reload.
            # Neighbor fixtures are not whole-map travel.
            from tools.stoneage_character_npc_purchase_runtime import quote
            from tools.stoneage_singleplayer_domain import InventorySlot
            bought=buy_cancelled=buy_short=buy_full=buy_stale=0
            qualified={k:r for k,r in pack.shops.items() if r.get("ordinary_offers")}
            require(bool(qualified),"no source-qualified ordinary shop; no fabricated transaction")
            for key,row in qualified.items():
                item=next(iter(row["ordinary_offers"]));price=quote(row,item)
                p=MapPosition(row["floor"],row["x"],row["y"])
                q=next((MapPosition(p.floor_id,p.x+dx,p.y+dy) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))
                        if min(p.x+dx,p.y+dy)>=0 and facade.coordinator.topology.is_valid_position(
                            MapPosition(p.floor_id,p.x+dx,p.y+dy))),None)
                require(q is not None,"shop neighbor fixture")
                app.npc_visible_keys={key}
                base=current.player_state
                def shopping(gold,inventory=None):
                    fields=dict(base.character.fields);fields["gold"]=gold
                    app.session=replace(current,player_position=q,player_state=replace(base,
                        character=replace(base.character,fields=MappingProxyType(fields)),
                        inventory={} if inventory is None else inventory))
                    app.dirty=False
                    return app.session
                def buy(yes=True):
                    with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",return_value=item),patch(
                            "tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=yes):
                        app._buy_original_item(key)
                original=shopping(price)
                buy(False);require(app.session is original and not app.dirty,"cancelled purchase")
                buy_cancelled+=1
                buy();updated=app.session
                require(updated is not original and updated.player_state.character.fields["gold"]==0 and app.dirty
                        and len(updated.player_state.inventory)==1 and updated.world_flags==original.world_flags
                        and updated.player_position==q,"actual purchase transition")
                owned=updated.player_state.inventory[InventorySlot(0)]
                require(owned.template_id.value==item and dict(owned.view)==dict(row["ordinary_offers"][item].item_view),"actual owned template source")
                bought+=1
                save_key="npc-purchase-"+str(bought);facade.save_game(save_key,updated)
                require(facade.continue_game(save_key)==updated,"actual purchase persistence")
                short=shopping(price-1);buy();require(app.session is short and not app.dirty,"insufficient purchase")
                buy_short+=1
                full=shopping(price,{InventorySlot(i):replace(owned,slot=InventorySlot(i)) for i in range(15)})
                buy();require(app.session is full and not app.dirty,"full bag purchase")
                buy_full+=1
                stale_session=shopping(price);gate=pack.live_gate;obj=gate.additions.get(key)
                if obj is None:obj=expected_object(gate.seeds[key])
                live_registry=facade.coordinator.occupancy_registry
                def remove_during_buy(*_args,**_kwargs):
                    live_registry.remove(obj.object_id);return True
                try:
                    with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",return_value=item),patch(
                            "tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=remove_during_buy):
                        app._buy_original_item(key)
                    require(app.session is stale_session and not app.dirty,"stale purchase denied")
                finally:live_registry.upsert(obj)
                buy_stale+=1
            require(bought==buy_cancelled==buy_short==buy_full==buy_stale==len(qualified),"purchase acceptance extent")
            require(facade.coordinator.occupancy_registry.objects==before,"purchase did not change NPC occupancy")
            # A verified purchase adapter creates the exact owned-item fixture;
            # the receiving shop's independent whitelist and actual controller
            # then execute the sale, not a fabricated old item or player trip.
            from tools.stoneage_character_npc_sale_runtime import sale_quote
            sold=sale_cancelled=sale_cap=sale_stale=0
            sellers={k:r for k,r in pack.shops.items() if r.get("ordinary_sale_candidates")}
            require(bool(sellers),"no source-qualified ordinary sale")
            for key,row in sellers.items():
                item,(offer,price)=next(iter(row["ordinary_sale_candidates"].items()))
                p=MapPosition(row["floor"],row["x"],row["y"])
                q=next((MapPosition(p.floor_id,p.x+dx,p.y+dy) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))
                        if min(p.x+dx,p.y+dy)>=0 and facade.coordinator.topology.is_valid_position(
                            MapPosition(p.floor_id,p.x+dx,p.y+dy))),None)
                require(q is not None,"sale neighbor fixture")
                base=current.player_state;fields=dict(base.character.fields)
                fields.update(gold=100000000,transmigrations=0)
                fixture=replace(current,player_position=q,player_state=replace(base,
                    character=replace(base.character,fields=MappingProxyType(fields)),inventory={}))
                acquired=facade.purchase_reference_offer(fixture,offer)
                require(acquired.purchased and acquired.inventory_slot==0,"source-qualified owned fixture")
                owned=acquired.session.player_state
                def selling(gold):
                    f=dict(owned.character.fields);f["gold"]=gold
                    app.session=replace(acquired.session,player_state=replace(owned,
                        character=replace(owned.character,fields=MappingProxyType(f))))
                    app.npc_visible_keys={key};app.dirty=False
                    return app.session
                def sell_one(yes=True):
                    with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",return_value=1),patch(
                            "tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=yes):
                        app._sell_original_item(key)
                original=selling(0)
                require(sale_quote(original,row,0)==(item,offer.item_view["name"],price),"actual original sale quote")
                sell_one(False);require(app.session is original and not app.dirty,"cancelled sale")
                sale_cancelled+=1
                if price>=1000000:
                    # The actual wallet cap makes this particular offer
                    # ineligible for the test; do not bypass it.
                    sell_one();require(app.session is original and not app.dirty,"over-cap sale")
                    sale_cap+=1
                    continue
                sell_one();updated=app.session
                require(updated is not original and updated.player_state.character.fields["gold"]==price and app.dirty
                        and not updated.player_state.inventory and updated.world_flags==original.world_flags
                        and updated.player_position==q,"actual ordinary sale")
                sold+=1
                save_key="npc-sale-"+str(sold);facade.save_game(save_key,updated)
                require(facade.continue_game(save_key)==updated,"actual sale persistence")
                cap=selling(1000000-price);sell_one()
                require(app.session is cap and not app.dirty,"exact wallet cap rejected")
                sale_cap+=1
                stale_session=selling(0);gate=pack.live_gate;obj=gate.additions.get(key)
                if obj is None:obj=expected_object(gate.seeds[key])
                live_registry=facade.coordinator.occupancy_registry
                def remove_during_sale(*_args,**_kwargs):
                    live_registry.remove(obj.object_id);return True
                try:
                    with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",return_value=1),patch(
                            "tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=remove_during_sale):
                        app._sell_original_item(key)
                    require(app.session is stale_session and not app.dirty,"stale sale denied")
                finally:live_registry.upsert(obj)
                sale_stale+=1
            require(sold>0 and sale_stale==sold and sale_cancelled==sale_cap==len(sellers),"sale acceptance extent")
            require(facade.coordinator.occupancy_registry.objects==before,"sale did not change NPC occupancy")
            from tools.stoneage_character_npc_recordpoint_runtime import IDS,LAST
            from tools.stoneage_singleplayer_domain import InventoryItem,ItemTemplateId
            registered=record_cancelled=record_missing=record_revisited=record_stale=0
            points={k:r for k,r in pack.services.items() if r.get("record_disposition")=="qualified"}
            require(bool(points),"no qualified original record point")
            for key,row in points.items():
                p=MapPosition(row["floor"],row["x"],row["y"])
                q=next((MapPosition(p.floor_id,p.x+dx,p.y+dy) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))
                        if min(p.x+dx,p.y+dy)>=0 and facade.coordinator.topology.is_valid_position(
                            MapPosition(p.floor_id,p.x+dx,p.y+dy))),None)
                require(q is not None,"record point neighbor fixture")
                base=current.player_state;f=dict(base.character.fields);f.pop(IDS,None);f.pop(LAST,None)
                empty=replace(current,player_position=q,player_state=replace(base,
                    character=replace(base.character,fields=MappingProxyType(f)),inventory={}))
                app.npc_visible_keys={key};app.session=empty;app.dirty=False
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as confirmation:
                    app._register_original_point(key)
                    require(not confirmation.called and app.session is empty and not app.dirty,"missing material rejected")
                record_missing+=1
                inv={}
                for i,n in row["record_options"][0]:
                    for _ in range(n):
                        slot=InventorySlot(len(inv));inv[slot]=InventoryItem(slot,ItemTemplateId(i),row["record_items"][i])
                supplied=replace(empty,player_state=replace(empty.player_state,inventory=inv))
                app.session=supplied
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=False):
                    app._register_original_point(key)
                require(app.session is supplied and not app.dirty,"cancelled record point")
                record_cancelled+=1
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True):
                    app._register_original_point(key)
                updated=app.session;cfg=row["record_config"]
                require(updated is not supplied and app.dirty and not updated.player_state.inventory
                    and updated.player_state.character.fields[IDS]==[cfg["elder"]]
                    and updated.player_state.character.fields[LAST]==[cfg["elder"],*cfg["target"]]
                    and updated.player_position==q and updated.world_flags==supplied.world_flags
                    and updated.player_state.character.fields["gold"]==f["gold"],"actual record registration")
                registered+=1
                save_key="npc-record-"+str(registered);facade.save_game(save_key,updated)
                require(facade.continue_game(save_key)==updated,"record persistence")
                app.dirty=False
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True):
                    app._register_original_point(key)
                require(app.session is updated and not app.dirty,"revisit without second charge")
                record_revisited+=1
                app.session=supplied;gate=pack.live_gate;obj=gate.additions.get(key)
                if obj is None:obj=expected_object(gate.seeds[key])
                live_registry=facade.coordinator.occupancy_registry
                def remove_during_record(*_args,**_kwargs):
                    live_registry.remove(obj.object_id);return True
                try:
                    with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=remove_during_record):
                        app._register_original_point(key)
                    require(app.session is supplied and not app.dirty,"stale record denied")
                finally:live_registry.upsert(obj)
                record_stale+=1
            require(registered==record_cancelled==record_missing==record_revisited==record_stale==len(points),"record acceptance extent")
            require(facade.coordinator.occupancy_registry.objects==before,"record did not change NPC occupancy")
            from tools.stoneage_character_npc_petskill_learning import quote as skill_quote
            from tools.stoneage_singleplayer_domain import PetActor,PetSlot,EnemyVariantId,PetTemplateId
            trained=skill_cancelled=skill_short=skill_stale=skill_duplicate=0
            trainers={k:r for k,r in pack.services.items() if r.get("skillshop_offers")}
            require(bool(trainers),"actual skill table must produce qualified training offers")
            for key,row in trainers.items():
                i,(price,skill)=next(iter(row["skillshop_offers"].items()))
                variant,(temp,graphic,capacity)=next(iter(row["skillshop_pet_sources"].items()))
                p=MapPosition(row["floor"],row["x"],row["y"])
                q=next((MapPosition(p.floor_id,p.x+dx,p.y+dy) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))
                        if min(p.x+dx,p.y+dy)>=0 and facade.coordinator.topology.is_valid_position(
                            MapPosition(p.floor_id,p.x+dx,p.y+dy))),None)
                require(q is not None,"trainer neighbor fixture")
                pet=PetActor(PetSlot(0),EnemyVariantId(variant),PetTemplateId(temp),None,
                    MappingProxyType(dict(graphic_id=graphic,max_skill_slots=capacity,hp=10,name="CI fixture")),())
                base=current.player_state
                def training(gold):
                    f=dict(base.character.fields);f["gold"]=gold
                    app.session=replace(current,player_position=q,player_state=replace(base,
                        character=replace(base.character,fields=MappingProxyType(f)),pets={pet.slot:pet}))
                    app.dirty=False;app.npc_visible_keys={key}
                    return app.session
                def train(yes=True):
                    with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",return_value=1),patch(
                            "tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=yes):
                        app._learn_original_skill(key)
                initial=training(price)
                require(skill_quote(initial,row,0,i)==("available",price),"actual training price")
                train(False);require(app.session is initial and not app.dirty,"cancelled training")
                skill_cancelled+=1
                train();updated=app.session
                require(updated is not initial and updated.player_state.character.fields["gold"]==0 and app.dirty
                        and updated.player_state.pets[pet.slot].skills==(skill,)
                        and updated.player_state.pets[pet.slot].state==pet.state and updated.world_flags==initial.world_flags,
                        "actual skill learning")
                trained+=1
                save_key="npc-skill-"+str(trained);facade.save_game(save_key,updated)
                require(facade.continue_game(save_key)==updated,"actual skill persistence")
                require(skill_quote(updated,row,0,i)==("already_known",None),"duplicate skill denied");skill_duplicate+=1
                # The selector omits unaffordable offers. A different cheaper
                # skill may legitimately remain selectable at price-1.
                # Test the selected offer's quote and a wallet below every
                # positive offer, then assert no dialog can be opened.
                selected_short=training(price-1)
                require(skill_quote(selected_short,row,0,i)==("not_enough_gold",price),"selected skill affordability")
                cheapest=min(p for p,_ in row["skillshop_offers"].values())
                short=training(cheapest-1)
                require(all(skill_quote(short,row,0,sid)==("not_enough_gold",cost)
                            for sid,(cost,_) in row["skillshop_offers"].items()),"all offers unaffordable")
                with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger") as selector,patch(
                        "tools.stoneage_map_world_desktop.messagebox.askyesno") as confirmation:
                    app._learn_original_skill(key)
                    require(not selector.called and not confirmation.called and app.session is short and not app.dirty,
                            "insufficient training gold")
                skill_short+=1
                stale_session=training(price);gate=pack.live_gate;obj=gate.additions.get(key)
                if obj is None:obj=expected_object(gate.seeds[key])
                live_registry=facade.coordinator.occupancy_registry
                def remove_during_training(*_args,**_kwargs):
                    live_registry.remove(obj.object_id);return True
                try:
                    with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",return_value=1),patch(
                            "tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=remove_during_training):
                        app._learn_original_skill(key)
                    require(app.session is stale_session and not app.dirty,"stale trainer denied")
                finally:live_registry.upsert(obj)
                skill_stale+=1
            require(trained==skill_cancelled==skill_short==skill_stale==skill_duplicate==len(trainers),"training acceptance extent")
            require(facade.coordinator.occupancy_registry.objects==before,"training did not change NPC occupancy")
            from tools.stoneage_character_npc_pet_sale import quote as pet_quote
            pet_sold=pet_cancelled=pet_protected=pet_unknown=pet_stale=0
            petshops={k:r for k,r in pack.services.items() if r.get("pet_sale_sources")}
            require(bool(petshops),"actual pet shop source matches")
            for key,row in petshops.items():
                variant,(temp,graphic,capacity,rare)=next(iter(row["pet_sale_sources"].items()))
                p=MapPosition(row["floor"],row["x"],row["y"])
                q=next((MapPosition(p.floor_id,p.x+dx,p.y+dy) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))
                        if min(p.x+dx,p.y+dy)>=0 and facade.coordinator.topology.is_valid_position(
                            MapPosition(p.floor_id,p.x+dx,p.y+dy))),None)
                require(q is not None,"pet shop neighbor fixture")
                pet=PetActor(PetSlot(0),EnemyVariantId(variant),PetTemplateId(temp),None,
                    MappingProxyType(dict(graphic_id=graphic,max_skill_slots=capacity,hp=10,level=10,capture_level=5,
                                          fixed_loyalty=60,family_guardian=False,transmigrations=0)),())
                base=current.player_state
                fields=dict(base.character.fields);fields.update(gold=0,transmigrations=0,fixed_charm=40,battle_mode=0,ride_pet_slot=-1)
                initial=replace(current,player_position=q,player_state=replace(base,
                    character=replace(base.character,fields=MappingProxyType(fields)),pets={pet.slot:pet},default_pet_slot=pet.slot))
                app.session=initial;app.dirty=False;app.npc_visible_keys={key}
                reason,amount=pet_quote(initial,row,0);require(reason=="available","pet sale fixture quote")
                def sell_one(yes=True):
                    with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",return_value=1),patch(
                            "tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=yes):
                        app._sell_original_pet(key)
                sell_one(False);require(app.session is initial and not app.dirty,"pet sale cancelled");pet_cancelled+=1
                sell_one();updated=app.session
                require(updated is not initial and app.dirty and not updated.player_state.pets
                        and updated.player_state.default_pet_slot is None
                        and updated.player_state.character.fields["gold"]==amount
                        and updated.world_flags==initial.world_flags and updated.player_position==q,"actual pet sale")
                pet_sold+=1
                save_key="npc-pet-sale-"+str(pet_sold);facade.save_game(save_key,updated)
                require(facade.continue_game(save_key)==updated,"actual pet sale persistence")
                for changed,reason in ((dict(family_guardian=True),"protected_pet"),(dict(capture_level=None),"unknown_price_inputs")):
                    held_session=replace(initial,player_state=replace(initial.player_state,pets={pet.slot:replace(pet,state={**pet.state,**changed})}))
                    app.session=held_session;app.dirty=False
                    require(pet_quote(held_session,row,0)[0]==reason,"explicit protected or missing state")
                    with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger") as selector:
                        app._sell_original_pet(key)
                        require(not selector.called and app.session is held_session and not app.dirty,"held pet sale")
                    if reason=="protected_pet":pet_protected+=1
                    else:pet_unknown+=1
                app.session=initial;gate=pack.live_gate;obj=gate.additions.get(key)
                if obj is None:obj=expected_object(gate.seeds[key])
                live_registry=facade.coordinator.occupancy_registry
                def remove_during_pet_sale(*_args,**_kwargs):
                    live_registry.remove(obj.object_id);return True
                try:
                    with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",return_value=1),patch(
                            "tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=remove_during_pet_sale):
                        app._sell_original_pet(key)
                    require(app.session is initial and not app.dirty,"stale pet sale")
                finally:live_registry.upsert(obj)
                pet_stale+=1
            require(pet_sold==pet_cancelled==pet_protected==pet_unknown==pet_stale==len(petshops),"pet sale acceptance extent")
            require(facade.coordinator.occupancy_registry.objects==before,"pet sale did not mutate NPC registry")
            from tools.stoneage_character_npc_pet_boarding import policy_options,fee,FIELD,boarding_choices
            boarded=returned=boarding_cancelled=boarding_stale=0
            boarding_shops={k:r for k,r in pack.services.items() if r.get("pet_boarding_sources")}
            require(len(boarding_shops)==5,"actual original pool flag scope")
            for key,row in boarding_shops.items():
                variant,(temp,graphic,capacity)=next(iter(row["pet_boarding_sources"].items()))
                p=MapPosition(row["floor"],row["x"],row["y"])
                q=next((MapPosition(p.floor_id,p.x+dx,p.y+dy)
                        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))
                        if min(p.x+dx,p.y+dy)>=0 and facade.coordinator.topology.is_valid_position(
                            MapPosition(p.floor_id,p.x+dx,p.y+dy))),None)
                require(q is not None,"boarding neighbor fixture")
                pet=PetActor(PetSlot(0),EnemyVariantId(variant),PetTemplateId(temp),None,
                    MappingProxyType(dict(graphic_id=graphic,max_skill_slots=capacity,hp=10,level=10,
                                          family_guardian=False,exp=7)),())
                base=current.player_state
                fields=dict(base.character.fields);fields.update(gold=3000,level=10,battle_mode=0,ride_pet_slot=-1)
                fields.pop(FIELD,None)
                initial=replace(current,player_position=q,player_state=replace(base,
                    character=replace(base.character,fields=MappingProxyType(fields)),pets={pet.slot:pet},default_pet_slot=pet.slot))
                options=policy_options(initial,row)
                require(len(options)==4,"explicit four policy alternatives")
                for n,policy in enumerate(options,1):
                    charge=fee(row["petshop_config"],10,policy)
                    app.session=initial;app.dirty=False;app.npc_visible_keys={key}
                    def board(yes=True):
                        with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",side_effect=(n,1)),patch(
                                "tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=yes):
                            app._board_original_pet(key)
                    board(False);require(app.session is initial and not app.dirty,"boarding cancellation")
                    boarding_cancelled+=1
                    board();stored=app.session
                    require(stored is not initial and app.dirty and not stored.player_state.pets
                            and stored.player_state.default_pet_slot is None
                            and stored.player_state.character.fields["gold"]==3000-charge
                            and policy_options(stored,row)==(policy,),"actual explicit boarding")
                    boarded+=1
                    save_key="npc-board-"+str(boarded);facade.save_game(save_key,stored)
                    app.session=facade.continue_game(save_key)
                    require(app.session==stored and len(boarding_choices(app.session,row,policy))==1,"boarded snapshot persistence")
                    app.dirty=False
                    with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",return_value=1),patch(
                            "tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True):
                        app._board_original_pet(key)
                    restored=app.session
                    require(restored.player_state.pets[pet.slot]==pet and restored.player_state.character.fields["gold"]==3000-charge
                            and FIELD not in restored.player_state.character.fields and restored.player_state.default_pet_slot is None
                            and restored.player_position==q and restored.world_flags==initial.world_flags and app.dirty,"actual free retrieval")
                    returned+=1
                    save_key="npc-return-"+str(returned);facade.save_game(save_key,restored)
                    require(facade.continue_game(save_key)==restored,"retrieval persistence")
                    app.session=initial;app.dirty=False
                    gate=pack.live_gate;obj=gate.additions.get(key)
                    if obj is None:obj=expected_object(gate.seeds[key])
                    live_registry=facade.coordinator.occupancy_registry
                    def remove_during_boarding(*_args,**_kwargs):
                        live_registry.remove(obj.object_id);return True
                    try:
                        with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",side_effect=(n,1)),patch(
                                "tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=remove_during_boarding):
                            app._board_original_pet(key)
                        require(app.session is initial and not app.dirty,"stale boarding denied")
                    finally:live_registry.upsert(obj)
                    boarding_stale+=1
            require(boarded==returned==boarding_cancelled==boarding_stale==20,"boarding reference acceptance extent")
            require(facade.coordinator.occupancy_registry.objects==before,"boarding did not mutate NPC registry")
            from tools.stoneage_map_world_floor40_paid_return import PaidReturnReference,FEE
            app.paid_return=PaidReturnReference.from_original(npc)
            paid_routes={k:r for k,r in pack.warps.items() if r.get("paid_return_site") is not None}
            require(0<len(paid_routes)<=3,"original live paid return binding extent")
            warp_done=warp_cancelled=warp_short=warp_stale=warp_far=0
            # Actual dispatch reads the real source and destination map
            # viewport data. The isolated neighbor and wallet are fixtures;
            # render is mocked because this joint smoke has no map renderer.
            for key,row in paid_routes.items():
                xy=row["paid_return_site"];target=MapPosition(*row["paid_return_target"])
                q=next((MapPosition(40,xy[0]+dx,xy[1]+dy)
                        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))
                        if min(xy[0]+dx,xy[1]+dy)>=0 and facade.coordinator.topology.is_valid_position(
                            MapPosition(40,xy[0]+dx,xy[1]+dy))),None)
                require(q is not None,"paid return neighbor fixture")
                base=current.player_state
                def return_fixture(gold,position=q):
                    f=dict(base.character.fields);f["gold"]=gold
                    app.session=replace(current,player_position=position,player_state=replace(base,
                        character=replace(base.character,fields=MappingProxyType(f))))
                    app.dirty=False;app.ready=True;app.npc_visible_keys={key}
                    app.frame_receipt={};app._pending_move=None
                    return app.session
                initial=return_fixture(FEE)
                require(app._bound_paid_return_site(key)==xy,"actual source-qualified return")
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=False),patch.object(app,"render") as render:
                    app._paid_return_dialogue(npc_key=key)
                    require(not render.called and app.session is initial and not app.dirty,"cancelled return")
                warp_cancelled+=1
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True),patch.object(app,"render",return_value=True) as render:
                    app._paid_return_dialogue(npc_key=key)
                    updated=app.session
                    require(render.call_count==1 and updated is not initial and app.dirty and
                            updated.player_position==target and updated.player_state.character.fields["gold"]==0
                            and updated.world_flags==initial.world_flags,"actual source-bound paid return")
                expected_fields=dict(initial.player_state.character.fields);expected_fields["gold"]=0
                require(updated.player_state==replace(initial.player_state,character=replace(
                    initial.player_state.character,fields=MappingProxyType(expected_fields))),"return other state unchanged")
                warp_done+=1
                save_key="npc-paid-return-"+str(warp_done);facade.save_game(save_key,updated)
                require(facade.continue_game(save_key)==updated,"return position and wallet persistence")
                short=return_fixture(FEE-1)
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True),patch.object(app,"render") as render:
                    app._paid_return_dialogue(npc_key=key)
                    require(not render.called and app.session is short and not app.dirty,"short funds return denied")
                warp_short+=1
                far=return_fixture(FEE,current.player_position)
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as confirmation:
                    app._paid_return_dialogue(npc_key=key)
                    require(not confirmation.called and app.session is far and not app.dirty,"nonadjacent return denied")
                warp_far+=1
                warp_stale_session=return_fixture(FEE);gate=pack.live_gate;obj=gate.additions.get(key)
                if obj is None:obj=expected_object(gate.seeds[key])
                live_registry=facade.coordinator.occupancy_registry
                def remove_during_return(*_args,**_kwargs):
                    live_registry.remove(obj.object_id);return True
                try:
                    with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=remove_during_return),patch.object(app,"render") as render:
                        app._paid_return_dialogue(npc_key=key)
                        require(not render.called and app.session is warp_stale_session and not app.dirty,"stale paid return denied")
                finally:live_registry.upsert(obj)
                warp_stale+=1
            require(warp_done==warp_cancelled==warp_short==warp_stale==warp_far==len(paid_routes),"paid return acceptance extent")
            require(facade.coordinator.occupancy_registry.objects==before,"return did not mutate NPC registry")
            from tools.stoneage_character_npc_warp_reference import level_quote
            level_done=level_cancelled=level_denied=level_stale=level_far=level_invalid=level_full_domain=0
            level_routes={k:r for k,r in pack.warps.items() if r.get("level_route") is not None}
            require(len(level_routes)==24 and len(level_routes)==summary["level_warp_source"]["bound_live_npc_routes"],"live original level route extent")
            for key,row in level_routes.items():
                cfg=row["level_route"];target=MapPosition(*cfg["target"])
                p=MapPosition(row["floor"],row["x"],row["y"])
                q=next((MapPosition(p.floor_id,p.x+dx,p.y+dy) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))
                        if min(p.x+dx,p.y+dy)>=0 and facade.coordinator.topology.is_valid_position(
                            MapPosition(p.floor_id,p.x+dx,p.y+dy))),None)
                require(q is not None,"level route neighbor fixture")
                base=current.player_state
                def level_fixture(level,position=q):
                    f=dict(base.character.fields);f["level"]=level
                    app.session=replace(current,player_position=position,player_state=replace(base,
                        character=replace(base.character,fields=MappingProxyType(f))))
                    app.ready=True;app.dirty=False;app.npc_visible_keys={key}
                    app.frame_receipt={};app._pending_move=None
                    return app.session
                yes=next(n for n in range(1,cfg["maxlevel"]+1) if level_quote(level_fixture(n),row)=="AVAILABLE")
                no=next((n for n in range(1,cfg["maxlevel"]+1) if level_quote(level_fixture(n),row)=="LEVEL_DENIED"),None)
                require((no is None)==(cfg["allowed_level_count"]==cfg["maxlevel"]),"original level domain classification")
                if cfg.get("source_kind") in ("EXACT_10202_NEGATIVE_FREE_REFERENCE","EXACT_BATCH_NEGATIVE_FREE_REFERENCE"):
                    threshold=cfg["operand"]
                    require(yes==threshold+1 and level_quote(level_fixture(160),row)=="AVAILABLE",
                            "original negative-level allowed boundary")
                    if threshold:
                        require(no==1 and level_quote(level_fixture(threshold),row)=="LEVEL_DENIED",
                                "original negative-level refused boundary")
                        denied_boundary=level_fixture(threshold)
                        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as confirm:
                            app._level_original_warp(key)
                            require(not confirm.called and app.session is denied_boundary and not app.dirty,
                                    "original negative-level controller denial")
                initial=level_fixture(yes)
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=False),patch.object(app,"render") as render:
                    app._level_original_warp(key)
                    require(not render.called and app.session is initial and not app.dirty,"level warp cancellation")
                level_cancelled+=1
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True),patch.object(app,"render") as render:
                    app._level_original_warp(key)
                    updated=app.session
                    require(render.call_count==1 and updated.player_position==target and app.dirty
                            and updated.player_state==initial.player_state and updated.world_flags==initial.world_flags,
                            "actual level warp dispatch")
                level_done+=1
                save_key="npc-level-warp-"+str(level_done);facade.save_game(save_key,updated)
                require(facade.continue_game(save_key)==updated,"level warp position persistence")
                if no is not None:
                    denied_level_session=level_fixture(no)
                    with patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as confirm:
                        app._level_original_warp(key)
                        require(not confirm.called and app.session is denied_level_session and not app.dirty,"original level predicate denied")
                    level_denied+=1
                else:
                    level_full_domain+=1
                    require(all(level_quote(level_fixture(n),row)=="AVAILABLE" for n in range(1,cfg["maxlevel"]+1)),
                            "all legal levels satisfy original predicate")
                for invalid in (0,cfg["maxlevel"]+1,True):
                    invalid_level_session=level_fixture(invalid)
                    require(level_quote(invalid_level_session,row)=="UNKNOWN_LEVEL","invalid level quote denied")
                    with patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as confirm:
                        app._level_original_warp(key)
                        require(not confirm.called and app.session is invalid_level_session and not app.dirty,"invalid level controller denied")
                    level_invalid+=1
                far_session=level_fixture(yes,p)
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as confirm:
                    app._level_original_warp(key)
                    require(not confirm.called and app.session is far_session and not app.dirty,"same cell level warp denied")
                level_far+=1
                level_stale_session=level_fixture(yes);gate=pack.live_gate;obj=gate.additions.get(key)
                if obj is None:obj=expected_object(gate.seeds[key])
                live_registry=facade.coordinator.occupancy_registry
                def remove_during_level(*_args,**_kwargs):
                    live_registry.remove(obj.object_id);return True
                try:
                    with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=remove_during_level),patch.object(app,"render") as render:
                        app._level_original_warp(key)
                        require(not render.called and app.session is level_stale_session and not app.dirty,"stale level warp denied")
                finally:live_registry.upsert(obj)
                level_stale+=1
            require(level_done==level_cancelled==level_far==level_stale==len(level_routes) and
                    level_denied+level_full_domain==len(level_routes) and level_invalid==3*len(level_routes),"level warp acceptance extent")
            require(facade.coordinator.occupancy_registry.objects==before,"level warp did not mutate NPC registry")
            from tools.stoneage_character_npc_warp_reference import multiplier_quote,dispatch_multiplier
            mult_done=mult_cancelled=mult_short=mult_stale=mult_far=mult_invalid=0
            mult={k:r for k,r in pack.warps.items() if r.get("multiplier_route") is not None}
            require(len(mult)==2,"multiplier live extent")
            for key,row in mult.items():
                cfg=row["multiplier_route"];p=MapPosition(row["floor"],row["x"],row["y"])
                q=next((MapPosition(p.floor_id,p.x+dx,p.y+dy) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))
                        if min(p.x+dx,p.y+dy)>=0 and facade.coordinator.topology.is_valid_position(
                            MapPosition(p.floor_id,p.x+dx,p.y+dy))),None)
                require(q is not None,"multiplier neighbor fixture")
                base=current.player_state
                def mult_fixture(n,gold,position=q):
                    fields=dict(base.character.fields);fields.update(level=n,gold=gold)
                    app.session=replace(current,player_position=position,player_state=replace(base,
                        character=replace(base.character,fields=MappingProxyType(fields))))
                    app.ready=True;app.dirty=False;app.npc_visible_keys={key};app.frame_receipt={};app._pending_move=None
                    return app.session
                for n in (1,80,160):
                    fee=n*5;initial=mult_fixture(n,fee)
                    require(multiplier_quote(initial,row)==("AVAILABLE",fee),"original fee quote")
                    require(dispatch_multiplier(facade,initial,row,confirmed=True,expected_fee=fee+1)==
                            (initial,"QUOTE_CHANGED",0),"changed quote rejected")
                    with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=False),patch.object(app,"render") as render:
                        app._multiplier_original_warp(key)
                        require(not render.called and app.session is initial and not app.dirty,"multiplier cancelled")
                    mult_cancelled+=1
                    with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True),patch.object(app,"render") as render:
                        app._multiplier_original_warp(key);updated=app.session
                        fields=dict(initial.player_state.character.fields);fields["gold"]=0
                        require(render.call_count==1 and app.dirty and updated.player_position==MapPosition(*cfg["target"])
                                and updated.player_state==replace(initial.player_state,character=replace(
                                    initial.player_state.character,fields=MappingProxyType(fields)))
                                and updated.world_flags==initial.world_flags,"multiplier paid transaction")
                    mult_done+=1
                    save_key="npc-multiplier-"+str(mult_done);facade.save_game(save_key,updated)
                    require(facade.continue_game(save_key)==updated,"multiplier save readback")
                    short=mult_fixture(n,fee-1)
                    with patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as confirm:
                        app._multiplier_original_warp(key)
                        require(not confirm.called and app.session is short and not app.dirty,"multiplier insufficient")
                    mult_short+=1
                for n,g in ((0,800),(161,800),(True,800),(1,-1),(1,True)):
                    invalid=mult_fixture(n,g)
                    with patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as confirm:
                        app._multiplier_original_warp(key)
                        require(not confirm.called and app.session is invalid and not app.dirty,"invalid multiplier state")
                    mult_invalid+=1
                far=mult_fixture(1,5,p)
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as confirm:
                    app._multiplier_original_warp(key)
                    require(not confirm.called and app.session is far and not app.dirty,"multiplier same cell")
                mult_far+=1
                initial=mult_fixture(1,5);gate=pack.live_gate;obj=gate.additions.get(key)
                if obj is None:obj=expected_object(gate.seeds[key])
                registry=facade.coordinator.occupancy_registry
                def remove_during_multiplier(*_args,**_kwargs):
                    registry.remove(obj.object_id);return True
                try:
                    with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=remove_during_multiplier),patch.object(app,"render") as render:
                        app._multiplier_original_warp(key)
                        require(not render.called and app.session is initial and not app.dirty,"multiplier stale source")
                finally:registry.upsert(obj)
                mult_stale+=1
            require(mult_done==mult_cancelled==mult_short==6 and mult_invalid==10 and mult_far==mult_stale==2
                    and facade.coordinator.occupancy_registry.objects==before,"multiplier acceptance extent")
            from tools.stoneage_character_npc_wallet117_reference import wallet117_quote,dispatch_wallet117
            wallets={k:r for k,r in pack.warps.items() if r.get("wallet117_reference") is True}
            require(len(wallets)==1,"wallet117 live extent")
            key,row=next(iter(wallets.items()));p=MapPosition(row["floor"],row["x"],row["y"])
            q=next((MapPosition(p.floor_id,p.x+dx,p.y+dy) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))
                    if min(p.x+dx,p.y+dy)>=0 and facade.coordinator.topology.is_valid_position(
                        MapPosition(p.floor_id,p.x+dx,p.y+dy))),None)
            require(q is not None,"wallet117 neighbor fixture")
            base=current.player_state
            def wallet_fixture(gold,trans=0,position=q):
                fields=dict(base.character.fields);fields.update(gold=gold,transmigrations=trans)
                app.session=replace(current,player_position=position,player_state=replace(base,
                    character=replace(base.character,fields=MappingProxyType(fields))))
                app.ready=True;app.dirty=False;app.npc_visible_keys={key};app.frame_receipt={};app._pending_move=None
                return app.session
            wallet_done=wallet_cancelled=wallet_invalid=wallet_far=wallet_stale=0
            for gold,trans in ((0,0),(1,0),(9,0),(10,0),(11,0),(100,0),(1000000,0),(10000000,5)):
                initial=wallet_fixture(gold,trans)
                fee=gold if gold<10 else gold*9//10
                target=(117,225,13) if not gold else (110,23,27)
                terms=(fee,target)
                require(wallet117_quote(initial,row)==("AVAILABLE",terms),"wallet117 exact quote")
                require(dispatch_wallet117(facade,initial,row,confirmed=True,expected_terms=(fee+1,target))==
                        (initial,"QUOTE_CHANGED",0),"wallet117 changed quote")
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=False),patch.object(app,"render") as render:
                    app._wallet117_original_warp(key)
                    require(not render.called and app.session is initial and not app.dirty,"wallet117 cancelled")
                wallet_cancelled+=1
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True),patch.object(app,"render") as render:
                    app._wallet117_original_warp(key);updated=app.session
                    fields=dict(initial.player_state.character.fields);fields["gold"]=gold-fee
                    require(render.call_count==1 and app.dirty and updated.player_position==MapPosition(*target)
                            and updated.player_state==replace(initial.player_state,character=replace(
                                initial.player_state.character,fields=MappingProxyType(fields)))
                            and updated.world_flags==initial.world_flags,"wallet117 transaction")
                wallet_done+=1
                save_key="npc-wallet117-"+str(wallet_done);facade.save_game(save_key,updated)
                require(facade.continue_game(save_key)==updated,"wallet117 save readback")
            for gold,trans in ((True,0),(-1,0),(1000001,0),(1,None),(1,6)):
                invalid=wallet_fixture(gold,trans)
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as confirm:
                    app._wallet117_original_warp(key)
                    require(not confirm.called and app.session is invalid and not app.dirty,"wallet117 invalid state")
                wallet_invalid+=1
            far=wallet_fixture(1,0,p)
            with patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as confirm:
                app._wallet117_original_warp(key)
                require(not confirm.called and app.session is far and not app.dirty,"wallet117 same cell")
            wallet_far+=1
            initial=wallet_fixture(10);gate=pack.live_gate;obj=gate.additions.get(key)
            if obj is None:obj=expected_object(gate.seeds[key])
            registry=facade.coordinator.occupancy_registry
            def remove_during_wallet(*_args,**_kwargs):
                registry.remove(obj.object_id);return True
            try:
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=remove_during_wallet),patch.object(app,"render") as render:
                    app._wallet117_original_warp(key)
                    require(not render.called and app.session is initial and not app.dirty,"wallet117 stale source")
            finally:registry.upsert(obj)
            wallet_stale+=1
            require(wallet_done==wallet_cancelled==8 and wallet_invalid==5 and wallet_far==wallet_stale==1
                    and facade.coordinator.occupancy_registry.objects==before,"wallet117 acceptance extent")
            from tools.stoneage_character_npc_random_region_map_gate import audit as region_audit
            region_report=region_audit(facade,pack,npc)
            region_visual=None;stable_region_reference=None
            if random_assets is not None:
                from tools.stoneage_character_npc_random_region_isolated_visual import smoke as region_smoke
                region_visual=region_smoke(facade,pack,app.canvas,app.size,region_report,*random_assets)
                from tools.stoneage_character_npc_random_region_stable_reference import smoke_reference
                stable_region_reference=smoke_reference(facade,pack,app.canvas,app.size,npc,random_assets)
            static_reference=None
            if static_assets is not None:
                from tools.stoneage_character_npc_static_direction_reference import smoke_static
                static_reference=smoke_static(facade,pack,app.canvas,app.size,npc,server,static_assets,random_assets)
            raw8_reference=None
            if raw8_assets is not None:
                stage("combined animation and shared visuals")
                from tools.stoneage_character_npc_raw8_combined_reference import smoke_raw8
                raw8_reference=smoke_raw8(facade,pack,app.canvas,app.size,npc,server,*raw8_assets,static_assets,random_assets)
            root.update_idletasks()
        finally:
            root.destroy()
        require(type(stale) is int and stale==24 and type(held) is int and held==15,
                "prior module report counters must remain original integer counts")
        return dict(schema="stoneage.character-npc.unified-reference.r1",**summary,
                    random_region_map_gate=region_report,random_region_isolated_visual=region_visual,random_region_stable_reference=stable_region_reference,static_direction_reference=static_reference,raw8_combined_reference=raw8_reference,
                    actual_shared_appearance_visuals=shared_drawn,shared_appearance_removed_source_rejections=shared_denied,
                    actual_tk_function_windows=sum(actual[n] for n in COUNTS),
                    text_modal_payload_checks=actual["texts"],held_text_preview_modal_checks=len(pack.held_text_preview_keys),interaction_counts=dict(actual),
                    actual_canvas_registered_tags=(1859 if pack.generation_graphics is not None else 1796)+(2 if pack.template_visual_keys else 0)+len(pack.additive_service_keys)+len(pack.held_text_preview_keys),removed_or_same_cell_rejections=denied,
                    actual_live_visuals=bound,held=held,actual_birth_walk_save_round_trips=len(births),
                    generation_removed_visual_rejections=generation_denied-len(pack.template_visual_keys)-len(pack.additive_visual_keys),
                    additive_removed_visual_rejections=len(pack.additive_visual_keys),
                    template_removed_visual_rejections=len(pack.template_visual_keys),
                    actual_full_map_scene_verified=False,all_npc_walk_routes_verified=False,
                    camera_position_fixtures=True,original_modal_render_verified=False,
                    service_execution=True,paid_return_save_round_trips=warp_done,paid_return_cancelled=warp_cancelled,
                    paid_return_insufficient=warp_short,paid_return_stale_denied=warp_stale,paid_return_nonadjacent_denied=warp_far,
                    paid_return_actual_map_viewport_reads=True,paid_return_render_mocked=True,paid_return_neighbor_wallet_fixtures=True,
                    wallet117_warp_save_round_trips=wallet_done,wallet117_warp_cancelled=wallet_cancelled,
                    wallet117_warp_invalid_state=wallet_invalid,wallet117_warp_same_cell_denied=wallet_far,
                    wallet117_warp_stale_denied=wallet_stale,wallet117_warp_render_mocked=True,
                    wallet117_warp_actual_map_viewport_reads=True,
                    multiplier_warp_save_round_trips=mult_done,multiplier_warp_cancelled=mult_cancelled,
                    multiplier_warp_insufficient=mult_short,multiplier_warp_invalid_state=mult_invalid,
                    multiplier_warp_stale_denied=mult_stale,multiplier_warp_same_cell_denied=mult_far,
                    multiplier_warp_render_mocked=True,multiplier_warp_actual_map_viewport_reads=True,
                    level_warp_save_round_trips=level_done,level_warp_cancelled=level_cancelled,level_warp_predicate_denied=level_denied,
                    level_warp_same_cell_denied=level_far,level_warp_stale_denied=level_stale,
                    level_warp_invalid_level_denied=level_invalid,level_warp_full_legal_domain_routes=level_full_domain,
                    level_warp_actual_map_viewport_reads=True,level_warp_render_mocked=True,level_warp_level_neighbor_fixtures=True,
                    mp_recovery_paid_round_trips=paid,mp_recovery_free_transitions=free,
                    mp_recovery_cancelled=cancelled,mp_recovery_insufficient_funds=insufficient,
                    mp_recovery_stale_source_denied=stale,mp_recovery_damaged_state_fixtures=True,
                    hp_or_pet_recovery_enabled=False,ordinary_purchase_shops=bought,
                    ordinary_purchase_offers=sum(len(r['ordinary_offers']) for r in qualified.values()),
                    ordinary_purchase_save_round_trips=bought,ordinary_purchase_cancelled=buy_cancelled,
                    ordinary_purchase_insufficient=buy_short,ordinary_purchase_full_bag=buy_full,
                    ordinary_purchase_stale_denied=buy_stale,special_purchase_enabled=False,sale_enabled=True,
                    ordinary_sale_candidate_shops=len(sellers),ordinary_sale_candidate_pairs=sum(len(r['ordinary_sale_candidates']) for r in sellers.values()),
                    ordinary_sale_save_round_trips=sold,ordinary_sale_cancelled=sale_cancelled,
                    ordinary_sale_wallet_cap_denied=sale_cap,ordinary_sale_stale_denied=sale_stale,special_sale_enabled=False,
                    recordpoint_registration_round_trips=registered,recordpoint_cancelled=record_cancelled,
                    recordpoint_missing_material_denied=record_missing,recordpoint_free_revisits=record_revisited,
                    recordpoint_stale_denied=record_stale,recordpoint_material_fixtures=True,recordpoint_return_enabled=False,
                    petskill_learning_round_trips=trained,petskill_learning_cancelled=skill_cancelled,
                    petskill_learning_insufficient=skill_short,petskill_learning_stale_denied=skill_stale,
                    petskill_learning_duplicate_denied=skill_duplicate,petskill_owned_pet_fixtures=True,
                    petskill_effects_enabled=False,pet_capture_enabled=False,
                    pet_sale_round_trips=pet_sold,pet_sale_cancelled=pet_cancelled,pet_sale_protected_denied=pet_protected,
                    pet_sale_missing_inputs_denied=pet_unknown,pet_sale_stale_denied=pet_stale,
                    pet_sale_explicit_state_fixtures=True,pet_boarding_enabled=True,pet_boarding_reference_only=True,
                    pet_boarding_original_deployment_verified=False,pet_boarding_round_trips=boarded,
                    pet_retrieval_round_trips=returned,pet_boarding_cancelled=boarding_cancelled,
                    pet_boarding_stale_denied=boarding_stale,pet_boarding_state_fixtures=True,
                    item_effects_enabled=False,combat_enabled=False,quest_unlocked=False,
                    user_save_modified=False,raw_assets_published=False)

def main():
    import sys
    frozen=getattr(sys,"frozen",False)
    if frozen:print("NPC_JOINT: parse input",flush=True)
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data"):
        p.add_argument("--"+k,type=Path,required=True)
    for k in ('random-graphic-report','random-real','random-palette'):p.add_argument('--'+k,type=Path)
    p.add_argument('--static-direction-report',type=Path)
    p.add_argument('--raw8-spr-index',type=Path)
    p.add_argument('--raw8-spr',type=Path)
    a=p.parse_args();pack=NpcVisualPack(a.pack)
    optional=(a.random_graphic_report,a.random_real,a.random_palette)
    require(all(v is None for v in optional) or all(v is not None for v in optional),'complete random visual fixture assets')
    random_assets=(a.random_graphic_report,a.adrn,a.random_real,a.random_palette) if all(optional) else None
    require(a.static_direction_report is None or random_assets is not None,'complete private static reference assets')
    static_assets=(a.static_direction_report,a.adrn,a.random_real,a.random_palette) if a.static_direction_report else None
    raw8_assets=None
    if a.raw8_spr_index or a.raw8_spr:
        require(a.raw8_spr_index and a.raw8_spr and static_assets and random_assets,"complete combined raw8 private resources")
        from tools.stoneage_character_npc_raw8_fallback_complete_visual import prepare
        if frozen:print("NPC_JOINT: qualify raw8 materials against accepted replay",flush=True)
        raw8_assets=(a.client,prepare(a.client.parent,a.npc,a.adrn,a.random_real,a.random_palette,a.raw8_spr_index,a.raw8_spr,execute_selector=not frozen))
        if frozen:print("NPC_JOINT: raw8 materials qualified",flush=True)
    try:
        if frozen:print("NPC_JOINT: construct source stack",flush=True)
        result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
            include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
            owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
            inspect_stack=lambda s:joint_smoke(apply_expansion_admissions(s,a.server/"mapwarp.txt"),
                pack,a.npc,a.server,a.setup,a.itemset,a.activity,a.data,random_assets=random_assets,static_assets=static_assets,raw8_assets=raw8_assets))
        print(json.dumps(result["runtime_viewport"],sort_keys=True))
    finally:pack.close()
if __name__=="__main__":main()
