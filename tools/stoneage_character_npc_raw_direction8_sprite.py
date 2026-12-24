"""Probe literal original direction 8, not a modulo-8 substitute.

Retain raw source direction 8. Verify the same carrier SPR groups and
all numeric actions, then request exact action 0/dir 8 without normalizing.
No native selection, placement, interaction, or publication of pixels.
"""
import argparse,json
from collections import Counter
from pathlib import Path
from hashlib import sha256
from tools.stoneage_character_npc_world_census import ROOT,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_direction_parser_replay import originals
from tools.stoneage_character_npc_graphic_qualification import decode_pairs
from tools.stoneage_preserved_pet_spr_r40 import EXPECTED,parse_pair

def exact_action_summary(group):
    counts=Counter((a["direction"],a["anim_no"]) for a in group["animations"])
    return dict(direction_action_counts=[list(k)+[v] for k,v in sorted(counts.items())],
                raw8_actions=[dict(action=a["anim_no"],frame_count=len(a["frames"]),duration_raw=a["duration"],
                                   invalid_bitmap_tokens=sum(f[0]==0xffffffff for f in a["frames"]))
                              for a in group["animations"] if a["direction"]==8])

def run(npc,adrn,real,palette,spr_index,spr):
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-RESIDUAL-DIRECTION-CI-20261223.json","8b620364d9113dfcd098aee8bcf285a6d0adf518")
    require((proof["run_id"],proof["job_id"])==(51334278692,158589086743),"exact source receipt")
    rows=proof["result"]["direction_rows"];originals(npc,proof["result"])
    wanted=[r for r in rows if r["direction"]==8]
    require([r["graphic"] for r in wanted]==[100401,100406,100406],"three original raw8 sources")
    i,b=Path(spr_index).read_bytes(),Path(spr).read_bytes()
    for raw,name in ((i,"spradrn_5.bin"),(b,"spr_4.bin")):
        require((len(raw),sha256(raw).hexdigest())==EXPECTED[name],"exact same carrier SPR")
    groups={}
    for g in (100401,100406):
        group,=parse_pair(i,b,[g])["selected_groups"]
        groups[g]=exact_action_summary(group)
    mats,status,images,_,_=decode_pairs(wanted,adrn,real,palette,spr_index,spr)
    require(set(status)=={(100401,8),(100406,8)},"literal direction queries only")
    output=[dict(key=r["key"],floor=r["floor"],graphic=r["graphic"],raw_direction=8,
                 status=status[r["graphic"],8],material=mats.get((r["graphic"],8))) for r in wanted]
    return dict(schema="stoneage.character-npc.raw-direction8-sprite.r1",source_rows=output,
                exact_raw8_pairs=2,strict_raw8_rows=sum(r["material"] is not None for r in output),
                source_group_actions=groups,images=images,
                normalized_directions=0,native_direction_selection_verified=False,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","adrn","real","palette","spr-index","spr","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.npc,a.adrn,a.real,a.palette,a.spr_index,a.spr)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k!="images"},"strict_image_records":len(r["images"]),
                      "report_bytes":len(raw),"report_sha256":sha256(raw).hexdigest()},sort_keys=True))
