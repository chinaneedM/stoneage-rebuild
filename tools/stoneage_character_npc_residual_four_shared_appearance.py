"""Four residual shared appearances: preserve both original sources and occupants.

No native priority, selected shop/dialogue, or new runtime entity. Each
synthetic visual exists only while both exact source occupants remain.
"""
import argparse,json
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from tools.stoneage_character_npc_residual_position_reconciliation import audit as position_audit
from tools.stoneage_character_npc_unified_reference import facade_from_stack,bind,attach,load_functions,stack_run,apply_expansion_admissions,NpcVisualPack
from tools.stoneage_character_npc_visual_layer import exact,require,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_character_npc_text_reference import load_texts,owner_path
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_character_npc_overlap_shared_visual import exact_occupants
from tools.stoneage_character_npc_generation_reuse_candidate import visual_row
from tools.stoneage_character_npc_world_census import read,PINS,indexed
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_singleplayer_domain import MapPosition

EXPECTED={
(1300,37,26):(16033,6,"TimeMan",(("genout/1300npc_m.create",4),("genout/1300npc_m.create",6)),(891,893)),
(1302,12,15):(16201,4,"ItemShop",(("genout/shop_m.create",106),("genout/shop_m2.create",118)),(2714,2828)),
(1402,14,13):(16201,4,"ItemShop",(("genout/shop_m.create",107),("genout/shop_m2.create",120)),(2715,2830)),
(5533,34,47):(100259,4,"TownPeople",(("genout/500npc_m.create",32),("genout/500npc_m.create",33)),(1120,1121))}
def digest(b):return sha256(b).hexdigest()

def select(report):
    rows={tuple(r["cell"]):r for r in report["rows"] if r["disposition"]=="SHARED_APPEARANCE_REVIEW"}
    require(report["baseline_objects"]==4312 and report["registry_unchanged"] and report["unique_target_cells"]==19 and set(rows)==set(EXPECTED),"exact accepted four-cell gate")
    for cell,r in rows.items():
        g,d,role,keys,ids=EXPECTED[cell]
        require({tuple(p["key"]) for p in r["peers"]}==set(keys) and len(r["peers"])==2
                and all((p["graphic"],p["direction"],p["role"])==(g,d,role) and p["private_material_read"] for p in r["peers"])
                and {p["id"] for p in r["current_occupants"]}=={"npc-placement:"+str(i) for i in ids}
                and not r["current_visible_keys"] and not r["active_warp"] and not r["reserved"],"exact two-source material and occupancy")
    return rows

def prepare(facade,pack,npc,server,report):
    selected=select(report);manifest=facade.coordinator.stack.npc_initial_occupancy
    joins=replay_source_keys(npc,server,manifest,read(next(iter(PINS))))
    ix=read(next(iter(PINS)));source=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    pairs={}
    for data,field in ((exact(pack.archive.read("npc-graphics-report.json"),GRAPHICS_BYTES,GRAPHICS_SHA),"rows"),(pack.generation_graphics,"pairs"),(pack.template_graphics,"pairs")):
        for r in data[field]:
            k=(r["graphic"],r["direction"])
            if k in pairs:require((pairs[k]["status"],pairs[k]["material"])==(r["status"],r["material"]),"same prior material")
            pairs[k]=r
    reg=facade.coordinator.occupancy_registry;gate=pack.live_gate
    known={tuple(r["key"]) for r in pack.rows};out={};groups={};evidence=[]
    for cell,(g,d,role,keys,ids) in EXPECTED.items():
        p=MapPosition(*cell);src=[]
        for k in keys:
            s=source[k];file=owner_path(Path(npc).resolve(),k[0]);raw=file.read_bytes();pin=files[k[0]]
            require((len(raw),digest(raw))==(pin[1],pin[2]) and digest(raw[s[2]:s[3]])==s[4],"exact original block")
            entries=list(iter_blocks(file))[k[1]]
            src.append(dict(key=list(k),block_sha256=s[4],ordered_fields_sha256=digest(repr(entries).encode()),argument_refs=s[15]))
        seeds=[joins[k] for k in keys]
        require(tuple(s.placement_id for s in seeds)==ids and all(s.spawn_integrity_eligible and s.position==p and s.functionset==role for s in seeds),"exact original source seeds")
        expected=tuple(expected_object(s) for s in seeds)
        require(exact_occupants(reg.query(p).objects,expected),"exact current two-source occupancy")
        require(not any((r["x"],r["y"])==cell[1:] and pack.source_present(r["key"]) for r in pack.by_floor.get(cell[0],())),"no competing visible source")
        pair=pairs[(g,d)];require(pair["status"] in ("STATIC_STRICT","SPR_ACTION_0_STRICT") and pair["material"] is not None,"strict source appearance")
        key=("residual-shared-appearance/"+str(cell[0]),0)
        require(key not in known and key not in gate.shared_appearances,"disjoint visual key")
        v=visual_row(dict(key=key,floor=cell[0],point=list(cell[1:]),graphic=g,direction=d,role=role,graphic_status="PAIR_REUSABLE_STRICT"),pair,pack.images)
        v["source_alternatives"]=keys
        out[key]=v;groups[key]=(p,expected)
        evidence.append(dict(cell=list(cell),graphic=g,direction=d,role=role,sources=src,source_seed_ids=list(ids),kind=v["kind"]))
    return out,groups,evidence

def audit(stack,pack,a):
    import tkinter as tk
    gate_pack=NpcVisualPack(a.pack)
    try:report=position_audit(stack,gate_pack,a)
    finally:gate_pack.close()
    with TemporaryDirectory(prefix="stoneage-npc-four-shared-") as tmp:
        facade=facade_from_stack(stack,SimpleNamespace(npc_dir=a.npc,saves=Path(tmp)))
        bind(pack,a.npc,a.server,lambda:facade.coordinator.occupancy_registry)
        pack.texts,_=load_texts(a.npc,pack.rows,expanded=True,boards=True)
        attach(facade,pack);load_functions(facade,pack,a.npc,a.setup,a.itemset,a.activity,enemy_data=a.data)
        facade.new_game(1);reg=facade.coordinator.occupancy_registry;before=dict(reg.objects);gate=pack.live_gate
        rows,groups,evidence=prepare(facade,pack,a.npc,a.server,report)
        require(len(rows)==4 and len(before)==4312,"formal baseline")
        old=gate.shared_appearances
        root=tk.Tk();root.withdraw();canvas=tk.Canvas(root,width=960,height=640)
        draws=removed=changed=0
        try:
            gate.shared_appearances={**old,**groups}
            for k,v in rows.items():pack.by_floor[v["floor"]].append(v)
            for k,(p,objects) in groups.items():
                rect=(p.x,p.y,p.x,p.y);canvas.delete("all")
                require(pack.draw(canvas,p,rect,(960,640))==[k],"actual shared original appearance")
                item,=canvas.find_withtag("npc_original_visual_reference")
                require(set(canvas.gettags(item))==({"npc_original_visual_reference","npc_original_animation_preview"} if rows[k].get("frames") else {"npc_original_visual_reference"}),"noninteractive shared appearance")
                draws+=1
                for obj in objects:
                    reg.remove(obj.object_id);canvas.delete("all")
                    require(not pack.source_present(k) and not pack.draw(canvas,p,rect,(960,640)),"missing source denied");removed+=1
                    from dataclasses import replace
                    reg.upsert(replace(obj,overable=not obj.overable))
                    require(not pack.source_present(k) and not pack.draw(canvas,p,rect,(960,640)),"changed source denied");changed+=1
                    reg.upsert(obj)
                require(reg.objects==before,"all original occupancy restored")
        finally:
            gate.shared_appearances=old
            for k,v in rows.items():pack.by_floor[v["floor"]].remove(v)
            root.destroy()
        require((draws,removed,changed)==(4,8,8) and reg.objects==before,"complete shared acceptance")
    return dict(schema="stoneage.character-npc.residual-four-shared-appearance.r1",rows=evidence,actual_shared_visuals=draws,
                actual_removed_source_rejections=removed,actual_changed_source_rejections=changed,represented_source_configs=8,
                baseline_objects=4312,new_runtime_admissions=0,new_interactions=0,native_precedence_verified=False,quest_unlocked=False,raw_assets_published=False)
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
