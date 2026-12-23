"""Decode only the 90 exact missing-time rows not covered by prior pairs.

Use identical strict original-carrier decoder as the frozen fixed graphic
report. Do not publish raw images, admit entities, or alter prior pack.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_character_npc_graphic_qualification import decode_pairs,require
from tools.stoneage_character_npc_generation_reuse_candidate import exact,REPORT_BYTES,REPORT_SHA
from tools.stoneage_character_npc_generation_loader_frontier import graphic_frontier,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_character_npc_visual_layer import SPAWN_BYTES,SPAWN_SHA
from tools.stoneage_map_world_gate_facing_replay import ROOT,pinned

def select_rows(report,source):
    rows=report["source_rows"]
    require(len(rows)==147 and {tuple(r["key"]) for r in rows}==set(source),"complete source key extent")
    require(Counter(r["graphic_status"] for r in rows)=={"PAIR_REUSABLE_STRICT":56,"PAIR_NOT_PREVIOUSLY_QUALIFIED":90,"RAW_DIRECTION_HELD":1},"exact accepted graphic frontier")
    out=[]
    for r in rows:
        s=source[tuple(r["key"])]
        require((r["block_sha256"],r["floor"],r["graphic"],r["direction"],r["point"]*2,r["role"])==
                (s["block_sha256"],s["floor"],s["graphic"],s["direction"],s["birth_rect"],s["role"]),
                "exact original missing-time row")
        if r["graphic_status"]=="PAIR_NOT_PREVIOUSLY_QUALIFIED":
            require(r["direction"] in range(8) and r["graphic"]>0,"raw source graphic and direction")
            out.append(r)
    return out

def run(frontier,spawn,graphics,adrn,real,palette,spr_index,spr):
    report=exact(Path(frontier).read_bytes(),REPORT_BYTES,REPORT_SHA)
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json","65ea22a70bad6d12b6f57e3d27950962f8ec6076")
    source={tuple(r["key"]):r for r in proof["result"]["source_rows"] if r["time_status"]=="MISSING"}
    old_spawn=exact(Path(spawn).read_bytes(),SPAWN_BYTES,SPAWN_SHA)
    old=exact(Path(graphics).read_bytes(),GRAPHICS_BYTES,GRAPHICS_SHA)
    require(graphic_frontier(list(source.values()),old_spawn,old)==report["source_rows"],"accepted frontier exact replay")
    rows=select_rows(report,source)
    materials,statuses,images,groups,aliases=decode_pairs(rows,adrn,real,palette,spr_index,spr)
    require(set(statuses)=={(r["graphic"],r["direction"]) for r in rows},"complete new pair coverage")
    old_pairs={(r["graphic"],r["direction"]) for r in old["rows"]}
    require(not old_pairs&set(statuses),"old pair mutation forbidden")
    for index,im in images.items():
        if str(index) in old["images"]:
            require(im==old["images"][str(index)],"existing image digest drift")
    results=[dict(r,status=statuses[r["graphic"],r["direction"]]) for r in rows]
    qualified=sum((r["graphic"],r["direction"]) in materials for r in rows)
    require(sum(Counter(r["status"] for r in results).values())==90,"exact new row extent")
    return dict(schema="stoneage.character-npc.generation-graphics.r1",
                source_rows=results,requested_rows=90,strict_rows=qualified,
                held_rows=90-qualified,requested_pairs=len(statuses),
                pair_status_counts=dict(Counter(statuses.values())),
                row_status_counts=dict(Counter(r["status"] for r in results)),
                existing_image_records=sum(str(k) in old["images"] for k in images),
                new_image_records=sum(str(k) not in old["images"] for k in images),
                images=images,source_sprite_groups=groups,
                pairs=[dict(graphic=g,direction=d,status=s,material=materials.get((g,d)))
                       for (g,d),s in sorted(statuses.items())],
                new_runtime_admissions=0,native_generation_verified=False,
                quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("frontier","spawn","graphics","adrn","real","palette","spr-index","spr","output"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.frontier,a.spawn,a.graphics,a.adrn,a.real,a.palette,a.spr_index,a.spr)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("source_rows","images","source_sprite_groups","pairs")},
                      "report_bytes":len(raw),"report_sha256":sha256(raw).hexdigest()},sort_keys=True))
