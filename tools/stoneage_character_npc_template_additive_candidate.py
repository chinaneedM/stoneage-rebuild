"""Isolated 29 template placement candidates, with explicit provisional collision policy.
Never equate a fixture with original native behavior or production admission.
"""
import argparse,json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from tools.stoneage_character_npc_world_census import require,read,PINS,indexed
from tools.stoneage_character_npc_visual_layer import NpcVisualPack,exact
from tools.stoneage_character_npc_unified_reference import facade_from_stack,bind,attach,load_texts,load_functions,stack_run,apply_expansion_admissions
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_character_npc_generation_reuse_candidate import visual_row
from tools.stoneage_character_npc_template_placement_preflight import source_shape
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_map_world_shop import SHOP

ROLE_COUNTS={"npcgen_mugon":2,"npcgen_quiz":21,"transman":6}
INIT_SHA="f49c9b682d8f9f6fe30c4b133d76f4f36ed54d2d1b3a29c610116469c2c4c537"

def digest(raw):return sha256(raw).hexdigest()

def candidate_rows(placement):
    rows=[r for r in placement["rows"] if r["occupancy_status"]=="GEOMETRY_CLEAR_ROLE_PENDING"]
    require(len(rows)==29 and Counter(r["template_token"] for r in rows)==ROLE_COUNTS,"exact remaining template scope")
    require(all(not r["exact_seed_reuse_candidate"] and not r["other_source_keys"]
                and not r["active_warp"] and not r["occupant_count"]
                and r["qualified_neighbor_count"]>0 and not r["direct_callback_keys"] for r in rows),"exact geometry preflight")
    return rows

def candidate_rule(role):
    require(role in ROLE_COUNTS,"unqualified provisional role")
    return SimpleNamespace(initial_overable=True)

def smoke(stack,pack,npc,server,setup,itemset,activity,data,init):
    import tkinter as tk
    require(init["registered_roles"]==5 and init["new_runtime_admissions"]==0 and not init["native_overability_verified"]
            and all(not r["flag_calls"] and not r["indirect_calls"] for r in init["roles"].values()),"exact static init evidence only")
    require(pack.template_graphics is not None,"accepted expanded template private pack")
    placement=pack.template_placement
    rows=candidate_rows(placement)
    index=read(next(iter(PINS)));source=indexed(index["create_rows"]);files={r[0]:r for r in index["source_files"]}
    pairs={(r["graphic"],r["direction"]):r for r in pack.template_graphics["pairs"]}
    with TemporaryDirectory(prefix="stoneage-template-additive-") as tmp:
        facade=facade_from_stack(stack,SimpleNamespace(npc_dir=npc,saves=Path(tmp)))
        bind(pack,npc,server,lambda:facade.coordinator.occupancy_registry)
        pack.texts,_=load_texts(npc,pack.rows,expanded=True,boards=True)
        attach(facade,pack)
        summary=load_functions(facade,pack,npc,setup,itemset,activity,enemy_data=data)
        facade.new_game(1);registry=facade.coordinator.occupancy_registry;baseline=dict(registry.objects)
        require(len(baseline)==4271 and summary["admitted"]==1972 and summary["interactive"]==1859,"current unified baseline")
        initial=tuple(facade.initial_reference_objects);oldgate=dict(pack.live_gate.additions)
        oldfloors={k:list(v) for k,v in pack.by_floor.items()}
        reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5)),*(o.position for o in initial)}
        profile=SimpleNamespace(rule_for_functionset=candidate_rule)
        additions={};visuals={};results=[];known={tuple(v["key"]) for v in pack.rows}
        for row in rows:
            key=tuple(row["key"]);ref,ordinal=key;s=source[key]
            require(key not in known and key not in oldgate,"disjoint new template source")
            p=owner_path(Path(npc).resolve(),ref);raw=p.read_bytes();f=files[ref]
            require((len(raw),digest(raw))==(f[1],f[2]) and digest(raw[s[2]:s[3]])==s[4]==row["block_sha256"],"exact original source")
            shape=source_shape(list(iter_blocks(p))[ordinal])
            require(all(row[k]==v for k,v in shape.items()),"exact original template shape")
            v=visual_row(dict(row,graphic_status="PAIR_REUSABLE_STRICT",role=row["template_token"]),
                         pairs[(row["graphic"],row["direction"])],pack.images)
            status,obj=qualification(v,facade.coordinator.topology,registry,stack.collision_router,reserved,profile)
            if obj is not None:
                require(obj.object_id not in baseline and obj.overable,"provisional additive identity")
                reserved.add(obj.position);additions[key]=obj;visuals[key]=v
            results.append(dict(key=list(key),template_token=row["template_token"],name_status=row["name_status"],status=status))
        require(len(results)==29 and registry.objects==baseline,"unchanged qualification baseline")
        root=tk.Tk();root.withdraw();canvas=tk.Canvas(root,width=960,height=640);canvas.pack()
        drawn=removed=saves=0
        try:
            facade.initial_reference_objects=initial+tuple(additions.values());pack.live_gate.additions={**oldgate,**additions}
            for v in visuals.values():pack.by_floor[v["floor"]].append(v)
            for i in range(1,5):
                session=facade.new_game(i);live=dict(facade.coordinator.occupancy_registry.objects)
                require(session.player_position==stack.create_fresh_start(i).position and len(live)==len(baseline)+len(additions)
                        and all(live.get(k)==v for k,v in baseline.items()),"unchanged existing occupancy and birth")
                require(all(pack.source_present(k) for k in additions),"exact temporary references")
                facade.save_game("template-additive",session)
                require(facade.continue_game("template-additive")==session and facade.coordinator.occupancy_registry.objects==live,"temporary save readback")
                saves+=1
            for key,obj in additions.items():
                p=obj.position;rect=(p.x,p.y,p.x,p.y);canvas.delete("all")
                require(pack.draw(canvas,p,rect,(960,640))==[key],"actual original Tk reference")
                items=canvas.find_withtag("npc_original_visual_reference")
                require(len(items)==1 and set(canvas.gettags(items[0]))<={"npc_original_visual_reference","npc_original_animation_preview"},"no new interaction")
                drawn+=1
                reg=facade.coordinator.occupancy_registry;reg.remove(obj.object_id)
                try:
                    require(not pack.source_present(key),"removed source rejected")
                    canvas.delete("all");require(not pack.draw(canvas,p,rect,(960,640)),"removed source not drawn")
                finally:reg.upsert(obj)
                removed+=1
        finally:
            root.destroy();facade.initial_reference_objects=initial;pack.live_gate.additions=oldgate
            pack.by_floor.clear();pack.by_floor.update(oldfloors)
            facade.new_game(1)
            require(facade.coordinator.occupancy_registry.objects==baseline,"original unified mode restored")
        require(drawn==removed==len(additions) and saves==4,"actual candidate checks")
    return dict(schema="stoneage.character-npc.template-additive-candidate.r1",requested=29,
                candidate_visuals=drawn,temporary_additions=len(additions),held=29-drawn,
                removed_source_rejections=removed,isolated_birth_save_round_trips=saves,
                baseline_visible=1972,baseline_occupancy=4271,
                disposition_counts=dict(Counter(r["status"] for r in results)),rows=results,
                collision_policy="PROVISIONAL_OVERABLE_FIXTURE_ONLY",native_overability_verified=False,
                production_admissions=0,new_interactions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data","init"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();init=exact(a.init.read_bytes(),133210,INIT_SHA);pack=NpcVisualPack(a.pack)
    try:
        result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
            include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
            owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
            inspect_stack=lambda s:smoke(apply_expansion_admissions(s,a.server/"mapwarp.txt"),pack,a.npc,a.server,a.setup,a.itemset,a.activity,a.data,init))["runtime_viewport"]
        print(json.dumps(result,sort_keys=True))
    finally:pack.close()
