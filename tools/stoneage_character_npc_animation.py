"""Original directional frame-order preview. No native tick rate or action-name claim.

Use source duration ratios in a modern preview clock, treating the raw duration
as a preview cycle in milliseconds, not an authenticated original timing unit.
No sound playback or NPC lifecycle mutation.
"""
import argparse
from pathlib import Path
from collections import Counter
import json

def frame_index(duration_raw,count,elapsed_ms):
    if type(duration_raw) is not int or duration_raw<=0 or type(count) is not int or count<=0:
        raise ValueError("positive integer preview cycle and frame count required")
    if type(elapsed_ms) is not int or elapsed_ms<0:raise ValueError("nonnegative integer preview elapsed")
    return (elapsed_ms%duration_raw)*count//duration_raw

def smoke(pack):
    import tkinter as tk
    from tools.stoneage_singleplayer_domain import MapPosition
    root=tk.Tk();canvas=tk.Canvas(root,width=960,height=640);canvas.pack()
    pairs={}
    for row in pack.rows:
        if row["kind"]=="SPR_NUMERIC_ACTION_0":
            key=(row["graphic"],row["direction"])
            if key in pairs:
                assert row["frames"]==pairs[key]["frames"] and row["duration_raw"]==pairs[key]["duration_raw"]
            else:pairs[key]=row
    assert len(pairs)==137
    total=0
    try:
        for row in pairs.values():
            canvas.delete("all")
            p=MapPosition(row["floor"],row["x"],row["y"])
            key=tuple(row["key"]);keys=pack.draw(canvas,p,(p.x,p.y,p.x,p.y),(960,640))
            assert keys==[key]
            n=len(row["frames"]);duration=row["duration_raw"]
            assert n<=duration
            item=canvas.find_withtag("npc_original_animation_preview")
            assert len(item)==1
            for i,frame in enumerate(row["frames"]):
                elapsed=(i*duration+n-1)//n
                assert frame_index(duration,n,elapsed)==i
                assert pack.advance_animation(canvas,elapsed)==[]
                assert canvas.coords(item[0])==[480+frame["composed_offset"][0],320+frame["composed_offset"][1]]
                assert canvas.itemcget(item[0],"image")==str(pack.animation_photos[frame["index"]])
                total+=1
            assert frame_index(duration,n,duration)==0
            pack.advance_animation(canvas,duration)
            first=row["frames"][0]
            assert canvas.coords(item[0])==[480+first["composed_offset"][0],320+first["composed_offset"][1]]
        assert total==2175
        root.update_idletasks()
    finally:root.destroy()
    return dict(schema="stoneage.character-npc.animation-preview.r1",original_direction_tracks=len(pairs),
                actual_tk_frame_occurrences=total,animated_source_rows=sum(r["kind"]=="SPR_NUMERIC_ACTION_0" for r in pack.rows),
                source_frame_order_and_offset_verified=True,preview_clock_only=True,
                native_timing_verified=False,native_action_name_verified=False,sound_played=False,
                actual_full_map_scene_verified=False,npc_instances_created=0,quest_unlocked=False,raw_assets_published=False)

def main():
    from tools.stoneage_character_npc_visual_layer import NpcVisualPack
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--pack",type=Path,required=True);a=p.parse_args()
    pack=NpcVisualPack(a.pack)
    try:print(json.dumps(smoke(pack),sort_keys=True))
    finally:pack.close()
if __name__=="__main__":main()
