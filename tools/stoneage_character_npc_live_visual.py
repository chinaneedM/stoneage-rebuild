"""Bind source-qualified visuals to the existing authoritative occupancy registry.

No new NPC creation, lifecycle, collision overrides, native callbacks or save
changes. Original reference mode remains independent.
"""
import argparse
from pathlib import Path
import json
from tools.stoneage_character_npc_live_source_binding import (
    replay_source_keys,classify,live_source_present,expected_object,require,
)
from tools.stoneage_character_npc_world_census import read,PINS
from tools.stoneage_recovered25_npc_initial_occupancy import load_recovered25_npc_initial_occupancy_manifest
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry,LiveRuntimeObject
from tools.stoneage_character_npc_visual_layer import NpcVisualPack
from tools.stoneage_character_npc_text_reference import load_texts,can_read
from tools.stoneage_singleplayer_domain import MapPosition

class LiveVisualGate:
    def __init__(self,seeds,registry_provider):
        self.seeds=dict(seeds)
        self.additions={}
        self.shared_appearances={}
        self.source_rows=()
        require(callable(registry_provider),"live registry provider required")
        self.registry_provider=registry_provider

    def allows(self,key):
        key=tuple(key)
        if key in self.shared_appearances:
            from tools.stoneage_character_npc_overlap_shared_visual import exact_occupants
            p,expected=self.shared_appearances[key]
            return exact_occupants(self.registry_provider().query(p).objects,expected)
        obj=self.additions.get(key)
        if obj is not None:
            return any(current==obj for current in self.registry_provider().query(obj.position).objects)
        seed=self.seeds.get(key)
        return seed is not None and live_source_present(self.registry_provider(),seed)

def bind(pack,npc,server,registry_provider):
    manifest=load_recovered25_npc_initial_occupancy_manifest()
    joins=replay_source_keys(npc,server,manifest,read(next(iter(PINS))))
    rows=classify(pack.rows,joins,manifest)
    seeds={tuple(row[:2]):joins[tuple(row[:2])] for row in rows if row[-1]=="exact_key_existing_unique"}
    require(len(seeds)==1368,"accepted exact live visual denominator")
    pack.live_gate=LiveVisualGate(seeds,registry_provider)
    pack.live_gate.source_rows=tuple(rows)
    return manifest

def smoke(pack,npc,server):
    import tkinter as tk
    from types import SimpleNamespace
    from unittest.mock import patch
    from tools.stoneage_map_world_desktop import MapWorldDesktop
    from tools.stoneage_character_npc_text_reference import reference_tag
    registry=RuntimeDynamicOccupancyRegistry()
    manifest=bind(pack,npc,server,lambda:registry)
    manifest.populate_registry(registry)
    pack.texts,_=load_texts(npc,pack.rows)
    root=tk.Tk()
    canvas=tk.Canvas(root,width=960,height=640);canvas.pack()
    count=0;held=0;clicks=0;negative=0
    try:
        for row in pack.rows:
            key=tuple(row["key"]);p=MapPosition(row["floor"],row["x"],row["y"])
            rect=(p.x,p.y,p.x,p.y)
            canvas.delete("all")
            keys=pack.draw(canvas,p,rect,(960,640))
            if key in pack.live_gate.seeds:
                require(keys==[key],"exact live image readback")
                require(len(canvas.find_withtag("npc_original_visual_reference"))==1,"actual Tk image")
                count+=1
                if key in pack.texts:
                    require(len(canvas.find_withtag(reference_tag(key)))==1,"source text tag")
            else:
                require(not keys,"unadmitted source visual must not draw")
                held+=1
        # Exercise the same desktop click method. Patch only the modal output
        # sink, not the source text, current registry or distance predicate.
        app=object.__new__(MapWorldDesktop)
        app.ready=True;app.npc_visuals=pack;app.root=root;app.canvas=canvas
        app.status=SimpleNamespace(set=lambda _:None)
        app._position_label=lambda:"fixture camera"
        for key,row in pack.texts.items():
            if key not in pack.live_gate.seeds:continue
            p=MapPosition(row["floor"],row["x"]+1,row["y"])
            app.session=SimpleNamespace(player_position=p)
            app.npc_visible_keys={key}
            require(can_read(row,p,{key}),"adjacent source text fixture")
            with patch("tools.stoneage_map_world_desktop.messagebox.showinfo") as show:
                app._talk_original_visual(key)
                show.assert_called_once_with(row["name"]+" · 原文本参考",row["text"],parent=root)
                clicks+=1
                seed=pack.live_gate.seeds[key];old=expected_object(seed)
                registry.remove(old.object_id)
                show.reset_mock();app._talk_original_visual(key);show.assert_not_called()
                require(not pack.live_gate.allows(key),"removed live entity")
                registry.upsert(LiveRuntimeObject(object_id=old.object_id,kind=old.kind,
                    position=old.position,overable=not old.overable,provenance=old.provenance))
                app._talk_original_visual(key);show.assert_not_called()
                registry.upsert(old);negative+=2
            # No old UI click is accepted once entity identity changes.
        require(count==1368 and held==416 and clicks>0 and len(registry.objects)==3852,
                "live visual and click coverage")
        root.update_idletasks()
    finally:root.destroy()
    return dict(schema="stoneage.character-npc.live-visual.r1",actual_tk_live_visuals=count,
                held_visuals=held,original_text_click_handlers_verified=clicks,
                missing_or_changed_entity_clicks_rejected=negative,modal_window_display_verified=False,
                disposable_registry_objects=len(registry.objects),new_npc_instances_created=0,
                actual_player_walk_or_full_map_scene_verified=False,user_save_modified=False,
                quest_unlocked=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("pack","npc","server"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    pack=NpcVisualPack(a.pack)
    try:print(json.dumps(smoke(pack,a.npc,a.server),sort_keys=True))
    finally:pack.close()
if __name__=="__main__":main()
