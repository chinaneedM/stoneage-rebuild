"""Actual source-bound Tk task dialog and canonical filesystem save roundtrip.

No original dialogue/callback execution, full map traversal, legitimate
quest-item acquisition, combat, user saves or public raw assets. Fixture
actor positions and carried items/pets are explicit, source-qualified inputs.
"""
import argparse
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from tools.stoneage_character_npc_unified_reference import load_functions
from tools.stoneage_character_npc_visual_layer import NpcVisualPack
from tools.stoneage_character_npc_live_visual import bind as bind_live
from tools.stoneage_character_npc_fixed_live import attach
from tools.stoneage_character_npc_text_reference import load_texts
from tools.stoneage_map_world_start import facade_from_stack,apply_expansion_admissions
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_map_world_desktop import MapWorldDesktop,SAVE_KEY
from tools.stoneage_quest_courier_reference import bind,INDEX,tag
from tools.stoneage_quest_courier_runtime import bind_runtime,quote
from tools.stoneage_preserved_item_shop_r44 import parse_items,EXPECTED
from tools.stoneage_character_npc_enemy_reference import tables,catalogue
from tools.stoneage_singleplayer_domain import MapPosition,PlayerState,InventorySlot,InventoryItem,ItemTemplateId,PetSlot,PetActor,PetTemplateId,EnemyVariantId

ROOT=Path(__file__).resolve().parents[1]/"research/recovered"

def require(ok,why):
    if not ok:raise ValueError(why)

def source_catalogue(itemset,setup,data):
    raw=Path(itemset).read_bytes()
    require((len(raw),sha256(raw).hexdigest())==EXPECTED["data/itemset.txt"],"original item table")
    items,_=parse_items(raw)
    active,pairs=tables(data,setup,catalogue())
    require(tuple(active)==("./data/enemy.txt","./data/enemybase.txt"),"original active pet table")
    _,_,variants,bases=pairs[0]
    pets={}
    for pid in (13,292):
        require(len(bases.get(pid,()))==1,"original pet template missing or ambiguous")
        base,_=bases[pid][0]
        require(base["PETFLG"]==1,"source template not a pet")
        matches=[i for i,rs in variants.items() if len(rs)==1 and rs[0]["TEMPNO"]==pid]
        require(matches,"original pet variant missing")
        pets[pid]=min(matches)
    return items,pets

def run_joint(stack,pack,a):
    import tkinter as tk
    items,pets=source_catalogue(a.itemset,a.setup,a.data)
    with TemporaryDirectory(prefix="stoneage-quest-joint-") as tmp:
        facade=facade_from_stack(stack,SimpleNamespace(npc_dir=a.npc,saves=Path(tmp)))
        bind_live(pack,a.npc,a.server,lambda:facade.coordinator.occupancy_registry)
        pack.texts,_=load_texts(a.npc,pack.rows,expanded=True,boards=True)
        attach(facade,pack)
        load_functions(facade,pack,a.npc,a.setup,a.itemset,a.activity,enemy_data=a.data)
        bound=bind(pack,a.npc,ROOT/INDEX);require(bound["reference_count"]==4 and bound["held_overlap_count"]==4,"courier source bind")
        require(bind_runtime(pack,ROOT/INDEX)==4,"runtime bind")
        root=tk.Tk();root.withdraw()
        app=MapWorldDesktop(root,facade,None,npc_visuals=pack,allow_legacy=False)
        app.ready=True
        totals=dict(npc_tags=0,accepted=0,completed=0,save_roundtrips=0,cancelled=0,repeat_denied=0,missing_denied=0,stale_denied=0,held_overlap=4)
        try:
            for ordinal,(key,row) in enumerate(sorted(pack.quest_references.items()),1):
                base=facade.new_game(ordinal)
                p=MapPosition(row["floor"],row["x"],row["y"])
                q=next((MapPosition(p.floor_id,p.x+dx,p.y+dy) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1))
                        if min(p.x+dx,p.y+dy)>=0 and facade.coordinator.topology.is_valid_position(MapPosition(p.floor_id,p.x+dx,p.y+dy))),None)
                require(q is not None,"valid courier neighbor fixture")
                app.canvas.delete("all")
                app.npc_visible_keys=set(pack.draw(app.canvas,p,(p.x,p.y,p.x,p.y),app.size))
                require(app.npc_visible_keys=={key} and app.canvas.find_withtag(tag(key)) and app.canvas.tag_bind(tag(key),"<Button-1>"),"actual live courier tag")
                totals["npc_tags"]+=1
                for stage in row["stages"]:
                    f={**base.player_state.character.fields,"level":stage["source_level_literal_range"][0],"gold":100,"transmigrations":0,"exp":0}
                    state=replace(base.player_state,character=PlayerState(f),inventory={},pets={},default_pet_slot=None,equipment={})
                    if "source_required_ITEM" in stage:
                        iid=stage["source_required_ITEM"];require(iid in items,"original item missing")
                        slot=InventorySlot(2);state.inventory[slot]=InventoryItem(slot,ItemTemplateId(iid),{"source_row_sha256":sha256(items[iid][2]).hexdigest(),"fixture":True})
                    else:
                        pid=int(stage["source_required_PET_literal"].split("-")[1]);slot=PetSlot(4)
                        state.pets[slot]=PetActor(slot,EnemyVariantId(pets[pid]),PetTemplateId(pid),None,{"level":1},())
                        state.default_pet_slot=slot
                    initial=replace(base,player_position=q,player_state=state,world_flags=frozenset())
                    app.session=initial;app.dirty=False;app.revision=facade.save_revision(SAVE_KEY)
                    require(quote(pack,key,initial,{key}).status=="available","available fixture")
                    def click(yes=True):
                        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=yes),patch("tools.stoneage_map_world_desktop.messagebox.showinfo"):
                            app._open_quest_courier_reference(key)
                    click(False);require(app.session is initial and not app.dirty,"cancelled receive");totals["cancelled"]+=1
                    click();accepted=app.session
                    require(accepted is not initial and app.dirty and quote(pack,key,accepted,{key}).status=="ready","actual receive")
                    totals["accepted"]+=1
                    app.save();require(not app.dirty,"accepted save failed")
                    restored=facade.continue_game(SAVE_KEY);require(restored==accepted,"accepted file roundtrip")
                    app.session=restored;totals["save_roundtrips"]+=1
                    empty=replace(restored,player_state=replace(restored.player_state,inventory={},pets={},default_pet_slot=None))
                    app.session=empty;app.dirty=False
                    click();require(app.session is empty and not app.dirty,"missing condition refusal");totals["missing_denied"]+=1
                    app.session=restored;app.npc_visible_keys=set()
                    click();require(app.session is restored and not app.dirty,"invisible refusal");totals["stale_denied"]+=1
                    app.npc_visible_keys={key}
                    click(False);require(app.session is restored and not app.dirty,"cancelled submit");totals["cancelled"]+=1
                    click();done=app.session
                    require(done is not restored and app.dirty and done.player_state.character.fields["gold"]==100+stage["AddGold_literal"]
                        and done.player_state.character.fields["exp"]==0 and done.player_state.pets==restored.player_state.pets
                        and len(done.player_state.inventory)==len(restored.player_state.inventory)-(1 if "source_required_ITEM" in stage else 0),"actual local reward commit")
                    totals["completed"]+=1
                    app.save();require(not app.dirty,"completed save failed")
                    final=facade.continue_game(SAVE_KEY);require(final==done,"completed file roundtrip")
                    app.session=final;totals["save_roundtrips"]+=1
                    click();require(app.session is final and not app.dirty and quote(pack,key,final,{key}).status=="completed","repeat refusal after reload")
                    totals["repeat_denied"]+=1
        finally:
            root.destroy()
        require(totals==dict(npc_tags=4,accepted=12,completed=12,save_roundtrips=24,cancelled=24,repeat_denied=12,missing_denied=12,stale_denied=12,held_overlap=4),"joint acceptance extent")
        return dict(schema="stoneage.quest.courier.joint-runtime.r1",**totals,actual_tk=True,actual_file_saves=True,
                    source_bound_items_and_pet_templates=True,fixture_positions_and_inventory=True,legitimate_acquisition_verified=False,
                    native_callback=False,experience_awarded=False,combat_enabled=False,user_save_modified=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();pack=NpcVisualPack(a.pack)
    try:
        result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
            include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
            owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
            inspect_stack=lambda s:run_joint(apply_expansion_admissions(s,a.server/"mapwarp.txt"),pack,a))
        print(json.dumps(result["runtime_viewport"],sort_keys=True))
    finally:pack.close()
if __name__=="__main__":main()
